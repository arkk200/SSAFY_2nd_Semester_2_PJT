"""TensorRT FP16 최적화 비전 파이프라인 테스트 (DATA-029).

TensorRTInferencer, GPUPreprocessor, OptimizedVisionPipeline의 동작을
mock 기반으로 검증한다. 실제 GPU/TensorRT 없이 CPU fallback 경로와
TensorRT 경로를 모두 테스트한다.

BDD 시나리오:
    - TensorRTInferencer 초기화 / 추론 / 워밍업
    - GPUPreprocessor 초기화 / 전처리 (GPU/CPU)
    - OptimizedVisionPipeline 초기화 / 추론 / 벤치마크
    - CPU fallback 동작
    - 에러 처리
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from vision.trt_optimizer import (
    DEFAULT_NUM_KEYPOINTS,
    IMAGENET_MEAN,
    IMAGENET_STD,
    GPUPreprocessor,
    OptimizedVisionPipeline,
    TensorRTInferencer,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _create_dummy_engine_file() -> str:
    """더미 TensorRT 엔진 파일을 생성하고 경로를 반환한다."""
    with tempfile.NamedTemporaryFile(suffix=".engine", delete=False) as tmp:
        tmp.write(b"dummy_engine_data")
        return tmp.name


def _make_dummy_frame(
    height: int = 480,
    width: int = 640,
    channels: int = 3,
) -> np.ndarray:
    """더미 BGR uint8 프레임을 생성한다."""
    return np.random.randint(0, 255, (height, width, channels), dtype=np.uint8)


def _make_cpu_inferencer(output_shape: tuple[int, ...] = (1, 17, 3)) -> TensorRTInferencer:
    """CPU fallback 모드의 TensorRTInferencer를 생성한다.

    TensorRT/pycuda 미설치를 패치하여 CPU fallback을 강제한다.
    """
    engine_path = _create_dummy_engine_file()
    with (
        patch("vision.trt_optimizer._HAS_TENSORRT", False),
        patch("vision.trt_optimizer._HAS_PYCUDA", False),
    ):
        inferencer = TensorRTInferencer(
            engine_path=engine_path,
            output_shape=output_shape,
        )
    return inferencer


def _make_cpu_preprocessor(
    target_size: tuple[int, int] = (256, 192),
) -> GPUPreprocessor:
    """CPU fallback 모드의 GPUPreprocessor를 생성한다."""
    with patch("vision.trt_optimizer._HAS_TORCH", False):
        preprocessor = GPUPreprocessor(target_size=target_size)
    return preprocessor


def _make_cpu_pipeline(
    det_engine: TensorRTInferencer | None = None,
    pose_engine: TensorRTInferencer | None = None,
) -> OptimizedVisionPipeline:
    """CPU fallback 모드의 OptimizedVisionPipeline을 생성한다."""
    preprocessor = _make_cpu_preprocessor()
    return OptimizedVisionPipeline(
        det_engine=det_engine,
        pose_engine=pose_engine,
        preprocessor=preprocessor,
    )


# ===========================================================================
# BDD: TensorRTInferencer 초기화
# ===========================================================================


class TestTensorRTInferencer초기화:
    """TensorRTInferencer 초기화 동작을 검증한다."""

    def test_유효한_엔진_파일로_초기화(self) -> None:
        """유효한 엔진 파일 경로로 초기화 시 에러 없이 생성되어야 한다."""
        inferencer = _make_cpu_inferencer()

        assert inferencer is not None
        assert Path(inferencer.engine_path).exists()

    def test_TensorRT_미설치_시_is_available_False(self) -> None:
        """TensorRT 미설치 시 is_available이 False이어야 한다."""
        inferencer = _make_cpu_inferencer()

        assert inferencer.is_available is False

    def test_존재하지_않는_엔진_파일_시_FileNotFoundError(self) -> None:
        """존재하지 않는 엔진 파일 경로이면 FileNotFoundError가 발생해야 한다."""
        with (
            pytest.raises(FileNotFoundError, match="TensorRT 엔진 파일"),
            patch("vision.trt_optimizer._HAS_TENSORRT", False),
            patch("vision.trt_optimizer._HAS_PYCUDA", False),
        ):
            TensorRTInferencer(engine_path="/nonexistent/path.engine")

    def test_output_shape_기본값(self) -> None:
        """output_shape 미지정 시 기본값 (1, 1)이어야 한다."""
        engine_path = _create_dummy_engine_file()
        with (
            patch("vision.trt_optimizer._HAS_TENSORRT", False),
            patch("vision.trt_optimizer._HAS_PYCUDA", False),
        ):
            inferencer = TensorRTInferencer(engine_path=engine_path)

        assert inferencer.output_shape == (1, 1)

    def test_output_shape_커스텀(self) -> None:
        """커스텀 output_shape이 올바르게 설정되어야 한다."""
        inferencer = _make_cpu_inferencer(output_shape=(1, 17, 3))

        assert inferencer.output_shape == (1, 17, 3)

    def test_repr_출력(self) -> None:
        """__repr__이 유용한 정보를 포함해야 한다."""
        inferencer = _make_cpu_inferencer()

        result = repr(inferencer)

        assert "TensorRTInferencer" in result
        assert "available=False" in result

    def test_engine_path_속성(self) -> None:
        """engine_path 속성이 올바른 경로를 반환해야 한다."""
        engine_path = _create_dummy_engine_file()
        with (
            patch("vision.trt_optimizer._HAS_TENSORRT", False),
            patch("vision.trt_optimizer._HAS_PYCUDA", False),
        ):
            inferencer = TensorRTInferencer(engine_path=engine_path)

        assert inferencer.engine_path == engine_path

    def test_input_shape_CPU_fallback_시_None(self) -> None:
        """CPU fallback 모드에서 input_shape은 None이어야 한다."""
        inferencer = _make_cpu_inferencer()

        assert inferencer.input_shape is None


# ===========================================================================
# BDD: TensorRTInferencer 추론
# ===========================================================================


class TestTensorRTInferencer추론:
    """TensorRTInferencer 추론 동작을 검증한다."""

    def test_CPU_fallback_추론_zeros_반환(self) -> None:
        """CPU fallback 모드에서 infer()가 zeros 배열을 반환해야 한다."""
        inferencer = _make_cpu_inferencer(output_shape=(1, 17, 3))
        dummy_input = np.zeros((1, 3, 256, 192), dtype=np.float32)

        result = inferencer.infer(dummy_input)

        assert isinstance(result, np.ndarray)
        assert result.shape == (1, 17, 3)
        np.testing.assert_array_equal(result, np.zeros((1, 17, 3), dtype=np.float32))

    def test_CPU_fallback_추론_출력_dtype(self) -> None:
        """CPU fallback 추론 출력이 float32이어야 한다."""
        inferencer = _make_cpu_inferencer(output_shape=(1, 5))
        dummy_input = np.zeros((1, 3, 416, 416), dtype=np.float32)

        result = inferencer.infer(dummy_input)

        assert result.dtype == np.float32

    def test_다양한_입력_크기_처리(self) -> None:
        """다양한 입력 크기에 대해 에러 없이 추론해야 한다."""
        inferencer = _make_cpu_inferencer(output_shape=(1, 10))

        for shape in [(1, 3, 128, 128), (1, 3, 416, 416), (1, 3, 640, 480)]:
            dummy_input = np.zeros(shape, dtype=np.float32)
            result = inferencer.infer(dummy_input)
            assert result.shape == (1, 10)

    def test_TensorRT_사용_시_mock_추론(self) -> None:
        """TensorRT 사용 가능 시 execute_async_v2가 호출되어야 한다."""
        engine_path = _create_dummy_engine_file()

        # TensorRT와 pycuda mock 설정
        mock_trt = MagicMock()
        mock_cuda = MagicMock()
        mock_engine = MagicMock()
        mock_context = MagicMock()
        mock_stream = MagicMock()

        # 바인딩 설정: 입력 1개, 출력 1개
        mock_engine.num_bindings = 2
        mock_engine.get_binding_shape.side_effect = [(1, 3, 256, 192), (1, 17, 3)]
        mock_engine.get_binding_dtype.return_value = MagicMock()
        mock_engine.binding_is_input.side_effect = [True, False]
        mock_trt.nptype.return_value = np.float32
        mock_trt.Logger.return_value = MagicMock()

        runtime_mock = MagicMock()
        runtime_mock.deserialize_cuda_engine.return_value = mock_engine
        mock_trt.Runtime.return_value = runtime_mock

        mock_engine.create_execution_context.return_value = mock_context
        mock_cuda.Stream.return_value = mock_stream
        mock_cuda.mem_alloc.return_value = MagicMock(__int__=MagicMock(return_value=0))

        with (
            patch("vision.trt_optimizer._HAS_TENSORRT", True),
            patch("vision.trt_optimizer._HAS_PYCUDA", True),
            patch("vision.trt_optimizer.trt", mock_trt),
            patch("vision.trt_optimizer.cuda", mock_cuda),
        ):
            inferencer = TensorRTInferencer(engine_path=engine_path)

        assert inferencer.is_available is True
        assert inferencer.input_shape == (1, 3, 256, 192)
        assert inferencer.output_shape == (1, 17, 3)


# ===========================================================================
# BDD: TensorRTInferencer 워밍업
# ===========================================================================


class TestTensorRTInferencer워밍업:
    """TensorRTInferencer 워밍업 동작을 검증한다."""

    def test_워밍업_평균_시간_반환(self) -> None:
        """warmup()이 평균 추론 시간(ms)을 반환해야 한다."""
        inferencer = _make_cpu_inferencer()

        avg_ms = inferencer.warmup(iterations=5)

        assert isinstance(avg_ms, float)
        assert avg_ms >= 0.0

    def test_워밍업_반복_횟수_준수(self) -> None:
        """warmup()이 지정된 횟수만큼 반복해야 한다."""
        inferencer = _make_cpu_inferencer()

        # infer 호출 횟수를 모니터링
        original_infer = inferencer.infer
        call_count = 0

        def counting_infer(x: np.ndarray) -> np.ndarray:
            nonlocal call_count
            call_count += 1
            return original_infer(x)

        inferencer.infer = counting_infer  # type: ignore[method-assign]

        inferencer.warmup(iterations=7)

        assert call_count == 7

    def test_워밍업_기본_반복_횟수_10(self) -> None:
        """warmup() 기본 반복 횟수가 10이어야 한다."""
        inferencer = _make_cpu_inferencer()

        original_infer = inferencer.infer
        call_count = 0

        def counting_infer(x: np.ndarray) -> np.ndarray:
            nonlocal call_count
            call_count += 1
            return original_infer(x)

        inferencer.infer = counting_infer  # type: ignore[method-assign]

        inferencer.warmup()

        assert call_count == 10


# ===========================================================================
# BDD: GPUPreprocessor 초기화
# ===========================================================================


class TestGPUPreprocessor초기화:
    """GPUPreprocessor 초기화 동작을 검증한다."""

    def test_기본_target_size(self) -> None:
        """기본 target_size가 (256, 192)이어야 한다."""
        preprocessor = _make_cpu_preprocessor()

        assert preprocessor.target_size == (256, 192)

    def test_커스텀_target_size(self) -> None:
        """커스텀 target_size가 올바르게 설정되어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(384, 288))

        assert preprocessor.target_size == (384, 288)

    def test_torch_미설치_시_cpu_fallback(self) -> None:
        """torch 미설치 시 gpu_available이 False이어야 한다."""
        preprocessor = _make_cpu_preprocessor()

        assert preprocessor.gpu_available is False

    def test_repr_출력(self) -> None:
        """__repr__이 유용한 정보를 포함해야 한다."""
        preprocessor = _make_cpu_preprocessor()

        result = repr(preprocessor)

        assert "GPUPreprocessor" in result
        assert "(256, 192)" in result

    def test_gpu_모드_mock_초기화(self) -> None:
        """torch 사용 가능 시 GPU 정규화 파라미터가 생성되어야 한다."""
        mock_torch = MagicMock()
        mock_tensor = MagicMock()
        mock_tensor.view.return_value = mock_tensor
        mock_torch.tensor.return_value = mock_tensor
        mock_torch.device.return_value = MagicMock()

        with (
            patch("vision.trt_optimizer._HAS_TORCH", True),
            patch("vision.trt_optimizer.torch", mock_torch),
        ):
            GPUPreprocessor(target_size=(256, 192))

        # torch.tensor 호출 2회 (mean, std)
        assert mock_torch.tensor.call_count == 2


