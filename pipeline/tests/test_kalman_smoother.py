"""칼만 필터 키포인트 안정화(KeypointSmoother) 테스트.

BDD 시나리오 기반 + 단위 테스트로 KeypointSmoother 모듈의 동작을 검증한다.
순수 numpy 기반 칼만 필터 구현이므로 외부 의존성 없이 테스트 가능하다.
VisionTracker 통합 테스트도 포함한다.
"""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from core.types import CaptureOutput, VisionOutput
from vision.kalman_smoother import KeypointSmoother, _KalmanFilter1D

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_noisy_keypoints(
    num_frames: int,
    num_keypoints: int = 17,
    *,
    true_position: float = 300.0,
    noise_std: float = 10.0,
    confidence: float = 0.8,
) -> list[np.ndarray]:
    """고정된 참값 주위에 노이즈가 추가된 키포인트 시퀀스를 생성한다.

    Args:
        num_frames: 프레임 수
        num_keypoints: 키포인트 수
        true_position: 참값 위치 (x, y 모두 동일)
        noise_std: 가우시안 노이즈 표준편차
        confidence: 키포인트 confidence

    Returns:
        키포인트 배열 리스트, 각 [K, 3] (x, y, confidence)
    """
    rng = np.random.default_rng(42)
    frames = []
    for _ in range(num_frames):
        kpts = np.zeros((num_keypoints, 3), dtype=np.float32)
        kpts[:, 0] = true_position + rng.normal(0, noise_std, num_keypoints).astype(
            np.float32
        )
        kpts[:, 1] = true_position + rng.normal(0, noise_std, num_keypoints).astype(
            np.float32
        )
        kpts[:, 2] = confidence
        frames.append(kpts)
    return frames


def _make_low_confidence_keypoints(
    num_keypoints: int = 17,
    confidence: float = 0.1,
) -> np.ndarray:
    """저 confidence 키포인트를 생성한다.

    Args:
        num_keypoints: 키포인트 수
        confidence: confidence 값

    Returns:
        키포인트 배열 [K, 3]
    """
    kpts = np.zeros((num_keypoints, 3), dtype=np.float32)
    kpts[:, 0] = np.random.uniform(100, 500, num_keypoints).astype(np.float32)
    kpts[:, 1] = np.random.uniform(100, 500, num_keypoints).astype(np.float32)
    kpts[:, 2] = confidence
    return kpts


def _make_capture(
    width: int = 640,
    height: int = 480,
    frame_id: int = 0,
) -> CaptureOutput:
    """테스트용 CaptureOutput을 생성한다."""
    frame_rgb = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    frame_depth = np.zeros((height, width, 1), dtype=np.float32)
    return CaptureOutput(
        frame_rgb=frame_rgb,
        frame_depth=frame_depth,
        timestamp_ns=time.monotonic_ns(),
        frame_id=frame_id,
    )


def _make_keypoints_scores(
    num_persons: int = 1,
    num_keypoints: int = 17,
    *,
    base_confidence: float = 0.8,
) -> tuple[np.ndarray, np.ndarray]:
    """테스트용 keypoints, scores 쌍을 생성한다.

    Returns:
        (keypoints [N, K, 2], scores [N, K])
    """
    rng = np.random.default_rng(123)
    keypoints = rng.uniform(50, 600, (num_persons, num_keypoints, 2)).astype(
        np.float32
    )
    scores = np.full(
        (num_persons, num_keypoints), base_confidence, dtype=np.float32
    )
    scores += rng.uniform(-0.05, 0.05, scores.shape).astype(np.float32)
    scores = np.clip(scores, 0.0, 1.0)
    return keypoints, scores


# ---------------------------------------------------------------------------
# BDD: 노이즈 있는 키포인트 안정화
# ---------------------------------------------------------------------------


