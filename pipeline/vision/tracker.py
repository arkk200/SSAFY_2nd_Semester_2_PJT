"""RTMPose 추론 래퍼 모듈.

RTMDet-nano(인물 검출)와 RTMPose-m(포즈 추정)을 결합하여
카메라 프레임에서 인체 2D 관절 좌표를 추정한다.

rtmlib의 Body 클래스를 래핑하며, TensorRT/ONNX Runtime 백엔드를 지원한다.
rtmlib 미설치 환경에서는 초기화 시 RuntimeError를 발생시킨다.

칼만 필터 기반 키포인트 안정화(smooth 옵션)를 지원한다.

사용법:
    tracker = VisionTracker(
        det_model_path="models/rtmdet-nano-fp16.engine",
        pose_model_path="models/rtmpose-m-fp16.engine",
        smooth=True,  # 칼만 필터 안정화 활성화
    )
    output = tracker.infer(capture_output)

참조:
    - DATA-007 (TensorRT 변환)
    - DATA-008 (카메라 캡처)
    - DATA-013 (칼만 필터 적용 — 키포인트 안정화)
    - rtmlib: https://github.com/Tau-J/rtmlib
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import CaptureOutput, VisionOutput
except ModuleNotFoundError:
    from pipeline.core.types import CaptureOutput, VisionOutput

try:
    from vision.kalman_smoother import KeypointSmoother
except ModuleNotFoundError:
    from pipeline.vision.kalman_smoother import KeypointSmoother

# rtmlib 조건부 임포트
try:
    from rtmlib import Body

    _HAS_RTMLIB = True
except ModuleNotFoundError:
    Body = None  # type: ignore[assignment, misc]
    _HAS_RTMLIB = False

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# RTMPose-m COCO 17 관절 기본 키포인트 수
DEFAULT_NUM_KEYPOINTS = 17


class VisionTracker:
    """RTMDet + RTMPose 기반 비전 추적 모듈.

    rtmlib의 Body 클래스를 래핑하여 인물 검출과 포즈 추정을 수행한다.
    TensorRT(.engine) 또는 ONNX(.onnx) 백엔드를 자동 선택한다.

    추적 실패(인물 미검출) 시 confidence=0.0인 빈 VisionOutput을 반환하여
    파이프라인 안정성을 보장한다.

    smooth=True 옵션 사용 시 칼만 필터 기반 키포인트 안정화가 적용된다.

    Attributes:
        det_model_path: RTMDet-nano 모델 파일 경로
        pose_model_path: RTMPose-m 모델 파일 경로
        smooth: 칼만 필터 안정화 활성화 여부
    """

    def __init__(
        self,
        det_model_path: str,
        pose_model_path: str,
        *,
        backend: str = "onnxruntime",
        device: str = "cuda",
        smooth: bool = False,
        smoother_config: dict[str, float | int] | None = None,
    ) -> None:
        """VisionTracker를 초기화한다.

        Args:
            det_model_path: RTMDet-nano 모델 파일 경로 (.engine 또는 .onnx)
            pose_model_path: RTMPose-m 모델 파일 경로 (.engine 또는 .onnx)
            backend: 추론 백엔드 ("onnxruntime" 또는 "opencv")
            device: 추론 장치 ("cuda" 또는 "cpu")
            smooth: 칼만 필터 키포인트 안정화 활성화 여부
            smoother_config: KeypointSmoother 초기화 파라미터 (선택)

        Raises:
            RuntimeError: rtmlib가 설치되지 않은 경우
            FileNotFoundError: 모델 파일이 존재하지 않는 경우
        """
        if not _HAS_RTMLIB:
            raise RuntimeError(
                "rtmlib가 설치되지 않았습니다. "
                "'pip install rtmlib' 또는 'uv add rtmlib'로 설치하세요."
            )

        # 모델 경로 검증
        det_path = Path(det_model_path)
        pose_path = Path(pose_model_path)

        if not det_path.exists():
            raise FileNotFoundError(
                f"검출 모델 파일을 찾을 수 없습니다: {det_path}"
            )
        if not pose_path.exists():
            raise FileNotFoundError(
                f"포즈 모델 파일을 찾을 수 없습니다: {pose_path}"
            )

        self._det_model_path = str(det_path)
        self._pose_model_path = str(pose_path)
        self._backend = backend
        self._device = device
        self._smooth = smooth

        # 칼만 필터 안정화 모듈 초기화
        if smooth:
            config = smoother_config or {}
            self._smoother = KeypointSmoother(**config)
            logger.info("칼만 필터 키포인트 안정화 활성화")
        else:
            self._smoother = None

        # rtmlib Body 래퍼 초기화
        self._body = Body(
            det=self._det_model_path,
            pose=self._pose_model_path,
            backend=self._backend,
            device=self._device,
        )

        logger.info(
            "VisionTracker 초기화 완료",
            det_model=det_path.name,
            pose_model=pose_path.name,
            backend=backend,
            device=device,
            smooth=smooth,
        )

    def infer(self, capture: CaptureOutput) -> VisionOutput:
        """카메라 프레임에서 인체 포즈를 추정한다.

        RTMDet-nano로 인물을 검출하고, RTMPose-m으로 관절 좌표를 추정한다.
        여러 인물이 검출된 경우 가장 높은 confidence의 인물을 선택한다.

        추적 실패(인물 미검출) 시 confidence=0.0인 빈 VisionOutput을 반환한다.

        Args:
            capture: 카메라 캡처 출력 (CaptureOutput)

        Returns:
            VisionOutput: 포즈 추정 결과
        """
        frame_rgb = capture.frame_rgb

        # numpy 배열로 변환 (torch.Tensor인 경우 대응)
        if hasattr(frame_rgb, "cpu"):
            frame_rgb = frame_rgb.cpu().numpy()

        # rtmlib Body는 BGR 입력을 기대하므로 RGB → BGR 변환
        frame_bgr = np.asarray(frame_rgb)[:, :, ::-1].copy()

        # rtmlib Body.__call__ → (keypoints, scores)
        # keypoints: [N, K, 2], scores: [N, K]
        keypoints, scores = self._body(frame_bgr)

        # 인물 미검출 시 빈 결과 반환
        if keypoints is None or len(keypoints) == 0:
            logger.debug("인물 미검출")
            return self._empty_output(frame_bgr.shape[:2])

        # 여러 인물 중 가장 높은 평균 confidence의 인물 선택
        mean_scores = np.mean(scores, axis=1)
        best_idx = int(np.argmax(mean_scores))

        best_keypoints = keypoints[best_idx]  # [K, 2]
        best_scores = scores[best_idx]  # [K]
        best_confidence = float(mean_scores[best_idx])

        # keypoints_2d: [K, 3] (x, y, confidence)
        num_kpts = best_keypoints.shape[0]
        keypoints_2d = np.zeros((num_kpts, 3), dtype=np.float32)
        keypoints_2d[:, :2] = best_keypoints
        keypoints_2d[:, 2] = best_scores

        # 칼만 필터 안정화 적용
        if self._smoother is not None:
            keypoints_2d = self._smoother.smooth(keypoints_2d)

        # bbox: 키포인트로부터 바운딩 박스 계산 (x1, y1, x2, y2)
        bbox = self._compute_bbox(keypoints_2d[:, :2], keypoints_2d[:, 2])

        # segmentation: 현재 빈 마스크 반환 (DATA-014에서 세그멘테이션 통합)
        h, w = frame_bgr.shape[:2]
        segmentation = np.zeros((h, w), dtype=np.uint8)

        return VisionOutput(
            keypoints_2d=keypoints_2d,
            bbox=bbox,
            segmentation=segmentation,
            confidence=best_confidence,
        )

    def _compute_bbox(
        self,
        keypoints: np.ndarray,
        scores: np.ndarray,
        score_threshold: float = 0.3,
        padding: float = 0.1,
    ) -> np.ndarray:
        """키포인트로부터 바운딩 박스를 계산한다.

        유효한 키포인트(confidence > threshold)를 기반으로
        바운딩 박스를 산출하고, padding을 적용한다.

        Args:
            keypoints: 관절 좌표 [K, 2]
            scores: 관절 confidence [K]
            score_threshold: 유효 키포인트 최소 confidence
            padding: 바운딩 박스 확장 비율

        Returns:
            bbox: [4] (x1, y1, x2, y2) 또는 빈 배열
        """
        valid_mask = scores > score_threshold
        if not np.any(valid_mask):
            return np.array([], dtype=np.float32)

        valid_kpts = keypoints[valid_mask]
        x1 = float(np.min(valid_kpts[:, 0]))
        y1 = float(np.min(valid_kpts[:, 1]))
        x2 = float(np.max(valid_kpts[:, 0]))
        y2 = float(np.max(valid_kpts[:, 1]))

        # padding 적용
        w = x2 - x1
        h = y2 - y1
        x1 -= w * padding
        y1 -= h * padding
        x2 += w * padding
        y2 += h * padding

        return np.array([x1, y1, x2, y2], dtype=np.float32)

    def _empty_output(self, frame_shape: tuple[int, int]) -> VisionOutput:
        """인물 미검출 시 빈 VisionOutput을 생성한다.

        Args:
            frame_shape: 프레임 크기 (H, W)

        Returns:
            confidence=0.0인 빈 VisionOutput
        """
        h, w = frame_shape
        return VisionOutput(
            keypoints_2d=np.zeros((0, 3), dtype=np.float32),
            bbox=np.array([], dtype=np.float32),
            segmentation=np.zeros((h, w), dtype=np.uint8),
            confidence=0.0,
        )

    @property
    def backend(self) -> str:
        """추론 백엔드를 반환한다."""
        return self._backend

    @property
    def device(self) -> str:
        """추론 장치를 반환한다."""
        return self._device

    @property
    def smooth(self) -> bool:
        """칼만 필터 안정화 활성화 여부를 반환한다."""
        return self._smooth

    @property
    def smoother(self) -> KeypointSmoother | None:
        """KeypointSmoother 인스턴스를 반환한다 (비활성화 시 None)."""
        return self._smoother

    def __repr__(self) -> str:
        return (
            f"VisionTracker("
            f"det={Path(self._det_model_path).name}, "
            f"pose={Path(self._pose_model_path).name}, "
            f"backend={self._backend}, "
            f"device={self._device}, "
            f"smooth={self._smooth})"
        )