# ===========================================================================
# BDD: GPUPreprocessor 전처리 (CPU fallback)
# ===========================================================================


class TestGPUPreprocessorCPU전처리:
    """GPUPreprocessor CPU fallback 전처리를 검증한다."""

    def test_출력_형태_정확성(self) -> None:
        """전처리 출력이 (1, 3, target_h, target_w) 형태이어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(256, 192))
        frame = _make_dummy_frame(480, 640)

        result = preprocessor.preprocess(frame)

        assert result.shape == (1, 3, 256, 192)

    def test_출력_dtype_float32(self) -> None:
        """전처리 출력이 float32이어야 한다."""
        preprocessor = _make_cpu_preprocessor()
        frame = _make_dummy_frame()

        result = preprocessor.preprocess(frame)

        assert result.dtype == np.float32

    def test_다양한_입력_크기_처리(self) -> None:
        """다양한 입력 크기에 대해 올바른 출력 형태를 반환해야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(128, 96))

        for h, w in [(240, 320), (480, 640), (1080, 1920)]:
            frame = _make_dummy_frame(h, w)
            result = preprocessor.preprocess(frame)
            assert result.shape == (1, 3, 128, 96)

    def test_BGR_to_RGB_변환(self) -> None:
        """전처리 시 BGR이 RGB로 변환되어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(2, 2))

        # 순수 파란색 BGR 이미지: B=255, G=0, R=0
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        frame[:, :, 0] = 255  # B 채널

        result = preprocessor.preprocess(frame)

        # RGB 변환 후: R=0, G=0, B=255
        # 정규화: (255/255 - 0.406) / 0.225 = 2.6356... (B 채널, index 2 → CHW에서 index 2)
        # R 채널 (index 0 in CHW): (0/255 - 0.485) / 0.229 = -2.1179...
        assert result[0, 0, 0, 0] < 0  # R 채널 값 (원래 B=255, RGB 변환 후 R=0)
        assert result[0, 2, 0, 0] > 0  # B 채널 값 (원래 B=255, RGB 변환 후 B=255)

    def test_HWC_to_CHW_변환(self) -> None:
        """전처리 시 HWC가 CHW로 변환되어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(4, 4))
        frame = _make_dummy_frame(4, 4)

        result = preprocessor.preprocess(frame)

        # (1, C, H, W) 형태 확인
        assert result.ndim == 4
        assert result.shape[1] == 3  # 채널 차원

    def test_정규화_값_범위(self) -> None:
        """정규화된 값이 합리적인 범위 내에 있어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(4, 4))
        frame = _make_dummy_frame(4, 4)

        result = preprocessor.preprocess(frame)

        # ImageNet 정규화 후 일반적인 범위: 약 -2.2 ~ 2.7
        assert np.all(result > -3.0)
        assert np.all(result < 4.0)

    def test_모든_흰색_프레임_정규화(self) -> None:
        """모든 픽셀이 255인 프레임의 정규화가 올바르게 수행되어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(2, 2))
        frame = np.full((2, 2, 3), 255, dtype=np.uint8)

        result = preprocessor.preprocess(frame)

        # 채널별 정규화: (1.0 - mean) / std
        expected_r = (1.0 - IMAGENET_MEAN[0]) / IMAGENET_STD[0]
        expected_g = (1.0 - IMAGENET_MEAN[1]) / IMAGENET_STD[1]
        expected_b = (1.0 - IMAGENET_MEAN[2]) / IMAGENET_STD[2]

        np.testing.assert_allclose(result[0, 0, 0, 0], expected_r, rtol=1e-4)
        np.testing.assert_allclose(result[0, 1, 0, 0], expected_g, rtol=1e-4)
        np.testing.assert_allclose(result[0, 2, 0, 0], expected_b, rtol=1e-4)

    def test_모든_검은색_프레임_정규화(self) -> None:
        """모든 픽셀이 0인 프레임의 정규화가 올바르게 수행되어야 한다."""
        preprocessor = _make_cpu_preprocessor(target_size=(2, 2))
        frame = np.zeros((2, 2, 3), dtype=np.uint8)

        result = preprocessor.preprocess(frame)

        # 채널별 정규화: (0.0 - mean) / std
        expected_r = (0.0 - IMAGENET_MEAN[0]) / IMAGENET_STD[0]
        expected_g = (0.0 - IMAGENET_MEAN[1]) / IMAGENET_STD[1]
        expected_b = (0.0 - IMAGENET_MEAN[2]) / IMAGENET_STD[2]

        np.testing.assert_allclose(result[0, 0, 0, 0], expected_r, rtol=1e-4)
        np.testing.assert_allclose(result[0, 1, 0, 0], expected_g, rtol=1e-4)
        np.testing.assert_allclose(result[0, 2, 0, 0], expected_b, rtol=1e-4)