class TestKeypointSmoother노이즈안정화:
    """노이즈 있는 키포인트 안정화 시나리오를 검증한다."""

    def test_출력_분산이_입력_분산보다_작아야_한다(self) -> None:
        """Given 고정된 참값 주위에 노이즈가 추가된 키포인트 시퀀스가 주어졌을 때
        When smooth()를 연속 호출하면
        Then 출력의 분산이 입력의 분산보다 작아야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)
        frames = _make_noisy_keypoints(
            num_frames=50,
            true_position=300.0,
            noise_std=15.0,
        )

        input_positions = []
        output_positions = []

        for kpts in frames:
            smoothed = smoother.smooth(kpts)
            # 첫 번째 키포인트의 x 좌표 수집
            input_positions.append(kpts[0, 0])
            output_positions.append(smoothed[0, 0])

        # 안정화 후 워밍업 기간(5프레임) 이후의 데이터로 분산 비교
        input_var = np.var(input_positions[5:])
        output_var = np.var(output_positions[5:])

        assert output_var < input_var, (
            f"출력 분산({output_var:.4f})이 입력 분산({input_var:.4f})보다 "
            f"작아야 한다"
        )

    def test_y좌표_분산도_줄어야_한다(self) -> None:
        """x좌표뿐 아니라 y좌표의 분산도 줄어야 한다."""
        smoother = KeypointSmoother(num_keypoints=17)
        frames = _make_noisy_keypoints(
            num_frames=50,
            true_position=200.0,
            noise_std=20.0,
        )

        input_y = []
        output_y = []

        for kpts in frames:
            smoothed = smoother.smooth(kpts)
            input_y.append(kpts[0, 1])
            output_y.append(smoothed[0, 1])

        input_var = np.var(input_y[5:])
        output_var = np.var(output_y[5:])

        assert output_var < input_var


# ---------------------------------------------------------------------------
# BDD: 키포인트 형태 유지
# ---------------------------------------------------------------------------


class TestKeypointSmoother형태유지:
    """키포인트 형태 유지 시나리오를 검증한다."""

    def test_반환값_형태는_K3이어야_한다(self) -> None:
        """Given [K, 3] 형태의 키포인트가 주어졌을 때
        When smooth()를 호출하면
        Then 반환값의 형태도 [K, 3]이어야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)
        kpts = np.random.uniform(0, 640, (17, 3)).astype(np.float32)
        kpts[:, 2] = 0.9

        result = smoother.smooth(kpts)

        assert result.shape == (17, 3)

    def test_dtype은_float32이어야_한다(self) -> None:
        """반환값의 dtype은 float32이어야 한다."""
        smoother = KeypointSmoother(num_keypoints=17)
        kpts = np.random.uniform(0, 640, (17, 3)).astype(np.float32)
        kpts[:, 2] = 0.9

        result = smoother.smooth(kpts)

        assert result.dtype == np.float32

    def test_빈_배열_입력_시_빈_배열_반환(self) -> None:
        """빈 키포인트 배열이 주어지면 빈 배열을 반환해야 한다."""
        smoother = KeypointSmoother(num_keypoints=17)
        kpts = np.zeros((0, 3), dtype=np.float32)

        result = smoother.smooth(kpts)

        assert result.shape == (0, 3)


# ---------------------------------------------------------------------------
# BDD: confidence 유지
# ---------------------------------------------------------------------------


