"""T-pose 캘리브레이션 통합 테스트 (DATA-019-E).

CalibrationManager, CalibrationStatus, RecalibrationTrigger를 검증한다.
BDD 시나리오(calibration_manager.feature) 기반 테스트이다.

모든 테스트는 mock 기반으로 실제 HMR 2.0 모델 및 카메라 없이 실행 가능하다.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock, PropertyMock

import numpy as np
import pytest

from vision.calibration_manager import (
    CALIBRATION_FRAME_COUNT,
    DEFAULT_DEPTH_INVALID_SECONDS,
    DEFAULT_DEPTH_VALID_THRESHOLD,
    DEFAULT_HEIGHT_DRIFT_CM,
    DEFAULT_HEIGHT_DRIFT_SECONDS,
    MSG_COMPLETE,
    MSG_IDLE,
    STATE_COLLECTING,
    STATE_COMPLETE,
    STATE_IDLE,
    CalibrationManager,
    CalibrationStatus,
    RecalibrationTrigger,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------

NUM_KEYPOINTS = 17


def _make_tpose_keypoints(
    confidence: float = 0.9,
    arm_angle_deg: float = 0.0,
) -> np.ndarray:
    """T-pose 형태의 COCO 17 키포인트를 생성한다.

    Args:
        confidence: 모든 키포인트의 confidence 값
        arm_angle_deg: 양팔의 수평 기준 기울기 (도 단위)

    Returns:
        [17, 3] float32 키포인트 배열
    """
    keypoints = np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32)
    keypoints[:, 2] = confidence

    # 몸통 중심 키포인트
    keypoints[0] = [320, 200, confidence]  # 코
    keypoints[1] = [310, 190, confidence]
    keypoints[2] = [330, 190, confidence]
    keypoints[3] = [290, 200, confidence]
    keypoints[4] = [350, 200, confidence]

    # 어깨
    left_shoulder = np.array([250.0, 300.0])
    right_shoulder = np.array([390.0, 300.0])
    keypoints[5] = [left_shoulder[0], left_shoulder[1], confidence]
    keypoints[6] = [right_shoulder[0], right_shoulder[1], confidence]

    # 팔 각도 계산
    angle_rad = np.radians(arm_angle_deg)
    arm_length = 70.0

    # 왼팔
    left_dx = -arm_length * np.cos(angle_rad)
    left_dy = arm_length * np.sin(angle_rad)
    left_elbow = left_shoulder + np.array([left_dx, left_dy])
    left_wrist = left_elbow + np.array([left_dx, left_dy])
    keypoints[7] = [left_elbow[0], left_elbow[1], confidence]
    keypoints[9] = [left_wrist[0], left_wrist[1], confidence]

    # 오른팔
    right_dx = arm_length * np.cos(angle_rad)
    right_dy = arm_length * np.sin(angle_rad)
    right_elbow = right_shoulder + np.array([right_dx, right_dy])
    right_wrist = right_elbow + np.array([right_dx, right_dy])
    keypoints[8] = [right_elbow[0], right_elbow[1], confidence]
    keypoints[10] = [right_wrist[0], right_wrist[1], confidence]

    # 하체
    keypoints[11] = [280, 450, confidence]
    keypoints[12] = [360, 450, confidence]
    keypoints[13] = [280, 550, confidence]
    keypoints[14] = [360, 550, confidence]
    keypoints[15] = [280, 650, confidence]
    keypoints[16] = [360, 650, confidence]

    return keypoints


def _make_non_tpose_keypoints(confidence: float = 0.9) -> np.ndarray:
    """T-pose가 아닌(양팔 내린) 키포인트를 생성한다."""
    return _make_tpose_keypoints(confidence=confidence, arm_angle_deg=90.0)


def _make_test_image(height: int = 480, width: int = 640) -> np.ndarray:
    """테스트용 더미 이미지를 생성한다."""
    return np.zeros((height, width, 3), dtype=np.uint8)


def _make_mock_tpose_detector(*, always_tpose: bool = True) -> MagicMock:
    """T-pose 감지기 mock을 생성한다."""
    detector = MagicMock()
    detector.is_tpose.return_value = always_tpose
    return detector


def _make_mock_height_estimator(
    stable_height_cm: float | None = 170.0,
) -> MagicMock:
    """HeightEstimator mock을 생성한다."""
    estimator = MagicMock()
    estimator.estimate.return_value = (
        stable_height_cm / 100.0 if stable_height_cm is not None else None
    )
    type(estimator).stable_height_cm = PropertyMock(return_value=stable_height_cm)
    return estimator


def _make_mock_hmr_calibrator() -> MagicMock:
    """HMRCalibrator mock을 생성한다."""
    calibrator = MagicMock()
    # 폴백 CalibrationResult mock
    mock_result = MagicMock()
    mock_result.shape_params = np.zeros(10, dtype=np.float32)
    mock_result.pose_params = np.zeros(72, dtype=np.float32)
    mock_result.vertices = None
    mock_result.timestamp = 1.0
    calibrator.calibrate.return_value = mock_result
    calibrator.tpose_detector = _make_mock_tpose_detector()
    return calibrator


def _make_mock_measurement_calculator() -> MagicMock:
    """BodyMeasurementCalculator mock을 생성한다."""
    calculator = MagicMock()
    mock_measurements = MagicMock()
    mock_measurements.shoulder_cm = 45.0
    mock_measurements.sleeve_cm = 60.0
    mock_measurements.torso_cm = 50.0
    mock_measurements.inseam_cm = 80.0
    mock_measurements.height_cm = 170.0
    mock_measurements.valid = True
    calculator.calculate.return_value = mock_measurements
    return calculator


def _make_calibration_manager(
    *,
    always_tpose: bool = True,
    height_cm: float | None = 170.0,
    required_frames: int = CALIBRATION_FRAME_COUNT,
) -> tuple[CalibrationManager, dict[str, MagicMock]]:
    """테스트용 CalibrationManager와 mock 딕셔너리를 생성한다.

    Returns:
        (manager, mocks) 튜플. mocks 키: "detector", "height", "hmr", "measurement"
    """
    detector = _make_mock_tpose_detector(always_tpose=always_tpose)
    height_est = _make_mock_height_estimator(stable_height_cm=height_cm)
    hmr_cal = _make_mock_hmr_calibrator()
    meas_calc = _make_mock_measurement_calculator()

    manager = CalibrationManager(
        height_estimator=height_est,
        hmr_calibrator=hmr_cal,
        measurement_calculator=meas_calc,
        tpose_detector=detector,
        required_frames=required_frames,
    )

    mocks = {
        "detector": detector,
        "height": height_est,
        "hmr": hmr_cal,
        "measurement": meas_calc,
    }

    return manager, mocks


# ---------------------------------------------------------------------------
# BDD: CalibrationStatus 데이터 구조
# ---------------------------------------------------------------------------


class TestCalibrationStatus데이터구조:
    """CalibrationStatus 데이터 구조를 검증한다."""

    def test_기본_생성(self) -> None:
        """CalibrationStatus의 state, progress, message 필드가 있어야 한다."""
        status = CalibrationStatus(
            state="idle",
            progress=0.0,
            message="대기 중",
        )
        assert status.state == "idle"
        assert status.progress == 0.0
        assert status.message == "대기 중"

    def test_상태값_idle_검증(self) -> None:
        """idle 상태의 필드값을 검증한다."""
        status = CalibrationStatus(
            state=STATE_IDLE,
            progress=0.0,
            message=MSG_IDLE,
        )
        assert status.state == "idle"
        assert status.progress == 0.0
        assert "T-pose" in status.message

    def test_상태값_collecting_검증(self) -> None:
        """collecting 상태의 필드값을 검증한다."""
        status = CalibrationStatus(
            state=STATE_COLLECTING,
            progress=0.5,
            message="T-pose를 유지해주세요...",
        )
        assert status.state == "collecting"
        assert status.progress == 0.5

    def test_상태값_complete_검증(self) -> None:
        """complete 상태의 필드값을 검증한다."""
        status = CalibrationStatus(
            state=STATE_COMPLETE,
            progress=1.0,
            message=MSG_COMPLETE,
        )
        assert status.state == "complete"
        assert status.progress == 1.0
        assert "완료" in status.message

    def test_frozen_dataclass(self) -> None:
        """CalibrationStatus는 불변(frozen)이어야 한다."""
        status = CalibrationStatus(
            state="idle",
            progress=0.0,
            message="대기 중",
        )
        with pytest.raises((AttributeError, FrozenInstanceError)):
            status.state = "collecting"  # type: ignore[misc]

    def test_slots_사용(self) -> None:
        """CalibrationStatus는 slots를 사용해야 한다."""
        status = CalibrationStatus(
            state="idle",
            progress=0.0,
            message="대기 중",
        )
        assert hasattr(status, "__slots__")


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 초기 상태
# ---------------------------------------------------------------------------


class TestCalibrationManager초기상태:
    """CalibrationManager 초기 상태를 검증한다."""

    def test_기본_생성_is_calibrated_False(self) -> None:
        """생성 직후 is_calibrated는 False이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.is_calibrated is False

    def test_기본_생성_calibration_progress_0(self) -> None:
        """생성 직후 calibration_progress는 0.0이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.calibration_progress == 0.0

    def test_기본_생성_state_idle(self) -> None:
        """생성 직후 state는 "idle"이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.state == STATE_IDLE

    def test_기본_생성_frame_count_0(self) -> None:
        """생성 직후 frame_count는 0이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.frame_count == 0

    def test_기본_생성_calibration_result_None(self) -> None:
        """생성 직후 calibration_result는 None이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.calibration_result is None

    def test_기본_생성_reference_height_None(self) -> None:
        """생성 직후 reference_height_cm는 None이어야 한다."""
        manager, _ = _make_calibration_manager()
        assert manager.reference_height_cm is None


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 의존성 주입
# ---------------------------------------------------------------------------