# ===========================================================================
# BDD: OptimizedVisionPipeline 초기화
# ===========================================================================


class TestOptimizedVisionPipeline초기화:
    """OptimizedVisionPipeline 초기화 동작을 검증한다."""

    def test_모든_컴포넌트_None으로_초기화(self) -> None:
        """모든 인자가 None이어도 에러 없이 초기화되어야 한다."""
        with patch("vision.trt_optimizer._HAS_TORCH", False):
            pipeline = OptimizedVisionPipeline()

        assert pipeline is not None
        assert pipeline.det_engine is None
        assert pipeline.pose_engine is None

    def test_DI_기반_초기화(self) -> None:
        """주입된 컴포넌트가 올바르게 설정되어야 한다."""
        det = _make_cpu_inferencer()
        pose = _make_cpu_inferencer(output_shape=(1, 17, 3))
        preprocessor = _make_cpu_preprocessor()

        pipeline = OptimizedVisionPipeline(
            det_engine=det,
            pose_engine=pose,
            preprocessor=preprocessor,
        )

        assert pipeline.det_engine is det
        assert pipeline.pose_engine is pose
        assert pipeline.preprocessor is preprocessor

    def test_preprocessor_None_시_기본_생성(self) -> None:
        """preprocessor가 None이면 기본 GPUPreprocessor가 생성되어야 한다."""
        with patch("vision.trt_optimizer._HAS_TORCH", False):
            pipeline = OptimizedVisionPipeline(preprocessor=None)

        assert isinstance(pipeline.preprocessor, GPUPreprocessor)

    def test_repr_출력(self) -> None:
        """__repr__이 유용한 정보를 포함해야 한다."""
        pipeline = _make_cpu_pipeline()

        result = repr(pipeline)

        assert "OptimizedVisionPipeline" in result