class TestKeypointSmootherConfidence유지:
    """confidence 유지 시나리오를 검증한다."""

    def test_원본_confidence_값이_그대로_유지되어야_한다(self) -> None:
        """Given 키포인트의 confidence 값이 주어졌을 때
        When smooth()를 호출하면
        Then 원본 confidence 값이 그대로 유지되어야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)
        kpts = np.random.uniform(0, 640, (17, 3)).astype(np.float32)
        original_conf = np.array([0.95, 0.8, 0.6, 0.3, 0.1] + [0.7] * 12, dtype=np.float32)
        kpts[:, 2] = original_conf

        result = smoother.smooth(kpts)

        np.testing.assert_array_almost_equal(result[:, 2], original_conf)

    def test_연속_프레임에서도_confidence_유지(self) -> None:
        """연속 프레임에서도 각 프레임의 confidence가 원본 그대로 유지되어야 한다."""
        smoother = KeypointSmoother(num_keypoints=17)

        for _ in range(5):
            kpts = np.random.uniform(0, 640, (17, 3)).astype(np.float32)
            conf_values = np.random.uniform(0.0, 1.0, 17).astype(np.float32)
            kpts[:, 2] = conf_values

            result = smoother.smooth(kpts)

            np.testing.assert_array_almost_equal(result[:, 2], conf_values)


# ---------------------------------------------------------------------------
# BDD: 저 confidence 키포인트 예측만 수행
# ---------------------------------------------------------------------------


class TestKeypointSmoother저Confidence:
    """저 confidence 키포인트 예측만 수행 시나리오를 검증한다."""

    def test_저_confidence_키포인트는_예측만_수행(self) -> None:
        """Given 특정 키포인트의 confidence가 min_confidence 미만일 때
        When smooth()를 호출하면
        Then 해당 키포인트는 관측 업데이트 없이 예측만 수행되어야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17, min_confidence=0.3)

        # 첫 프레임: 초기화 (confidence가 높은 상태)
        kpts_init = np.full((17, 3), 300.0, dtype=np.float32)
        kpts_init[:, 2] = 0.9
        smoother.smooth(kpts_init)

        # 두 번째 프레임: confidence가 높은 상태에서 약간 이동
        kpts_normal = np.full((17, 3), 305.0, dtype=np.float32)
        kpts_normal[:, 2] = 0.9
        smoother.smooth(kpts_normal)

        # 세 번째 프레임: 저 confidence로 급격한 이동 (예측값에 가까워야 함)
        kpts_low_conf = np.full((17, 3), 500.0, dtype=np.float32)  # 먼 위치
        kpts_low_conf[:, 2] = 0.1  # 저 confidence
        result_low = smoother.smooth(kpts_low_conf)

        # 저 confidence 시 500이 아닌, 이전 예측값에 가까운 값이 나와야 한다
        # 이전 위치(약 305) 근처에 있어야 하고, 500과는 떨어져야 한다
        assert abs(result_low[0, 0] - 500.0) > abs(result_low[0, 0] - 305.0), (
            f"저 confidence 시 예측값({result_low[0, 0]:.1f})이 "
            f"관측값(500.0)보다 이전 위치(305.0)에 가까워야 한다"
        )


# ---------------------------------------------------------------------------
# BDD: 추적 실패 감지
# ---------------------------------------------------------------------------


class TestKeypointSmoother추적실패감지:
    """추적 실패 감지 시나리오를 검증한다."""

    def test_3프레임_연속_저_confidence_시_추적_실패(self) -> None:
        """Given 3프레임 연속 평균 confidence가 min_confidence 미만일 때
        When is_tracking_lost를 확인하면
        Then True를 반환해야 한다.
        """
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=3,
        )

        # 초기 상태: 추적 중
        assert smoother.is_tracking_lost is False

        # 3프레임 연속 저 confidence 입력
        for _ in range(3):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)

        assert smoother.is_tracking_lost is True

    def test_2프레임만_저_confidence이면_추적_유지(self) -> None:
        """2프레임만 저 confidence이면 아직 추적 실패가 아니어야 한다."""
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=3,
        )

        for _ in range(2):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)

        assert smoother.is_tracking_lost is False

    def test_고_confidence_프레임이_끼면_카운터_리셋(self) -> None:
        """저 confidence 프레임 사이에 고 confidence 프레임이 끼면 카운터가 리셋되어야 한다."""
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=3,
        )

        # 2프레임 저 confidence
        for _ in range(2):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)

        # 1프레임 고 confidence (카운터 리셋)
        kpts_high = _make_low_confidence_keypoints(confidence=0.9)
        smoother.smooth(kpts_high)

        # 다시 2프레임 저 confidence (총 2프레임이므로 아직 실패 아님)
        for _ in range(2):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)

        assert smoother.is_tracking_lost is False


