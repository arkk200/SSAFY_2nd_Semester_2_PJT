"""TensorRT FP16 최적화 비전 파이프라인 (DATA-029).

RTMDet-nano(인물 검출)와 RTMPose-m(포즈 추정) 추론을 TensorRT FP16 엔진으로
최적화하고, GPU 전처리 파이프라인을 통합하여 CPU-GPU 전송을 최소화한다.

주요 컴포넌트:
    - TensorRTInferencer: TensorRT 엔진 기반 고속 추론기
    - GPUPreprocessor: GPU 리사이즈/정규화/변환 파이프라인
    - OptimizedVisionPipeline: 위 두 모듈을 통합한 E2E 비전 파이프라인

TensorRT/torch 미설치 환경에서는 CPU fallback으로 동작한다.

참조:
    - DATA-026 (CUDA 스트림 파이프라이닝)
    - DATA-007 (TensorRT 변환)
    - pipeline/scripts/convert_tensorrt.py (엔진 파일 경로)
    - pipeline/vision/tracker.py (기존 VisionTracker)
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 조건부 임포트
# ---------------------------------------------------------------------------

_HAS_TENSORRT = False
_HAS_TORCH = False

try:
    import tensorrt as trt

    _HAS_TENSORRT = True
except (ModuleNotFoundError, ImportError, OSError):
    trt = None  # type: ignore[assignment]

try:
    import torch

    _HAS_TORCH = True
except ModuleNotFoundError:
    torch = None  # type: ignore[assignment]

# pycuda는 TensorRT 추론에 필요 (디바이스 메모리 관리)
_HAS_PYCUDA = False
try:
    import pycuda.autoinit  # noqa: F401
    import pycuda.driver as cuda

    _HAS_PYCUDA = True
except (ModuleNotFoundError, ImportError):
    cuda = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# 전처리 정규화 상수 (ImageNet 기준)
# ---------------------------------------------------------------------------

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

# RTMPose COCO 17 관절
DEFAULT_NUM_KEYPOINTS = 17


# ===========================================================================
# TensorRTInferencer
# ===========================================================================


class TensorRTInferencer:
    """TensorRT FP16 엔진 기반 고속 추론기.

    TensorRT 엔진 파일(.engine)을 로드하고 CUDA 메모리에 입출력 버퍼를
    할당하여 비동기 추론을 수행한다. TensorRT 미설치 환경에서는
    CPU fallback 모드로 zeros 더미 출력을 반환한다.

    Attributes:
        engine_path: TensorRT 엔진 파일 경로
        device: CUDA 디바이스 문자열 (예: "cuda:0")
    """

    def __init__(
        self,
        engine_path: str,
        device: str = "cuda:0",
        output_shape: tuple[int, ...] | None = None,
    ) -> None:
        """TensorRTInferencer를 초기화한다.

        Args:
            engine_path: TensorRT 엔진 파일 경로 (.engine)
            device: CUDA 디바이스 문자열
            output_shape: 출력 텐서 형태 (fallback 시 사용).
                          None이면 (1, 1) 사용.

        Raises:
            FileNotFoundError: 엔진 파일이 존재하지 않는 경우
        """
        self._engine_path = str(engine_path)
        self._device = device
        self._output_shape = output_shape or (1, 1)

        # TensorRT 엔진 / 컨텍스트
        self._engine: Any = None
        self._context: Any = None
        self._stream: Any = None

        # 입출력 바인딩 메모리
        self._d_input: Any = None
        self._d_output: Any = None
        self._h_output: np.ndarray | None = None
        self._input_shape: tuple[int, ...] | None = None

        # 엔진 파일 존재 확인
        path = Path(self._engine_path)
        if not path.exists():
            raise FileNotFoundError(
                f"TensorRT 엔진 파일을 찾을 수 없습니다: {path}"
            )

        # TensorRT 사용 가능 시 엔진 로드
        if _HAS_TENSORRT and _HAS_PYCUDA:
            self._load_engine()
        else:
            reason = []
            if not _HAS_TENSORRT:
                reason.append("TensorRT 미설치")
            if not _HAS_PYCUDA:
                reason.append("pycuda 미설치")
            logger.info(
                "TensorRT 추론기 CPU fallback 모드 (%s)",
                ", ".join(reason),
            )

    def _load_engine(self) -> None:
        """TensorRT 엔진을 역직렬화하고 실행 컨텍스트를 생성한다."""
        trt_logger = trt.Logger(trt.Logger.WARNING)
        runtime = trt.Runtime(trt_logger)

        with open(self._engine_path, "rb") as f:
            self._engine = runtime.deserialize_cuda_engine(f.read())

        if self._engine is None:
            logger.error("TensorRT 엔진 역직렬화 실패: %s", self._engine_path)
            return

        self._context = self._engine.create_execution_context()
        self._stream = cuda.Stream()

        # 입출력 바인딩 정보 획득
        num_bindings = self._engine.num_bindings
        for i in range(num_bindings):
            shape = self._engine.get_binding_shape(i)
            dtype = trt.nptype(self._engine.get_binding_dtype(i))

            if self._engine.binding_is_input(i):
                self._input_shape = tuple(shape)
                size = int(np.prod(shape))
                self._d_input = cuda.mem_alloc(size * np.dtype(dtype).itemsize)
            else:
                self._output_shape = tuple(shape)
                self._h_output = np.empty(shape, dtype=dtype)
                size = int(np.prod(shape))
                self._d_output = cuda.mem_alloc(size * np.dtype(dtype).itemsize)

        logger.info(
            "TensorRT 엔진 로드 완료",
            engine_path=Path(self._engine_path).name,
            input_shape=self._input_shape,
            output_shape=self._output_shape,
        )

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        """TensorRT 비동기 추론을 실행한다.

        Args:
            input_tensor: 입력 텐서 (numpy 배열, 전처리 완료 상태)

        Returns:
            추론 결과 numpy 배열. TensorRT 미사용 시 zeros 더미 출력.
        """
        # TensorRT 사용 불가능 시 CPU fallback
        if self._context is None:
            return np.zeros(self._output_shape, dtype=np.float32)

        # 입력 데이터를 GPU에 복사
        input_contiguous = np.ascontiguousarray(input_tensor, dtype=np.float32)
        cuda.memcpy_htod_async(self._d_input, input_contiguous, self._stream)

        # 비동기 추론 실행
        self._context.execute_async_v2(
            bindings=[int(self._d_input), int(self._d_output)],
            stream_handle=self._stream.handle,
        )

        # 결과를 CPU로 복사
        cuda.memcpy_dtoh_async(self._h_output, self._d_output, self._stream)
        self._stream.synchronize()

        return self._h_output.copy()

    def warmup(self, iterations: int = 10) -> float:
        """추론 워밍업을 수행하고 평균 추론 시간을 반환한다.

        TensorRT 엔진 첫 실행 시 JIT 최적화가 적용되므로,
        워밍업을 통해 안정적인 추론 성능을 확보한다.

        Args:
            iterations: 워밍업 반복 횟수 (기본값: 10)

        Returns:
            평균 추론 시간 (밀리초)
        """
        if self._input_shape is not None:
            dummy_input = np.zeros(self._input_shape, dtype=np.float32)
        else:
            # CPU fallback용 기본 입력
            dummy_input = np.zeros((1, 3, 256, 192), dtype=np.float32)

        elapsed_list: list[float] = []
        for _ in range(iterations):
            start = time.perf_counter()
            self.infer(dummy_input)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            elapsed_list.append(elapsed_ms)

        avg_ms = sum(elapsed_list) / len(elapsed_list) if elapsed_list else 0.0

        logger.info(
            "워밍업 완료",
            iterations=iterations,
            avg_ms=f"{avg_ms:.2f}",
        )

        return avg_ms

    @property
    def is_available(self) -> bool:
        """TensorRT 엔진 사용 가능 여부를 반환한다.

        Returns:
            True이면 TensorRT 추론 가능, False이면 CPU fallback
        """
        return self._context is not None

    @property
    def engine_path(self) -> str:
        """엔진 파일 경로를 반환한다."""
        return self._engine_path

    @property
    def input_shape(self) -> tuple[int, ...] | None:
        """입력 텐서 형태를 반환한다."""
        return self._input_shape

    @property
    def output_shape(self) -> tuple[int, ...]:
        """출력 텐서 형태를 반환한다."""
        return self._output_shape

    def __repr__(self) -> str:
        return (
            f"TensorRTInferencer("
            f"engine={Path(self._engine_path).name}, "
            f"available={self.is_available}, "
            f"output_shape={self._output_shape})"
        )


# ===========================================================================
# GPUPreprocessor
# ===========================================================================


class GPUPreprocessor:
    """GPU 기반 전처리 파이프라인 (CPU-GPU 전송 최소화).

    카메라 프레임을 GPU에서 리사이즈 -> BGR→RGB -> 정규화 -> HWC→CHW 변환한다.
    torch 미설치 시 numpy/cv2 기반 CPU fallback으로 동일한 전처리를 수행한다.

    Attributes:
        target_size: 출력 이미지 크기 (height, width)
        device: CUDA 디바이스 문자열
    """

    def __init__(
        self,
        target_size: tuple[int, int] = (256, 192),
        device: str = "cuda:0",
        mean: np.ndarray | None = None,
        std: np.ndarray | None = None,
    ) -> None:
        """GPUPreprocessor를 초기화한다.

        Args:
            target_size: 출력 이미지 크기 (height, width)
            device: CUDA 디바이스 문자열
            mean: 정규화 평균값 (기본값: ImageNet 평균)
            std: 정규화 표준편차 (기본값: ImageNet 표준편차)
        """
        self._target_size = target_size
        self._device = device
        self._mean = mean if mean is not None else IMAGENET_MEAN
        self._std = std if std is not None else IMAGENET_STD
        self._gpu_available = _HAS_TORCH and torch is not None

        if self._gpu_available:
            try:
                # torch 디바이스 확인
                self._torch_device = torch.device(device)
                # GPU 정규화 파라미터를 미리 GPU에 올려둠
                self._mean_tensor = torch.tensor(
                    self._mean, dtype=torch.float32, device=self._torch_device
                ).view(1, 3, 1, 1)
                self._std_tensor = torch.tensor(
                    self._std, dtype=torch.float32, device=self._torch_device
                ).view(1, 3, 1, 1)
                logger.info(
                    "GPU 전처리기 초기화 완료",
                    target_size=target_size,
                    device=device,
                )
            except (RuntimeError, AssertionError):
                # CUDA 디바이스 사용 불가 시 CPU fallback
                self._gpu_available = False
                logger.info("GPU 전처리기 CPU fallback (CUDA 디바이스 사용 불가)")
        else:
            logger.info("GPU 전처리기 CPU fallback (torch 미설치)")

    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """프레임을 전처리한다.

        입력 BGR uint8 이미지를 모델 입력 형태로 변환한다.
        GPU 사용 가능 시 torch 기반, 불가 시 numpy/cv2 기반.

        처리 순서:
            1. 리사이즈 → target_size
            2. BGR → RGB
            3. uint8 → float32, /255.0
            4. 정규화 (ImageNet mean/std)
            5. HWC → CHW
            6. 배치 차원 추가 (1, C, H, W)

        Args:
            frame: 입력 BGR uint8 이미지 [H, W, 3]

        Returns:
            전처리된 텐서 [1, 3, target_h, target_w] float32
        """
        if self._gpu_available and torch is not None:
            return self._preprocess_gpu(frame)
        return self._preprocess_cpu(frame)

    def _preprocess_gpu(self, frame: np.ndarray) -> np.ndarray:
        """torch 기반 GPU 전처리를 수행한다.

        Args:
            frame: 입력 BGR uint8 이미지 [H, W, 3]

        Returns:
            전처리된 텐서 [1, 3, target_h, target_w] float32 (numpy)
        """
        target_h, target_w = self._target_size

        # numpy → torch 텐서로 변환 후 GPU에 업로드 (1회 전송)
        tensor = torch.from_numpy(frame).to(
            device=self._torch_device, dtype=torch.float32
        )

        # BGR → RGB (채널 반전)
        tensor = tensor[:, :, [2, 1, 0]]

        # HWC → CHW
        tensor = tensor.permute(2, 0, 1).unsqueeze(0)  # (1, 3, H, W)

        # 리사이즈
        tensor = torch.nn.functional.interpolate(
            tensor,
            size=(target_h, target_w),
            mode="bilinear",
            align_corners=False,
        )

        # 정규화: /255.0 후 ImageNet mean/std 적용
        tensor = tensor / 255.0
        tensor = (tensor - self._mean_tensor) / self._std_tensor

        # GPU → CPU numpy 변환 (최종 결과만 전송)
        return tensor.cpu().numpy()

    def _preprocess_cpu(self, frame: np.ndarray) -> np.ndarray:
        """numpy/cv2 기반 CPU 전처리를 수행한다.

        Args:
            frame: 입력 BGR uint8 이미지 [H, W, 3]

        Returns:
            전처리된 텐서 [1, 3, target_h, target_w] float32
        """
        import cv2

        target_h, target_w = self._target_size

        # 리사이즈
        resized = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

        # BGR → RGB
        rgb = resized[:, :, ::-1].copy()

        # uint8 → float32, /255.0
        normalized = rgb.astype(np.float32) / 255.0

        # ImageNet 정규화
        normalized = (normalized - self._mean) / self._std

        # HWC → CHW
        chw = np.transpose(normalized, (2, 0, 1))

        # 배치 차원 추가
        return np.expand_dims(chw, axis=0).astype(np.float32)

    @property
    def target_size(self) -> tuple[int, int]:
        """출력 이미지 크기 (height, width)를 반환한다."""
        return self._target_size

    @property
    def gpu_available(self) -> bool:
        """GPU 전처리 사용 가능 여부를 반환한다."""
        return self._gpu_available

    def __repr__(self) -> str:
        return (
            f"GPUPreprocessor("
            f"target_size={self._target_size}, "
            f"gpu={self._gpu_available})"
        )


# ===========================================================================
# OptimizedVisionPipeline
# ===========================================================================


class OptimizedVisionPipeline:
    """TensorRT + GPU 전처리 통합 비전 파이프라인.

    DI(의존성 주입) 기반으로 TensorRTInferencer와 GPUPreprocessor를
    조합하여 고속 비전 추론을 수행한다.

    추론 흐름:
        1. GPUPreprocessor: 프레임 전처리 (GPU)
        2. det_engine: RTMDet 검출 (TensorRT)
        3. bbox crop + 리사이즈
        4. pose_engine: RTMPose 포즈 추정 (TensorRT)

    모든 컴포넌트가 None이면 CPU fallback으로 더미 결과를 반환한다.

    Attributes:
        det_engine: RTMDet TensorRT 추론기
        pose_engine: RTMPose TensorRT 추론기
        preprocessor: GPU 전처리기
    """

    def __init__(
        self,
        det_engine: TensorRTInferencer | None = None,
        pose_engine: TensorRTInferencer | None = None,
        preprocessor: GPUPreprocessor | None = None,
    ) -> None:
        """OptimizedVisionPipeline을 초기화한다.

        Args:
            det_engine: RTMDet TensorRT 추론기 (None이면 검출 비활성화)
            pose_engine: RTMPose TensorRT 추론기 (None이면 포즈 추정 비활성화)
            preprocessor: GPU 전처리기 (None이면 기본 CPU 전처리기 생성)
        """
        self._det_engine = det_engine
        self._pose_engine = pose_engine
        self._preprocessor = preprocessor or GPUPreprocessor()

        logger.info(
            "최적화 비전 파이프라인 초기화 완료",
            det_available=det_engine.is_available if det_engine else False,
            pose_available=pose_engine.is_available if pose_engine else False,
            gpu_preprocess=self._preprocessor.gpu_available,
        )

    def infer(self, frame: np.ndarray) -> dict[str, Any]:
        """프레임에서 인체 포즈를 추정한다.

        GPU 전처리 → RTMDet 검출 → bbox crop → RTMPose 포즈 추정
        순서로 처리한다. 엔진이 없거나 실패 시 빈 결과를 반환한다.

        Args:
            frame: 입력 BGR uint8 이미지 [H, W, 3]

        Returns:
            추론 결과 딕셔너리:
                - keypoints: [K, 3] (x, y, confidence) numpy 배열
                - bbox: [4] (x1, y1, x2, y2) numpy 배열
                - confidence: 전체 신뢰도 (float)

        Raises:
            ValueError: 입력 프레임 형태가 올바르지 않은 경우
        """
        # 입력 검증
        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError(
                f"입력 프레임은 (H, W, 3) 형태여야 합니다. 현재: {frame.shape}"
            )

        try:
            return self._infer_internal(frame)
        except Exception as exc:
            logger.warning("비전 파이프라인 추론 실패, 빈 결과 반환: %s", exc)
            return self._empty_result()

    def _infer_internal(self, frame: np.ndarray) -> dict[str, Any]:
        """내부 추론 로직을 실행한다.

        Args:
            frame: 입력 BGR uint8 이미지 [H, W, 3]

        Returns:
            추론 결과 딕셔너리
        """
        # 엔진이 모두 없으면 빈 결과 반환
        if self._det_engine is None and self._pose_engine is None:
            return self._empty_result()

        # 1단계: GPU 전처리 (검출용)
        det_input = self._preprocessor.preprocess(frame)

        # 2단계: RTMDet 검출
        if self._det_engine is not None:
            det_output = self._det_engine.infer(det_input)
            bbox = self._parse_detection(det_output, frame.shape)
        else:
            # 검출기 없으면 전체 프레임을 bbox로 사용
            h, w = frame.shape[:2]
            bbox = np.array([0.0, 0.0, float(w), float(h)], dtype=np.float32)

        # bbox 유효성 검사
        if bbox.size == 0 or (bbox[2] - bbox[0]) <= 0 or (bbox[3] - bbox[1]) <= 0:
            return self._empty_result()

        # 3단계: bbox crop + 리사이즈 → 포즈 추정 입력
        if self._pose_engine is not None:
            crop = self._crop_and_resize(frame, bbox)
            pose_input = self._preprocessor.preprocess(crop)

            # 4단계: RTMPose 포즈 추정
            pose_output = self._pose_engine.infer(pose_input)
            keypoints = self._parse_keypoints(pose_output, bbox)
        else:
            keypoints = np.zeros((DEFAULT_NUM_KEYPOINTS, 3), dtype=np.float32)

        # 신뢰도 계산 (키포인트 confidence 평균)
        if keypoints.shape[0] > 0 and keypoints.shape[1] >= 3:
            confidence = float(np.mean(keypoints[:, 2]))
        else:
            confidence = 0.0

        return {
            "keypoints": keypoints,
            "bbox": bbox,
            "confidence": confidence,
        }

    def _parse_detection(
        self,
        det_output: np.ndarray,
        frame_shape: tuple[int, ...],
    ) -> np.ndarray:
        """검출 출력에서 최대 confidence 바운딩 박스를 추출한다.

        Args:
            det_output: RTMDet 출력 텐서
            frame_shape: 원본 프레임 형태 (H, W, C)

        Returns:
            bbox [4] (x1, y1, x2, y2) 또는 빈 배열
        """
        # 검출 출력 형태에 따른 파싱
        # 일반적 형태: (1, N, 5+) → [x1, y1, x2, y2, confidence, ...]
        if det_output.ndim == 1 or det_output.size < 5:
            return np.array([], dtype=np.float32)

        flat = det_output.reshape(-1, det_output.shape[-1]) if det_output.ndim > 2 else det_output

        if flat.shape[0] == 0 or flat.shape[1] < 5:
            return np.array([], dtype=np.float32)

        # confidence 기준 최대값 선택
        best_idx = int(np.argmax(flat[:, 4]))
        bbox = flat[best_idx, :4].astype(np.float32)

        # 프레임 범위 클리핑
        h, w = frame_shape[:2]
        bbox[0] = np.clip(bbox[0], 0, w)
        bbox[1] = np.clip(bbox[1], 0, h)
        bbox[2] = np.clip(bbox[2], 0, w)
        bbox[3] = np.clip(bbox[3], 0, h)

        return bbox

    def _crop_and_resize(
        self,
        frame: np.ndarray,
        bbox: np.ndarray,
    ) -> np.ndarray:
        """바운딩 박스 영역을 crop하여 반환한다.

        Args:
            frame: 원본 프레임 [H, W, 3]
            bbox: 바운딩 박스 [4] (x1, y1, x2, y2)

        Returns:
            crop된 프레임 [crop_h, crop_w, 3]
        """
        x1, y1, x2, y2 = bbox.astype(int)
        h, w = frame.shape[:2]

        # 범위 보정
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(x1 + 1, min(x2, w))
        y2 = max(y1 + 1, min(y2, h))

        return frame[y1:y2, x1:x2].copy()

    def _parse_keypoints(
        self,
        pose_output: np.ndarray,
        bbox: np.ndarray,
    ) -> np.ndarray:
        """포즈 추정 출력에서 키포인트를 추출한다.

        Args:
            pose_output: RTMPose 출력 텐서
            bbox: 원본 프레임 좌표계의 바운딩 박스 [4]

        Returns:
            keypoints [K, 3] (x, y, confidence)
        """
        # RTMPose 출력: (1, K, 3) 또는 (K, 3)
        if pose_output.ndim == 3:
            kpts = pose_output[0]  # (K, 3)
        elif pose_output.ndim == 2 and pose_output.shape[1] >= 3:
            kpts = pose_output
        else:
            return np.zeros((DEFAULT_NUM_KEYPOINTS, 3), dtype=np.float32)

        # crop 좌표를 원본 프레임 좌표로 변환
        x1, y1 = bbox[0], bbox[1]
        bbox_w = bbox[2] - bbox[0]
        bbox_h = bbox[3] - bbox[1]

        result = kpts.copy().astype(np.float32)
        if result.shape[0] > 0:
            # 정규화된 좌표(0~1)를 bbox 크기로 스케일링
            result[:, 0] = result[:, 0] * bbox_w + x1
            result[:, 1] = result[:, 1] * bbox_h + y1

        return result

    def _empty_result(self) -> dict[str, Any]:
        """빈 추론 결과를 반환한다.

        Returns:
            confidence=0.0인 빈 결과 딕셔너리
        """
        return {
            "keypoints": np.zeros((DEFAULT_NUM_KEYPOINTS, 3), dtype=np.float32),
            "bbox": np.array([], dtype=np.float32),
            "confidence": 0.0,
        }

    def benchmark(self, iterations: int = 100) -> dict[str, float]:
        """모듈별 소요 시간을 측정한다.

        각 파이프라인 단계(전처리, 검출, 포즈 추정)의 소요 시간을
        개별적으로 측정하여 병목 지점을 파악할 수 있도록 한다.

        Args:
            iterations: 벤치마크 반복 횟수 (기본값: 100)

        Returns:
            모듈별 평균 소요 시간 딕셔너리:
                - preprocess_ms: 전처리 평균 시간
                - det_ms: 검출 평균 시간
                - pose_ms: 포즈 추정 평균 시간
                - total_ms: 전체 평균 시간
        """
        # 더미 입력 프레임
        dummy_frame = np.random.randint(
            0, 255, (480, 640, 3), dtype=np.uint8
        )

        preprocess_times: list[float] = []
        det_times: list[float] = []
        pose_times: list[float] = []
        total_times: list[float] = []

        for _ in range(iterations):
            total_start = time.perf_counter()

            # 전처리 시간 측정
            pre_start = time.perf_counter()
            preprocessed = self._preprocessor.preprocess(dummy_frame)
            preprocess_times.append((time.perf_counter() - pre_start) * 1000.0)

            # 검출 시간 측정
            det_start = time.perf_counter()
            if self._det_engine is not None:
                self._det_engine.infer(preprocessed)
            det_times.append((time.perf_counter() - det_start) * 1000.0)

            # 포즈 추정 시간 측정
            pose_start = time.perf_counter()
            if self._pose_engine is not None:
                self._pose_engine.infer(preprocessed)
            pose_times.append((time.perf_counter() - pose_start) * 1000.0)

            total_times.append((time.perf_counter() - total_start) * 1000.0)

        def _avg(values: list[float]) -> float:
            return sum(values) / len(values) if values else 0.0

        result = {
            "preprocess_ms": _avg(preprocess_times),
            "det_ms": _avg(det_times),
            "pose_ms": _avg(pose_times),
            "total_ms": _avg(total_times),
        }

        logger.info(
            "벤치마크 완료",
            iterations=iterations,
            preprocess_ms=f"{result['preprocess_ms']:.2f}",
            det_ms=f"{result['det_ms']:.2f}",
            pose_ms=f"{result['pose_ms']:.2f}",
            total_ms=f"{result['total_ms']:.2f}",
        )

        return result

    @property
    def det_engine(self) -> TensorRTInferencer | None:
        """RTMDet TensorRT 추론기를 반환한다."""
        return self._det_engine

    @property
    def pose_engine(self) -> TensorRTInferencer | None:
        """RTMPose TensorRT 추론기를 반환한다."""
        return self._pose_engine

    @property
    def preprocessor(self) -> GPUPreprocessor:
        """GPU 전처리기를 반환한다."""
        return self._preprocessor

    def __repr__(self) -> str:
        det_status = (
            "available"
            if self._det_engine and self._det_engine.is_available
            else "none"
        )
        pose_status = (
            "available"
            if self._pose_engine and self._pose_engine.is_available
            else "none"
        )
        return (
            f"OptimizedVisionPipeline("
            f"det={det_status}, "
            f"pose={pose_status}, "
            f"gpu_preprocess={self._preprocessor.gpu_available})"
        )