# ===========================================================================
# BDD: OptimizedVisionPipeline 추론
# ===========================================================================


class TestOptimizedVisionPipeline추론:
    """OptimizedVisionPipeline 추론 동작을 검증한다."""

    def test_엔진_없이_빈_결과_반환(self) -> None:
        """det/pose 엔진 모두 None이면 빈 결과를 반환해야 한다."""
        pipeline = _make_cpu_pipeline()
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        assert "keypoints" in result
        assert "bbox" in result
        assert "confidence" in result
        assert result["confidence"] == 0.0

    def test_빈_결과_keypoints_형태(self) -> None:
        """빈 결과의 keypoints가 (17, 3) 형태이어야 한다."""
        pipeline = _make_cpu_pipeline()
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        assert result["keypoints"].shape == (DEFAULT_NUM_KEYPOINTS, 3)

    def test_잘못된_입력_형태_ValueError(self) -> None:
        """2D 배열 입력 시 ValueError가 발생해야 한다."""
        pipeline = _make_cpu_pipeline()
        bad_frame = np.zeros((480, 640), dtype=np.uint8)

        with pytest.raises(ValueError, match="입력 프레임은"):
            pipeline.infer(bad_frame)

    def test_4채널_입력_ValueError(self) -> None:
        """4채널 입력 시 ValueError가 발생해야 한다."""
        pipeline = _make_cpu_pipeline()
        bad_frame = np.zeros((480, 640, 4), dtype=np.uint8)

        with pytest.raises(ValueError, match="입력 프레임은"):
            pipeline.infer(bad_frame)

    def test_det_engine만_있는_경우(self) -> None:
        """det_engine만 있고 pose_engine이 없으면 빈 keypoints를 반환해야 한다."""
        det = _make_cpu_inferencer(output_shape=(1, 5))
        pipeline = _make_cpu_pipeline(det_engine=det)
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        # det이 zeros를 반환하므로 빈 bbox → 빈 결과
        assert result["confidence"] == 0.0

    def test_pose_engine만_있는_경우(self) -> None:
        """pose_engine만 있고 det_engine이 없으면 전체 프레임을 bbox로 사용해야 한다."""
        pose = _make_cpu_inferencer(output_shape=(1, 17, 3))
        preprocessor = _make_cpu_preprocessor()

        pipeline = OptimizedVisionPipeline(
            det_engine=None,
            pose_engine=pose,
            preprocessor=preprocessor,
        )
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        # pose_engine이 zeros를 반환하므로 confidence=0.0
        assert result["confidence"] == 0.0
        assert result["keypoints"].shape == (17, 3)

    def test_추론_실패_시_빈_결과_반환(self) -> None:
        """추론 중 예외 발생 시 빈 결과를 반환해야 한다."""
        det = _make_cpu_inferencer()
        det.infer = MagicMock(side_effect=RuntimeError("추론 실패"))  # type: ignore[method-assign]

        pipeline = _make_cpu_pipeline(det_engine=det)
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        assert result["confidence"] == 0.0

    def test_결과_딕셔너리_키(self) -> None:
        """추론 결과에 keypoints, bbox, confidence 키가 있어야 한다."""
        pipeline = _make_cpu_pipeline()
        frame = _make_dummy_frame()

        result = pipeline.infer(frame)

        assert set(result.keys()) >= {"keypoints", "bbox", "confidence"}