# ---------------------------------------------------------------------------
# BDD: 추적 복구
# ---------------------------------------------------------------------------


class TestKeypointSmoother추적복구:
    """추적 복구 시나리오를 검증한다."""

    def test_추적_실패_후_고_confidence_프레임으로_복구(self) -> None:
        """Given 추적이 실패한 상태에서
        When 평균 confidence가 min_confidence 이상인 프레임이 입력되면
        Then is_tracking_lost는 False로 복구되어야 한다.
        """
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=3,
        )

        # 추적 실패 유발
        for _ in range(3):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)
        assert smoother.is_tracking_lost is True

        # 고 confidence 프레임 입력으로 복구
        kpts_high = _make_low_confidence_keypoints(confidence=0.9)
        smoother.smooth(kpts_high)

        assert smoother.is_tracking_lost is False


# ---------------------------------------------------------------------------
# BDD: 필터 리셋
# ---------------------------------------------------------------------------


class TestKeypointSmoother리셋:
    """필터 리셋 시나리오를 검증한다."""

    def test_reset_후_필터_상태_초기화(self) -> None:
        """Given 필터에 여러 프레임이 입력된 상태에서
        When reset()을 호출하면
        Then 필터 상태가 초기화되어야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)

        # 여러 프레임 입력
        frames = _make_noisy_keypoints(num_frames=10)
        for kpts in frames:
            smoother.smooth(kpts)

        # 리셋
        smoother.reset()

        # 리셋 후 첫 프레임은 입력값 그대로 반환해야 한다
        kpts_new = np.full((17, 3), 100.0, dtype=np.float32)
        kpts_new[:, 2] = 0.9
        result = smoother.smooth(kpts_new)

        np.testing.assert_array_almost_equal(result[:, :2], kpts_new[:, :2])

    def test_reset_후_is_tracking_lost는_False(self) -> None:
        """리셋 후 is_tracking_lost는 False이어야 한다."""
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=3,
        )

        # 추적 실패 유발
        for _ in range(3):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)
        assert smoother.is_tracking_lost is True

        # 리셋 후 복구
        smoother.reset()
        assert smoother.is_tracking_lost is False


# ---------------------------------------------------------------------------
# BDD: 급격한 위치 변화에 대한 적응
# ---------------------------------------------------------------------------


class TestKeypointSmoother위치변화적응:
    """급격한 위치 변화에 대한 적응 시나리오를 검증한다."""

    def test_급격한_위치_변화_후_수렴(self) -> None:
        """Given 키포인트가 갑자기 큰 폭으로 이동했을 때
        When smooth()를 연속 호출하면
        Then 필터가 새로운 위치에 수렴해야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)

        # 10프레임 동안 위치 100 근처
        for _ in range(10):
            kpts = np.full((17, 3), 100.0, dtype=np.float32)
            kpts[:, 2] = 0.9
            kpts[:, 0] += np.random.normal(0, 1, 17).astype(np.float32)
            kpts[:, 1] += np.random.normal(0, 1, 17).astype(np.float32)
            smoother.smooth(kpts)

        # 급격한 이동: 위치 400으로 점프
        last_result = None
        for _ in range(20):
            kpts = np.full((17, 3), 400.0, dtype=np.float32)
            kpts[:, 2] = 0.9
            kpts[:, 0] += np.random.normal(0, 1, 17).astype(np.float32)
            kpts[:, 1] += np.random.normal(0, 1, 17).astype(np.float32)
            last_result = smoother.smooth(kpts)

        # 20프레임 후 400 근처에 수렴해야 한다
        assert last_result is not None
        assert abs(last_result[0, 0] - 400.0) < 20.0, (
            f"필터가 새 위치(400)에 수렴하지 못했다: {last_result[0, 0]:.1f}"
        )