class TestCalibrationManager의존성주입:
    """CalibrationManager 의존성 주입을 검증한다."""

    def test_모든_의존성_None_허용(self) -> None:
        """모든 의존성이 None이어도 생성 가능해야 한다."""
        manager = CalibrationManager()
        assert manager.is_calibrated is False

    def test_mock_height_estimator_주입(self) -> None:
        """HeightEstimator mock이 주입되어야 한다."""
        manager, mocks = _make_calibration_manager()
        kp = _make_tpose_keypoints()
        depth = np.ones((480, 640), dtype=np.float32) * 2.0

        manager.process_frame(kp, depth_map=depth)

        # HeightEstimator.estimate()가 호출되어야 한다
        mocks["height"].estimate.assert_called()

    def test_mock_hmr_calibrator_주입(self) -> None:
        """HMRCalibrator mock이 주입되어야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        # 5프레임 완료
        for _ in range(5):
            manager.process_frame(kp, image=image)

        # HMRCalibrator.calibrate()가 호출되어야 한다
        mocks["hmr"].calibrate.assert_called_once()

    def test_mock_measurement_calculator_주입(self) -> None:
        """BodyMeasurementCalculator mock이 주입되어야 한다."""
        manager, mocks = _make_calibration_manager()
        kp = _make_tpose_keypoints()

        manager.process_frame(kp)

        # calculate()가 호출되어야 한다
        mocks["measurement"].calculate.assert_called()


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — T-pose 미감지 시 idle 유지
# ---------------------------------------------------------------------------


class TestCalibrationManagerIdle:
    """T-pose 미감지 시 idle 상태 유지를 검증한다."""

    def test_비T_pose_idle_상태(self) -> None:
        """T-pose가 아닌 키포인트에서 idle 상태이어야 한다."""
        manager, _ = _make_calibration_manager(always_tpose=False)
        kp = _make_non_tpose_keypoints()

        status = manager.process_frame(kp)

        assert status.state == STATE_IDLE
        assert status.progress == 0.0

    def test_비T_pose_progress_0(self) -> None:
        """T-pose 미감지 시 progress가 0.0이어야 한다."""
        manager, _ = _make_calibration_manager(always_tpose=False)
        kp = _make_non_tpose_keypoints()

        status = manager.process_frame(kp)

        assert status.progress == 0.0

    def test_idle_메시지에_T_pose_안내(self) -> None:
        """idle 상태 메시지에 T-pose 안내가 포함되어야 한다."""
        manager, _ = _make_calibration_manager(always_tpose=False)
        kp = _make_non_tpose_keypoints()

        status = manager.process_frame(kp)

        assert "T-pose" in status.message


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — T-pose 감지 시 collecting 진입
# ---------------------------------------------------------------------------


class TestCalibrationManagerCollecting:
    """T-pose 감지 시 collecting 상태 진입을 검증한다."""

    def test_T_pose_감지시_collecting(self) -> None:
        """T-pose 감지 시 collecting 상태이어야 한다."""
        manager, _ = _make_calibration_manager()
        kp = _make_tpose_keypoints()

        status = manager.process_frame(kp)

        assert status.state == STATE_COLLECTING

    def test_T_pose_감지시_progress_양수(self) -> None:
        """T-pose 감지 시 progress가 0보다 커야 한다."""
        manager, _ = _make_calibration_manager()
        kp = _make_tpose_keypoints()

        status = manager.process_frame(kp)

        assert status.progress > 0.0

    def test_collecting_메시지에_유지_안내(self) -> None:
        """collecting 상태 메시지에 유지 안내가 포함되어야 한다."""
        manager, _ = _make_calibration_manager()
        kp = _make_tpose_keypoints()

        status = manager.process_frame(kp)

        assert "유지" in status.message


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — T-pose 중단 시 idle 복귀
# ---------------------------------------------------------------------------


class TestCalibrationManagerT자세중단:
    """T-pose 중단 시 idle 복귀를 검증한다."""

    def test_collecting_중_T_pose_중단시_idle(self) -> None:
        """collecting 상태에서 T-pose가 중단되면 idle로 복귀해야 한다."""
        detector = _make_mock_tpose_detector(always_tpose=True)
        manager = CalibrationManager(
            tpose_detector=detector,
            required_frames=60,
        )
        kp = _make_tpose_keypoints()

        # 10프레임 수집
        for _ in range(10):
            manager.process_frame(kp)
        assert manager.state == STATE_COLLECTING

        # T-pose 중단
        detector.is_tpose.return_value = False
        status = manager.process_frame(kp)

        assert status.state == STATE_IDLE
        assert status.progress == 0.0

    def test_T_pose_중단시_프레임_카운트_리셋(self) -> None:
        """T-pose 중단 시 프레임 카운트가 리셋되어야 한다."""
        detector = _make_mock_tpose_detector(always_tpose=True)
        manager = CalibrationManager(
            tpose_detector=detector,
            required_frames=60,
        )
        kp = _make_tpose_keypoints()

        # 10프레임 수집
        for _ in range(10):
            manager.process_frame(kp)
        assert manager.frame_count == 10

        # T-pose 중단
        detector.is_tpose.return_value = False
        manager.process_frame(kp)

        assert manager.frame_count == 0


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 60프레임 완료 시 complete
# ---------------------------------------------------------------------------


class TestCalibrationManagerComplete:
    """60프레임 수집 완료 시 complete 상태를 검증한다."""

    def test_60프레임_완료시_complete(self) -> None:
        """60프레임 수집 완료 시 state가 complete이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(60):
            status = manager.process_frame(kp, image=image)

        assert status.state == STATE_COMPLETE

    def test_60프레임_완료시_progress_1(self) -> None:
        """60프레임 수집 완료 시 progress가 1.0이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(60):
            status = manager.process_frame(kp, image=image)

        assert status.progress == 1.0

    def test_60프레임_완료시_is_calibrated_True(self) -> None:
        """60프레임 수집 완료 시 is_calibrated가 True이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(60):
            manager.process_frame(kp, image=image)

        assert manager.is_calibrated is True

    def test_complete_메시지에_완료_안내(self) -> None:
        """complete 상태 메시지에 완료 안내가 포함되어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            status = manager.process_frame(kp, image=image)

        assert "완료" in status.message

    def test_커스텀_required_frames(self) -> None:
        """커스텀 required_frames로 완료를 검증한다."""
        manager, _ = _make_calibration_manager(required_frames=10)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _i in range(10):
            status = manager.process_frame(kp, image=image)

        assert status.state == STATE_COMPLETE
        assert manager.is_calibrated is True


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 진행률 선형 증가
# ---------------------------------------------------------------------------


class TestCalibrationManager진행률:
    """캘리브레이션 진행률이 선형으로 증가함을 검증한다."""

    def test_30프레임시_progress_약_0_5(self) -> None:
        """30프레임 수집 시 progress가 약 0.5이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()

        for _ in range(30):
            manager.process_frame(kp)

        assert manager.calibration_progress == pytest.approx(0.5, abs=0.01)

    def test_15프레임시_progress_약_0_25(self) -> None:
        """15프레임 수집 시 progress가 약 0.25이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()

        for _ in range(15):
            manager.process_frame(kp)

        assert manager.calibration_progress == pytest.approx(0.25, abs=0.01)

    def test_progress_1_초과하지_않음(self) -> None:
        """progress는 1.0을 초과하지 않아야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(10):
            manager.process_frame(kp, image=image)

        assert manager.calibration_progress <= 1.0


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 완료 후 추가 프레임 무시
# ---------------------------------------------------------------------------