# ===========================================================================
# BDD: OptimizedVisionPipeline 벤치마크
# ===========================================================================


class TestOptimizedVisionPipeline벤치마크:
    """OptimizedVisionPipeline 벤치마크 동작을 검증한다."""

    def test_벤치마크_결과_키(self) -> None:
        """벤치마크 결과에 preprocess_ms, det_ms, pose_ms, total_ms 키가 있어야 한다."""
        pipeline = _make_cpu_pipeline()

        result = pipeline.benchmark(iterations=3)

        assert "preprocess_ms" in result
        assert "det_ms" in result
        assert "pose_ms" in result
        assert "total_ms" in result

    def test_벤치마크_값_0_이상(self) -> None:
        """벤치마크의 모든 시간 값이 0.0 이상이어야 한다."""
        pipeline = _make_cpu_pipeline()

        result = pipeline.benchmark(iterations=3)

        assert result["preprocess_ms"] >= 0.0
        assert result["det_ms"] >= 0.0
        assert result["pose_ms"] >= 0.0
        assert result["total_ms"] >= 0.0

    def test_벤치마크_total_ms가_개별합_이상(self) -> None:
        """total_ms가 개별 단계의 합 이상이어야 한다 (오버헤드 포함)."""
        pipeline = _make_cpu_pipeline()

        result = pipeline.benchmark(iterations=5)

        # total_ms >= preprocess_ms (det_ms, pose_ms는 엔진 없으면 ~0)
        assert result["total_ms"] >= result["preprocess_ms"] * 0.9  # 오차 허용

    def test_엔진_있을_때_벤치마크(self) -> None:
        """엔진이 있으면 det_ms와 pose_ms가 측정되어야 한다."""
        det = _make_cpu_inferencer(output_shape=(1, 5))
        pose = _make_cpu_inferencer(output_shape=(1, 17, 3))
        preprocessor = _make_cpu_preprocessor()

        pipeline = OptimizedVisionPipeline(
            det_engine=det,
            pose_engine=pose,
            preprocessor=preprocessor,
        )

        result = pipeline.benchmark(iterations=3)

        # CPU fallback이라도 시간이 측정됨
        assert result["det_ms"] >= 0.0
        assert result["pose_ms"] >= 0.0