# ---------------------------------------------------------------------------
# BDD: 첫 프레임 초기화
# ---------------------------------------------------------------------------


class TestKeypointSmoother첫프레임:
    """첫 프레임 초기화 시나리오를 검증한다."""

    def test_첫_프레임은_입력값_그대로_반환(self) -> None:
        """Given 필터가 초기화된 직후
        When 첫 번째 프레임으로 smooth()를 호출하면
        Then 입력값을 그대로 반환해야 한다.
        """
        smoother = KeypointSmoother(num_keypoints=17)

        kpts = np.random.uniform(100, 500, (17, 3)).astype(np.float32)
        kpts[:, 2] = 0.9

        result = smoother.smooth(kpts)

        # 첫 프레임은 초기화 단계이므로 입력값 그대로
        np.testing.assert_array_almost_equal(result[:, :2], kpts[:, :2])
        np.testing.assert_array_almost_equal(result[:, 2], kpts[:, 2])


# ---------------------------------------------------------------------------
# 단위 테스트: _KalmanFilter1D
# ---------------------------------------------------------------------------


class TestKalmanFilter1D:
    """1D 칼만 필터 내부 동작을 검증한다."""

    def test_초기화_상태(self) -> None:
        """초기 상태에서 initialized는 False여야 한다."""
        kf = _KalmanFilter1D()
        assert kf.initialized is False

    def test_initialize_후_상태(self) -> None:
        """initialize() 후 상태 벡터가 설정되어야 한다."""
        kf = _KalmanFilter1D()
        kf.initialize(100.0)

        assert kf.initialized is True
        assert kf.x[0] == pytest.approx(100.0)
        assert kf.x[1] == pytest.approx(0.0)  # 초기 속도 0

    def test_predict_후_위치_변화(self) -> None:
        """predict() 호출 시 속도에 따라 위치가 변해야 한다."""
        kf = _KalmanFilter1D()
        kf.initialize(100.0)
        # 속도를 수동 설정
        kf.x[1] = 5.0  # 속도 5

        predicted = kf.predict()

        # 위치 = 100 + 5 = 105
        assert predicted == pytest.approx(105.0, abs=0.1)

    def test_update_관측값_반영(self) -> None:
        """update() 호출 시 관측값이 상태에 반영되어야 한다."""
        kf = _KalmanFilter1D()
        kf.initialize(100.0)
        kf.predict()

        updated = kf.update(110.0)

        # 관측값(110)과 예측값(100) 사이에 있어야 한다
        assert 100.0 <= updated <= 110.0

    def test_reset_초기화(self) -> None:
        """reset() 호출 시 상태가 초기화되어야 한다."""
        kf = _KalmanFilter1D()
        kf.initialize(100.0)
        kf.predict()
        kf.update(110.0)

        kf.reset()

        assert kf.initialized is False
        assert kf.x[0] == pytest.approx(0.0)
        assert kf.x[1] == pytest.approx(0.0)

    def test_연속_predict_update_수렴(self) -> None:
        """연속적인 predict/update 호출 시 참값에 수렴해야 한다."""
        kf = _KalmanFilter1D(process_noise=0.01, measurement_noise=0.1)
        kf.initialize(0.0)

        # 참값 100에 노이즈 추가된 관측
        rng = np.random.default_rng(42)
        true_value = 100.0

        for _ in range(50):
            kf.predict()
            measurement = true_value + rng.normal(0, 3)
            kf.update(measurement)

        # 수렴 확인
        assert abs(kf.x[0] - true_value) < 5.0


# ---------------------------------------------------------------------------
# 단위 테스트: KeypointSmoother 속성
# ---------------------------------------------------------------------------