class TestCalibrationManager완료후무시:
    """캘리브레이션 완료 후 추가 프레임 무시를 검증한다."""

    def test_complete_후_추가프레임_무시(self) -> None:
        """complete 상태에서 추가 프레임은 complete를 유지해야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        # 완료
        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True

        # 추가 프레임
        status = manager.process_frame(kp, image=image)

        assert status.state == STATE_COMPLETE
        assert manager.is_calibrated is True

    def test_complete_후_is_calibrated_유지(self) -> None:
        """complete 후에도 is_calibrated가 True를 유지해야 한다."""
        manager, _ = _make_calibration_manager(required_frames=3)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(3):
            manager.process_frame(kp, image=image)

        # 10번 더 호출
        for _ in range(10):
            manager.process_frame(kp, image=image)

        assert manager.is_calibrated is True


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 키 추정 EMA 통합
# ---------------------------------------------------------------------------


class TestCalibrationManager키추정:
    """매 프레임 키 추정 EMA 업데이트를 검증한다."""

    def test_매_프레임_height_estimate_호출(self) -> None:
        """T-pose 프레임마다 HeightEstimator.estimate()가 호출되어야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()
        depth = np.ones((480, 640), dtype=np.float32) * 2.0

        call_count = 5
        for _ in range(call_count):
            manager.process_frame(kp, depth_map=depth)

        assert mocks["height"].estimate.call_count == call_count

    def test_depth_None이면_height_estimate_미호출(self) -> None:
        """depth_map이 None이면 HeightEstimator.estimate()가 호출되지 않아야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()

        manager.process_frame(kp, depth_map=None)

        mocks["height"].estimate.assert_not_called()


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — HMR 2.0 추론 (마지막 프레임)
# ---------------------------------------------------------------------------


class TestCalibrationManagerHMR추론:
    """60프레임 완료 시 HMR 2.0 추론을 검증한다."""

    def test_완료시_hmr_calibrate_1회_호출(self) -> None:
        """60프레임 완료 시 HMRCalibrator.calibrate()가 1회 호출되어야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=10)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(10):
            manager.process_frame(kp, image=image)

        mocks["hmr"].calibrate.assert_called_once()

    def test_미완료시_hmr_calibrate_미호출(self) -> None:
        """미완료 시 HMRCalibrator.calibrate()가 호출되지 않아야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(30):
            manager.process_frame(kp, image=image)

        mocks["hmr"].calibrate.assert_not_called()

    def test_완료시_calibration_result_저장(self) -> None:
        """완료 시 calibration_result가 저장되어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        assert manager.calibration_result is not None


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 선형 치수 수집
# ---------------------------------------------------------------------------