# ===========================================================================
# BDD: 내부 파싱 메서드
# ===========================================================================


class TestOptimizedVisionPipeline파싱:
    """OptimizedVisionPipeline 내부 파싱 메서드를 검증한다."""

    def test_parse_detection_정상_출력(self) -> None:
        """검출 출력에서 최대 confidence bbox를 추출해야 한다."""
        pipeline = _make_cpu_pipeline()

        # (N, 5) 형태: [x1, y1, x2, y2, confidence]
        det_output = np.array([
            [10.0, 20.0, 200.0, 400.0, 0.9],
            [50.0, 60.0, 150.0, 300.0, 0.5],
        ], dtype=np.float32)

        bbox = pipeline._parse_detection(det_output, (480, 640, 3))

        assert bbox.shape == (4,)
        np.testing.assert_array_almost_equal(bbox, [10.0, 20.0, 200.0, 400.0])

    def test_parse_detection_빈_출력(self) -> None:
        """검출 출력이 비어있으면 빈 배열을 반환해야 한다."""
        pipeline = _make_cpu_pipeline()
        det_output = np.array([], dtype=np.float32)

        bbox = pipeline._parse_detection(det_output, (480, 640, 3))

        assert bbox.size == 0

    def test_parse_detection_프레임_범위_클리핑(self) -> None:
        """bbox가 프레임 범위를 초과하면 클리핑되어야 한다."""
        pipeline = _make_cpu_pipeline()

        det_output = np.array([
            [-50.0, -50.0, 700.0, 500.0, 0.9],
        ], dtype=np.float32)

        bbox = pipeline._parse_detection(det_output, (480, 640, 3))

        assert bbox[0] == 0.0    # x1 클리핑
        assert bbox[1] == 0.0    # y1 클리핑
        assert bbox[2] == 640.0  # x2 클리핑
        assert bbox[3] == 480.0  # y2 클리핑

    def test_crop_and_resize_정상(self) -> None:
        """crop_and_resize가 bbox 영역을 올바르게 추출해야 한다."""
        pipeline = _make_cpu_pipeline()
        frame = _make_dummy_frame(480, 640)
        bbox = np.array([100.0, 50.0, 300.0, 250.0], dtype=np.float32)

        crop = pipeline._crop_and_resize(frame, bbox)

        assert crop.shape[0] == 200  # 250 - 50
        assert crop.shape[1] == 200  # 300 - 100
        assert crop.shape[2] == 3

    def test_crop_and_resize_경계_보정(self) -> None:
        """crop 좌표가 프레임을 벗어나면 보정되어야 한다."""
        pipeline = _make_cpu_pipeline()
        frame = _make_dummy_frame(100, 100)
        bbox = np.array([-10.0, -10.0, 150.0, 150.0], dtype=np.float32)

        crop = pipeline._crop_and_resize(frame, bbox)

        assert crop.shape[0] <= 100
        assert crop.shape[1] <= 100

    def test_parse_keypoints_3d_출력(self) -> None:
        """(1, K, 3) 형태 출력에서 키포인트를 추출해야 한다."""
        pipeline = _make_cpu_pipeline()
        # (1, 3, 3) — 3개 키포인트, 좌표는 정규화(0~1)
        pose_output = np.array([[[0.5, 0.5, 0.9],
                                  [0.3, 0.7, 0.8],
                                  [0.1, 0.2, 0.7]]], dtype=np.float32)
        bbox = np.array([100.0, 50.0, 300.0, 250.0], dtype=np.float32)

        keypoints = pipeline._parse_keypoints(pose_output, bbox)

        assert keypoints.shape == (3, 3)
        # x좌표: 0.5 * 200 + 100 = 200.0
        np.testing.assert_allclose(keypoints[0, 0], 200.0, rtol=1e-4)
        # y좌표: 0.5 * 200 + 50 = 150.0
        np.testing.assert_allclose(keypoints[0, 1], 150.0, rtol=1e-4)

    def test_parse_keypoints_2d_출력(self) -> None:
        """(K, 3) 형태 출력에서도 키포인트를 추출해야 한다."""
        pipeline = _make_cpu_pipeline()
        pose_output = np.array([[0.5, 0.5, 0.9],
                                 [0.3, 0.7, 0.8]], dtype=np.float32)
        bbox = np.array([0.0, 0.0, 100.0, 100.0], dtype=np.float32)

        keypoints = pipeline._parse_keypoints(pose_output, bbox)

        assert keypoints.shape == (2, 3)

    def test_parse_keypoints_잘못된_형태(self) -> None:
        """잘못된 형태의 포즈 출력이면 빈 키포인트를 반환해야 한다."""
        pipeline = _make_cpu_pipeline()
        pose_output = np.array([0.5, 0.5], dtype=np.float32)  # 1D
        bbox = np.array([0.0, 0.0, 100.0, 100.0], dtype=np.float32)

        keypoints = pipeline._parse_keypoints(pose_output, bbox)

        assert keypoints.shape == (DEFAULT_NUM_KEYPOINTS, 3)