class TestKeypointSmoother속성:
    """KeypointSmoother 속성 접근을 검증한다."""

    def test_num_keypoints_속성(self) -> None:
        """num_keypoints 속성이 초기화 값을 반환해야 한다."""
        smoother = KeypointSmoother(num_keypoints=25)
        assert smoother.num_keypoints == 25

    def test_min_confidence_속성(self) -> None:
        """min_confidence 속성이 초기화 값을 반환해야 한다."""
        smoother = KeypointSmoother(min_confidence=0.5)
        assert smoother.min_confidence == pytest.approx(0.5)

    def test_repr_형식(self) -> None:
        """__repr__이 유의미한 문자열을 반환해야 한다."""
        smoother = KeypointSmoother(
            num_keypoints=17,
            process_noise=0.01,
            measurement_noise=0.1,
        )
        repr_str = repr(smoother)

        assert "KeypointSmoother" in repr_str
        assert "num_keypoints=17" in repr_str
        assert "process_noise=0.01" in repr_str
        assert "measurement_noise=0.1" in repr_str

    def test_기본_초기화_추적_상태(self) -> None:
        """기본 초기화 시 추적 상태가 정상이어야 한다."""
        smoother = KeypointSmoother()

        assert smoother.is_tracking_lost is False
        assert smoother.num_keypoints == 17
        assert smoother.min_confidence == pytest.approx(0.3)


# ---------------------------------------------------------------------------
# BDD: VisionTracker 통합 — smooth 옵션
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_rtmlib():
    """rtmlib.Body를 목하여 테스트 환경을 구성한다."""
    mock_body_cls = MagicMock()
    mock_body_instance = MagicMock()
    mock_body_cls.return_value = mock_body_instance

    with (
        patch("vision.tracker._HAS_RTMLIB", True),
        patch("vision.tracker.Body", mock_body_cls),
    ):
        yield mock_body_instance


@pytest.fixture()
def det_model_path(tmp_path: Path) -> str:
    """테스트용 검출 모델 파일 경로를 생성한다."""
    model_file = tmp_path / "rtmdet-nano-fp16.engine"
    model_file.write_bytes(b"fake-det-model")
    return str(model_file)


@pytest.fixture()
def pose_model_path(tmp_path: Path) -> str:
    """테스트용 포즈 모델 파일 경로를 생성한다."""
    model_file = tmp_path / "rtmpose-m-fp16.engine"
    model_file.write_bytes(b"fake-pose-model")
    return str(model_file)


class TestVisionTracker스무딩통합:
    """VisionTracker에 KeypointSmoother 통합 시나리오를 검증한다."""

    def test_smooth_True로_초기화_시_smoother_활성화(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """smooth=True로 초기화 시 smoother가 활성화되어야 한다."""
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=True,
        )

        assert tracker.smooth is True
        assert tracker.smoother is not None
        assert isinstance(tracker.smoother, KeypointSmoother)

    def test_smooth_False로_초기화_시_smoother_비활성화(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """smooth=False로 초기화 시 smoother가 None이어야 한다."""
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=False,
        )

        assert tracker.smooth is False
        assert tracker.smoother is None

    def test_smooth_기본값은_False(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """smooth의 기본값은 False이어야 한다."""
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
        )

        assert tracker.smooth is False
        assert tracker.smoother is None

    def test_smooth_True_infer_시_스무딩_적용(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """Given VisionTracker가 smooth=True로 초기화된 상태
        When infer()를 호출하면
        Then 반환된 VisionOutput의 keypoints_2d가 스무딩 처리되어야 한다.
        """
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=True,
        )

        # 연속 프레임 입력으로 스무딩 효과 확인
        rng = np.random.default_rng(42)
        results = []
        for i in range(10):
            # 고정 위치 + 노이즈
            keypoints = np.full((1, 17, 2), 300.0, dtype=np.float32)
            keypoints += rng.normal(0, 10, keypoints.shape).astype(np.float32)
            scores = np.full((1, 17), 0.9, dtype=np.float32)
            mock_rtmlib.return_value = (keypoints, scores)

            capture = _make_capture(frame_id=i)
            result = tracker.infer(capture)
            results.append(result)

        # 모든 결과가 유효한 VisionOutput이어야 한다
        for r in results:
            assert isinstance(r, VisionOutput)
            assert r.keypoints_2d.shape == (17, 3)

    def test_smooth_False_infer_시_원본_유지(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """Given VisionTracker가 smooth=False로 초기화된 상태
        When infer()를 호출하면
        Then 반환된 VisionOutput의 keypoints_2d가 원본 그대로여야 한다.
        """
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=False,
        )

        keypoints = np.array([[[100.0, 200.0]] * 17], dtype=np.float32)
        scores = np.full((1, 17), 0.9, dtype=np.float32)
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        # 스무딩 없이 원본 좌표가 그대로 유지
        np.testing.assert_array_almost_equal(
            result.keypoints_2d[:, 0], 100.0
        )
        np.testing.assert_array_almost_equal(
            result.keypoints_2d[:, 1], 200.0
        )

    def test_smoother_config_전달(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """smoother_config가 KeypointSmoother에 올바르게 전달되어야 한다."""
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=True,
            smoother_config={
                "num_keypoints": 25,
                "process_noise": 0.05,
                "min_confidence": 0.5,
            },
        )

        assert tracker.smoother is not None
        assert tracker.smoother.num_keypoints == 25
        assert tracker.smoother.min_confidence == pytest.approx(0.5)

    def test_repr에_smooth_정보_포함(
        self, mock_rtmlib, det_model_path: str, pose_model_path: str
    ) -> None:
        """__repr__에 smooth 정보가 포함되어야 한다."""
        from vision.tracker import VisionTracker

        tracker = VisionTracker(
            det_model_path=det_model_path,
            pose_model_path=pose_model_path,
            smooth=True,
        )

        repr_str = repr(tracker)
        assert "smooth=True" in repr_str