class TestCalibrationManager선형치수:
    """매 프레임 선형 치수 수집을 검증한다."""

    def test_매_프레임_measurement_calculate_호출(self) -> None:
        """T-pose 프레임마다 calculate()가 호출되어야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()

        call_count = 5
        for _ in range(call_count):
            manager.process_frame(kp)

        assert mocks["measurement"].calculate.call_count == call_count

    def test_수집된_measurements_누적(self) -> None:
        """수집된 measurements가 프레임 수만큼 누적되어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=60)
        kp = _make_tpose_keypoints()

        for _ in range(10):
            manager.process_frame(kp)

        assert len(manager.collected_measurements) == 10


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — reset()
# ---------------------------------------------------------------------------


class TestCalibrationManagerReset:
    """reset() 호출 시 전체 상태 초기화를 검증한다."""

    def test_reset_후_is_calibrated_False(self) -> None:
        """reset() 후 is_calibrated가 False이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True

        manager.reset()

        assert manager.is_calibrated is False

    def test_reset_후_calibration_progress_0(self) -> None:
        """reset() 후 calibration_progress가 0.0이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert manager.calibration_progress == 0.0

    def test_reset_후_frame_count_0(self) -> None:
        """reset() 후 frame_count가 0이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert manager.frame_count == 0

    def test_reset_후_state_idle(self) -> None:
        """reset() 후 state가 idle이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert manager.state == STATE_IDLE

    def test_reset_후_재캘리브레이션_가능(self) -> None:
        """reset() 후 재캘리브레이션이 가능해야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        # 첫 캘리브레이션
        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True

        # 리셋
        manager.reset()

        # 재캘리브레이션
        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True

    def test_reset_시_hmr_calibrator_reset_호출(self) -> None:
        """reset() 시 HMRCalibrator.reset()이 호출되어야 한다."""
        manager, mocks = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        mocks["hmr"].reset.assert_called()

    def test_reset_후_collected_measurements_비움(self) -> None:
        """reset() 후 collected_measurements가 비어있어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert len(manager.collected_measurements) == 0

    def test_reset_후_calibration_result_None(self) -> None:
        """reset() 후 calibration_result가 None이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert manager.calibration_result is None

    def test_reset_후_reference_height_None(self) -> None:
        """reset() 후 reference_height_cm가 None이어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(5):
            manager.process_frame(kp, image=image)

        manager.reset()

        assert manager.reference_height_cm is None


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — 참조 키 저장
# ---------------------------------------------------------------------------