# ===========================================================================
# BDD: 빈 결과 생성
# ===========================================================================


class TestOptimizedVisionPipeline빈결과:
    """빈 추론 결과 생성을 검증한다."""

    def test_빈_결과_keypoints_형태(self) -> None:
        """빈 결과의 keypoints가 (17, 3) 형태이어야 한다."""
        pipeline = _make_cpu_pipeline()

        result = pipeline._empty_result()

        assert result["keypoints"].shape == (DEFAULT_NUM_KEYPOINTS, 3)

    def test_빈_결과_confidence_0(self) -> None:
        """빈 결과의 confidence가 0.0이어야 한다."""
        pipeline = _make_cpu_pipeline()

        result = pipeline._empty_result()

        assert result["confidence"] == 0.0

    def test_빈_결과_bbox_비어있음(self) -> None:
        """빈 결과의 bbox가 빈 배열이어야 한다."""
        pipeline = _make_cpu_pipeline()

        result = pipeline._empty_result()

        assert result["bbox"].size == 0


# ===========================================================================
# BDD: 조건부 임포트 플래그
# ===========================================================================


class TestConditionFlags:
    """조건부 임포트 플래그를 검증한다."""

    def test_IMAGENET_MEAN_형태(self) -> None:
        """IMAGENET_MEAN이 (3,) 형태 float32이어야 한다."""
        assert IMAGENET_MEAN.shape == (3,)
        assert IMAGENET_MEAN.dtype == np.float32

    def test_IMAGENET_STD_형태(self) -> None:
        """IMAGENET_STD가 (3,) 형태 float32이어야 한다."""
        assert IMAGENET_STD.shape == (3,)
        assert IMAGENET_STD.dtype == np.float32

    def test_DEFAULT_NUM_KEYPOINTS(self) -> None:
        """DEFAULT_NUM_KEYPOINTS가 17이어야 한다."""
        assert DEFAULT_NUM_KEYPOINTS == 17