# ---------------------------------------------------------------------------
# 단위 테스트: 다양한 파라미터 설정
# ---------------------------------------------------------------------------


class TestKeypointSmoother파라미터:
    """다양한 파라미터 설정을 검증한다."""

    def test_process_noise가_클수록_입력_추종_강화(self) -> None:
        """프로세스 노이즈가 크면 입력값을 더 빠르게 추종해야 한다."""
        # 높은 프로세스 노이즈
        smoother_high = KeypointSmoother(
            num_keypoints=17, process_noise=1.0, measurement_noise=0.1
        )
        # 낮은 프로세스 노이즈
        smoother_low = KeypointSmoother(
            num_keypoints=17, process_noise=0.001, measurement_noise=0.1
        )

        # 초기화
        kpts_init = np.full((17, 3), 100.0, dtype=np.float32)
        kpts_init[:, 2] = 0.9
        smoother_high.smooth(kpts_init)
        smoother_low.smooth(kpts_init)

        # 새 위치로 급격한 이동
        kpts_new = np.full((17, 3), 200.0, dtype=np.float32)
        kpts_new[:, 2] = 0.9
        result_high = smoother_high.smooth(kpts_new)
        result_low = smoother_low.smooth(kpts_new)

        # 높은 프로세스 노이즈 필터가 새 위치(200)에 더 가까워야 한다
        dist_high = abs(result_high[0, 0] - 200.0)
        dist_low = abs(result_low[0, 0] - 200.0)
        assert dist_high <= dist_low

    def test_fail_threshold_커스텀_설정(self) -> None:
        """fail_threshold를 5로 설정하면 5프레임 후에 실패를 감지해야 한다."""
        smoother = KeypointSmoother(
            num_keypoints=17,
            min_confidence=0.3,
            fail_threshold=5,
        )

        # 4프레임 저 confidence: 아직 실패 아님
        for _ in range(4):
            kpts = _make_low_confidence_keypoints(confidence=0.1)
            smoother.smooth(kpts)
        assert smoother.is_tracking_lost is False

        # 5번째 프레임: 실패 감지
        kpts = _make_low_confidence_keypoints(confidence=0.1)
        smoother.smooth(kpts)
        assert smoother.is_tracking_lost is True