class TestCalibrationManager참조키저장:
    """캘리브레이션 완료 시 참조 키 저장을 검증한다."""

    def test_완료시_reference_height_저장(self) -> None:
        """완료 시 HeightEstimator의 stable_height_cm이 참조 키로 저장되어야 한다."""
        manager, mocks = _make_calibration_manager(
            required_frames=5,
            height_cm=172.5,
        )
        kp = _make_tpose_keypoints()
        image = _make_test_image()
        depth = np.ones((480, 640), dtype=np.float32) * 2.0

        for _ in range(5):
            manager.process_frame(kp, depth_map=depth, image=image)

        assert manager.reference_height_cm == 172.5


# ---------------------------------------------------------------------------
# BDD: RecalibrationTrigger — 초기 상태
# ---------------------------------------------------------------------------


class TestRecalibrationTrigger초기상태:
    """RecalibrationTrigger 초기 상태를 검증한다."""

    def test_기본_생성(self) -> None:
        """기본 파라미터로 생성 가능해야 한다."""
        trigger = RecalibrationTrigger()
        assert trigger.height_drift_cm == DEFAULT_HEIGHT_DRIFT_CM
        assert trigger.height_drift_seconds == DEFAULT_HEIGHT_DRIFT_SECONDS
        assert trigger.depth_valid_threshold == DEFAULT_DEPTH_VALID_THRESHOLD
        assert trigger.depth_invalid_seconds == DEFAULT_DEPTH_INVALID_SECONDS

    def test_정상_값으로_update시_False(self) -> None:
        """정상 범위의 값으로 update()하면 False이어야 한다."""
        trigger = RecalibrationTrigger()

        result = trigger.update(
            current_height_cm=170.0,
            reference_height_cm=170.0,
            depth_valid_ratio=0.95,
            timestamp=0.0,
        )

        assert result is False

    def test_커스텀_파라미터_생성(self) -> None:
        """커스텀 파라미터로 생성 가능해야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=3.0,
            height_drift_seconds=10.0,
            depth_valid_threshold=0.9,
            depth_invalid_seconds=5.0,
        )
        assert trigger.height_drift_cm == 3.0
        assert trigger.height_drift_seconds == 10.0
        assert trigger.depth_valid_threshold == 0.9
        assert trigger.depth_invalid_seconds == 5.0


# ---------------------------------------------------------------------------
# BDD: RecalibrationTrigger — 키 드리프트 감지
# ---------------------------------------------------------------------------


class TestRecalibrationTrigger키드리프트:
    """키 드리프트 재캘리브레이션 트리거를 검증한다."""

    def test_키_드리프트_5cm_이상_5초_연속_트리거(self) -> None:
        """키 드리프트 10cm가 5초 연속이면 재캘리브레이션이 트리거되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current = 180.0  # 드리프트 10cm

        # 5초 동안 매 0.1초마다 update
        result = False
        for i in range(60):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=current,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is True

    def test_키_드리프트_5cm_미만_트리거_안됨(self) -> None:
        """키 드리프트 3cm는 5초 연속이어도 트리거되지 않아야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current = 173.0  # 드리프트 3cm (임계값 미만)

        result = False
        for i in range(60):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=current,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is False

    def test_키_드리프트_5초_미만_트리거_안됨(self) -> None:
        """키 드리프트 10cm가 3초(5초 미만)이면 트리거되지 않아야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current = 180.0  # 드리프트 10cm

        # 3초만 update (30프레임, 매 0.1초)
        result = False
        for i in range(30):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=current,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is False

    def test_키_드리프트_중간_정상_복귀시_타이머_리셋(self) -> None:
        """키 드리프트 중간에 정상으로 복귀하면 타이머가 리셋되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current_drift = 180.0
        current_normal = 170.0

        # 4초 동안 드리프트
        for i in range(40):
            trigger.update(
                current_height_cm=current_drift,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=i * 0.1,
            )

        # 정상으로 복귀 (타이머 리셋)
        trigger.update(
            current_height_cm=current_normal,
            reference_height_cm=reference,
            depth_valid_ratio=0.95,
            timestamp=4.0,
        )

        # 다시 3초 동안 드리프트 → 5초 미만이므로 트리거 안됨
        result = False
        for i in range(30):
            timestamp = 4.1 + i * 0.1
            result = trigger.update(
                current_height_cm=current_drift,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is False

    def test_키_드리프트_정확히_5cm에서_트리거_안됨(self) -> None:
        """키 드리프트가 정확히 5cm(임계값과 같음)이면 트리거되지 않아야 한다 (초과만)."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current = 175.0  # 드리프트 정확히 5cm

        result = False
        for i in range(60):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=current,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is False

    def test_키_드리프트_음수_방향(self) -> None:
        """키가 참조값보다 작은 방향으로도 드리프트를 감지해야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )
        reference = 170.0
        current = 160.0  # 드리프트 -10cm

        result = False
        for i in range(60):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=current,
                reference_height_cm=reference,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is True


# ---------------------------------------------------------------------------
# BDD: RecalibrationTrigger — Depth 유효율 저하 감지
# ---------------------------------------------------------------------------


class TestRecalibrationTriggerDepth유효율:
    """Depth 유효율 저하 재캘리브레이션 트리거를 검증한다."""

    def test_depth_유효율_80퍼_미만_3초_연속_트리거(self) -> None:
        """depth_valid_ratio < 0.8이 3초 연속이면 트리거되어야 한다."""
        trigger = RecalibrationTrigger(
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(40):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=170.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=timestamp,
            )

        assert result is True

    def test_depth_유효율_80퍼_이상_트리거_안됨(self) -> None:
        """depth_valid_ratio >= 0.8이면 3초 이상이어도 트리거되지 않아야 한다."""
        trigger = RecalibrationTrigger(
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(40):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=170.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.9,
                timestamp=timestamp,
            )

        assert result is False

    def test_depth_유효율_3초_미만_트리거_안됨(self) -> None:
        """depth_valid_ratio < 0.8이 2초(3초 미만)이면 트리거되지 않아야 한다."""
        trigger = RecalibrationTrigger(
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(20):
            timestamp = i * 0.1
            result = trigger.update(
                current_height_cm=170.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=timestamp,
            )

        assert result is False

    def test_depth_유효율_중간_복귀시_타이머_리셋(self) -> None:
        """depth 유효율이 중간에 정상 복귀하면 타이머가 리셋되어야 한다."""
        trigger = RecalibrationTrigger(
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        # 2초 동안 유효율 저하
        for i in range(20):
            trigger.update(
                current_height_cm=170.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=i * 0.1,
            )

        # 정상 복귀
        trigger.update(
            current_height_cm=170.0,
            reference_height_cm=170.0,
            depth_valid_ratio=0.9,
            timestamp=2.0,
        )

        # 다시 2초 동안 저하 → 3초 미만이므로 트리거 안됨
        result = False
        for i in range(20):
            timestamp = 2.1 + i * 0.1
            result = trigger.update(
                current_height_cm=170.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=timestamp,
            )

        assert result is False


# ---------------------------------------------------------------------------
# BDD: RecalibrationTrigger — reset()
# ---------------------------------------------------------------------------


class TestRecalibrationTriggerReset:
    """RecalibrationTrigger reset()을 검증한다."""

    def test_reset_후_타이머_초기화(self) -> None:
        """reset() 후 모든 내부 타이머가 초기화되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
        )

        # 4초 동안 드리프트 누적
        for i in range(40):
            trigger.update(
                current_height_cm=180.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.95,
                timestamp=i * 0.1,
            )

        # 리셋
        trigger.reset()

        # 리셋 후 3초만 드리프트 → 5초 미만이므로 트리거 안됨
        result = False
        for i in range(30):
            timestamp = 10.0 + i * 0.1
            result = trigger.update(
                current_height_cm=180.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.95,
                timestamp=timestamp,
            )

        assert result is False

    def test_reset_후_update_False(self) -> None:
        """reset() 직후 update()는 False이어야 한다."""
        trigger = RecalibrationTrigger()

        # 키 드리프트 누적
        for i in range(60):
            trigger.update(
                current_height_cm=190.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=i * 0.1,
            )

        trigger.reset()

        result = trigger.update(
            current_height_cm=190.0,
            reference_height_cm=170.0,
            depth_valid_ratio=0.5,
            timestamp=100.0,
        )

        assert result is False

    def test_repr_형식(self) -> None:
        """repr에 주요 파라미터가 포함되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            depth_valid_threshold=0.8,
        )
        r = repr(trigger)

        assert "RecalibrationTrigger" in r
        assert "5.0" in r
        assert "0.8" in r


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — check_recalibration_needed 통합
# ---------------------------------------------------------------------------


class TestCalibrationManagerRecalibration:
    """CalibrationManager에서 재캘리브레이션 필요 여부 확인을 검증한다."""

    def test_미캘리브레이션시_항상_False(self) -> None:
        """캘리브레이션 전에는 항상 False이어야 한다."""
        manager, _ = _make_calibration_manager()

        result = manager.check_recalibration_needed(
            height_cm=180.0,
            depth_valid_ratio=0.5,
        )

        assert result is False

    def test_캘리브레이션_후_정상값_False(self) -> None:
        """캘리브레이션 후 정상 값이면 False이어야 한다."""
        manager, _ = _make_calibration_manager(
            required_frames=5,
            height_cm=170.0,
        )
        kp = _make_tpose_keypoints()
        image = _make_test_image()
        depth = np.ones((480, 640), dtype=np.float32) * 2.0

        # 캘리브레이션 완료
        for _ in range(5):
            manager.process_frame(kp, depth_map=depth, image=image)
        assert manager.is_calibrated is True

        result = manager.check_recalibration_needed(
            height_cm=170.0,
            depth_valid_ratio=0.95,
        )

        assert result is False


# ---------------------------------------------------------------------------
# BDD: 복합 트리거 시나리오
# ---------------------------------------------------------------------------


class TestRecalibrationTrigger복합조건:
    """키 드리프트와 Depth 유효율 복합 조건을 검증한다."""

    def test_키_드리프트만_트리거(self) -> None:
        """키 드리프트만으로도 트리거되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(60):
            result = trigger.update(
                current_height_cm=180.0,
                reference_height_cm=170.0,
                depth_valid_ratio=0.95,  # depth 정상
                timestamp=i * 0.1,
            )

        assert result is True

    def test_depth만_트리거(self) -> None:
        """Depth 유효율만으로도 트리거되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(40):
            result = trigger.update(
                current_height_cm=170.0,  # 키 정상
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,
                timestamp=i * 0.1,
            )

        assert result is True

    def test_양쪽_동시_트리거(self) -> None:
        """키 드리프트와 Depth 유효율 모두 조건 충족 시 트리거되어야 한다."""
        trigger = RecalibrationTrigger(
            height_drift_cm=5.0,
            height_drift_seconds=5.0,
            depth_valid_threshold=0.8,
            depth_invalid_seconds=3.0,
        )

        result = False
        for i in range(60):
            result = trigger.update(
                current_height_cm=180.0,  # 드리프트 10cm
                reference_height_cm=170.0,
                depth_valid_ratio=0.5,  # 유효율 저하
                timestamp=i * 0.1,
            )

        assert result is True


# ---------------------------------------------------------------------------
# BDD: 통합 시나리오 — 전체 캘리브레이션 워크플로우
# ---------------------------------------------------------------------------


class TestCalibrationManager전체워크플로우:
    """전체 캘리브레이션 워크플로우를 검증한다."""

    def test_idle_collecting_complete_시퀀스(self) -> None:
        """idle → collecting → complete 전체 시퀀스를 검증한다."""
        manager, mocks = _make_calibration_manager(required_frames=10)
        kp = _make_tpose_keypoints()
        image = _make_test_image()
        depth = np.ones((480, 640), dtype=np.float32) * 2.0

        # idle 상태 확인
        assert manager.state == STATE_IDLE
        assert manager.is_calibrated is False

        # 첫 프레임 → collecting
        status = manager.process_frame(kp, depth_map=depth, image=image)
        assert status.state == STATE_COLLECTING
        assert manager.frame_count == 1

        # 중간 프레임 (9프레임 추가 → 총 10프레임)
        for _ in range(9):
            status = manager.process_frame(kp, depth_map=depth, image=image)

        # complete 확인
        assert status.state == STATE_COMPLETE
        assert manager.is_calibrated is True
        assert manager.calibration_progress == 1.0

        # 키 추정 호출 확인
        assert mocks["height"].estimate.call_count == 10

        # 선형 치수 수집 확인
        assert mocks["measurement"].calculate.call_count == 10

        # HMR 추론 1회 확인
        mocks["hmr"].calibrate.assert_called_once()

    def test_T_pose_중단_후_재시도_성공(self) -> None:
        """T-pose 중단 후 다시 시도하여 캘리브레이션 성공하는 워크플로우."""
        detector = _make_mock_tpose_detector(always_tpose=True)
        hmr = _make_mock_hmr_calibrator()
        manager = CalibrationManager(
            hmr_calibrator=hmr,
            tpose_detector=detector,
            required_frames=5,
        )
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        # 3프레임 수집
        for _ in range(3):
            manager.process_frame(kp, image=image)
        assert manager.frame_count == 3

        # T-pose 중단
        detector.is_tpose.return_value = False
        manager.process_frame(kp, image=image)
        assert manager.frame_count == 0

        # 다시 T-pose
        detector.is_tpose.return_value = True
        for _ in range(5):
            manager.process_frame(kp, image=image)

        assert manager.is_calibrated is True

    def test_캘리브레이션_리셋_재캘리브레이션(self) -> None:
        """캘리브레이션 → 리셋 → 재캘리브레이션 워크플로우."""
        manager, mocks = _make_calibration_manager(required_frames=5)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        # 첫 캘리브레이션
        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True

        # 리셋
        manager.reset()
        assert manager.is_calibrated is False

        # 재캘리브레이션
        for _ in range(5):
            manager.process_frame(kp, image=image)
        assert manager.is_calibrated is True


# ---------------------------------------------------------------------------
# BDD: CalibrationManager — repr
# ---------------------------------------------------------------------------


class TestCalibrationManager표현:
    """CalibrationManager __repr__을 검증한다."""

    def test_repr_형식(self) -> None:
        """repr에 주요 정보가 포함되어야 한다."""
        manager, _ = _make_calibration_manager()
        r = repr(manager)

        assert "CalibrationManager" in r
        assert "idle" in r
        assert "calibrated=False" in r

    def test_repr_캘리브레이션_후(self) -> None:
        """캘리브레이션 후 repr이 업데이트되어야 한다."""
        manager, _ = _make_calibration_manager(required_frames=3)
        kp = _make_tpose_keypoints()
        image = _make_test_image()

        for _ in range(3):
            manager.process_frame(kp, image=image)

        r = repr(manager)
        assert "complete" in r
        assert "calibrated=True" in r


# ---------------------------------------------------------------------------
# BDD: 상수 검증
# ---------------------------------------------------------------------------


class TestCalibrationManager상수:
    """캘리브레이션 관련 상수를 검증한다."""

    def test_CALIBRATION_FRAME_COUNT(self) -> None:
        """캘리브레이션 프레임 수는 60이어야 한다."""
        assert CALIBRATION_FRAME_COUNT == 60

    def test_STATE_IDLE(self) -> None:
        """STATE_IDLE은 'idle'이어야 한다."""
        assert STATE_IDLE == "idle"

    def test_STATE_COLLECTING(self) -> None:
        """STATE_COLLECTING은 'collecting'이어야 한다."""
        assert STATE_COLLECTING == "collecting"

    def test_STATE_COMPLETE(self) -> None:
        """STATE_COMPLETE은 'complete'이어야 한다."""
        assert STATE_COMPLETE == "complete"

    def test_MSG_IDLE_한국어(self) -> None:
        """idle 메시지는 한국어이어야 한다."""
        assert "T-pose" in MSG_IDLE

    def test_MSG_COMPLETE_한국어(self) -> None:
        """complete 메시지에 '완료'가 포함되어야 한다."""
        assert "완료" in MSG_COMPLETE

    def test_기본_키_드리프트_임계값(self) -> None:
        """기본 키 드리프트 임계값은 5.0cm이어야 한다."""
        assert DEFAULT_HEIGHT_DRIFT_CM == 5.0

    def test_기본_키_드리프트_시간(self) -> None:
        """기본 키 드리프트 시간은 5.0초이어야 한다."""
        assert DEFAULT_HEIGHT_DRIFT_SECONDS == 5.0

    def test_기본_depth_유효율_임계값(self) -> None:
        """기본 Depth 유효율 임계값은 0.8이어야 한다."""
        assert DEFAULT_DEPTH_VALID_THRESHOLD == 0.8

    def test_기본_depth_무효_시간(self) -> None:
        """기본 Depth 무효 시간은 3.0초이어야 한다."""
        assert DEFAULT_DEPTH_INVALID_SECONDS == 3.0