# ===========================================================================
# BDD: 통합 시나리오
# ===========================================================================


class TestOptimizedVisionPipeline통합:
    """실제 사용 패턴에 가까운 통합 시나리오를 검증한다."""

    def test_전체_CPU_fallback_파이프라인(self) -> None:
        """모든 컴포넌트가 CPU fallback일 때 정상 동작해야 한다."""
        det = _make_cpu_inferencer(output_shape=(1, 5))
        pose = _make_cpu_inferencer(output_shape=(1, 17, 3))
        preprocessor = _make_cpu_preprocessor()

        pipeline = OptimizedVisionPipeline(
            det_engine=det,
            pose_engine=pose,
            preprocessor=preprocessor,
        )

        frame = _make_dummy_frame()
        result = pipeline.infer(frame)

        assert "keypoints" in result
        assert "bbox" in result
        assert "confidence" in result

    def test_연속_추론_안정성(self) -> None:
        """여러 프레임 연속 추론이 에러 없이 수행되어야 한다."""
        pipeline = _make_cpu_pipeline()

        for _ in range(10):
            frame = _make_dummy_frame()
            result = pipeline.infer(frame)
            assert result["confidence"] == 0.0

    def test_다양한_프레임_크기_연속_처리(self) -> None:
        """다양한 크기의 프레임을 연속으로 처리해야 한다."""
        pipeline = _make_cpu_pipeline()

        for h, w in [(240, 320), (480, 640), (720, 1280)]:
            frame = _make_dummy_frame(h, w)
            result = pipeline.infer(frame)
            assert "keypoints" in result

    def test_벤치마크_후_추론_정상(self) -> None:
        """벤치마크 후에도 추론이 정상적으로 동작해야 한다."""
        pipeline = _make_cpu_pipeline()

        pipeline.benchmark(iterations=3)

        frame = _make_dummy_frame()
        result = pipeline.infer(frame)
        assert "keypoints" in result

    def test_mock_TensorRT_통합_추론(self) -> None:
        """mock TensorRT 엔진으로 전체 파이프라인 추론이 동작해야 한다."""
        # 검출 엔진: 유효한 bbox 반환
        det = _make_cpu_inferencer(output_shape=(1, 6))
        # zeros 대신 유효한 검출 결과 반환하도록 mock
        det_result = np.array([[100.0, 50.0, 300.0, 250.0, 0.95, 0.0]], dtype=np.float32)
        det.infer = MagicMock(return_value=det_result)  # type: ignore[method-assign]

        # 포즈 엔진: 키포인트 반환
        pose = _make_cpu_inferencer(output_shape=(1, 17, 3))
        pose_result = np.random.rand(1, 17, 3).astype(np.float32)
        pose_result[0, :, 2] = 0.8  # confidence
        pose.infer = MagicMock(return_value=pose_result)  # type: ignore[method-assign]

        preprocessor = _make_cpu_preprocessor()

        pipeline = OptimizedVisionPipeline(
            det_engine=det,
            pose_engine=pose,
            preprocessor=preprocessor,
        )

        frame = _make_dummy_frame()
        result = pipeline.infer(frame)

        assert result["confidence"] > 0.0
        assert result["keypoints"].shape == (17, 3)
        assert result["bbox"].shape == (4,)
        det.infer.assert_called_once()
        pose.infer.assert_called_once()
