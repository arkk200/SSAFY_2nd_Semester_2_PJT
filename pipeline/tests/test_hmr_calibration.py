"""HMR 2.0 캘리브레이션 테스트 (DATA-019).

T-pose 감지 및 HMR 캘리브레이션 로직을 검증한다.
BDD 시나리오(hmr_calibration.feature) 기반 테스트이다.

모든 테스트는 mock 기반으로 실제 HMR 2.0 모델 없이 실행 가능하다.
T-pose 감지는 순수 numpy 기하학 계산으로 동작한다.
"""

from __future__ import annotations

import numpy as np
import pytest

from vision.hmr_calibration import (
    IDX_LEFT_SHOULDER,
    IDX_LEFT_WRIST,
    IDX_RIGHT_SHOULDER,
    SMPL_POSE_DIM,
    SMPL_SHAPE_DIM,
    TPOSE_KEYPOINT_INDICES,
    CalibrationResult,
    HMRCalibrator,
    TPoseDetector,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------

# COCO 17 키포인트 수
NUM_KEYPOINTS = 17


def _make_tpose_keypoints(
    confidence: float = 0.9,
    arm_angle_deg: float = 0.0,
) -> np.ndarray:
    """T-pose 형태의 COCO 17 키포인트를 생성한다.

    양팔이 수평(arm_angle_deg=0)이면 완벽한 T-pose이다.
    arm_angle_deg > 0 이면 양팔이 아래로 기울어진다.

    COCO 17 키포인트 배치:
        - 중심 (코): (320, 200)
        - 어깨: (250, 300) / (390, 300)
        - 팔꿈치: 어깨에서 외측으로 70px
        - 손목: 팔꿈치에서 외측으로 70px
        - 나머지: 대략적 위치

    Args:
        confidence: 모든 키포인트의 confidence 값
        arm_angle_deg: 양팔의 수평 기준 기울기 (도 단위, 양수=아래)

    Returns:
        [17, 3] float32 키포인트 배열 (x, y, confidence)
    """
    keypoints = np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32)

    # 기본 confidence 설정
    keypoints[:, 2] = confidence

    # 몸통 중심 키포인트 (0~4: 코, 눈, 귀)
    keypoints[0] = [320, 200, confidence]  # 코
    keypoints[1] = [310, 190, confidence]  # 왼쪽 눈
    keypoints[2] = [330, 190, confidence]  # 오른쪽 눈
    keypoints[3] = [290, 200, confidence]  # 왼쪽 귀
    keypoints[4] = [350, 200, confidence]  # 오른쪽 귀

    # 어깨
    left_shoulder = np.array([250.0, 300.0])
    right_shoulder = np.array([390.0, 300.0])
    keypoints[IDX_LEFT_SHOULDER] = [left_shoulder[0], left_shoulder[1], confidence]
    keypoints[IDX_RIGHT_SHOULDER] = [right_shoulder[0], right_shoulder[1], confidence]

    # 팔 각도 계산 (라디안)
    angle_rad = np.radians(arm_angle_deg)
    arm_length = 70.0  # 어깨→팔꿈치 / 팔꿈치→손목 거리 (px)

    # 왼팔 (어깨에서 왼쪽으로 뻗음 → dx < 0)
    left_dx = -arm_length * np.cos(angle_rad)
    left_dy = arm_length * np.sin(angle_rad)

    left_elbow = left_shoulder + np.array([left_dx, left_dy])
    left_wrist = left_elbow + np.array([left_dx, left_dy])
    keypoints[7] = [left_elbow[0], left_elbow[1], confidence]  # 왼팔꿈치
    keypoints[9] = [left_wrist[0], left_wrist[1], confidence]  # 왼손목

    # 오른팔 (어깨에서 오른쪽으로 뻗음 → dx > 0)
    right_dx = arm_length * np.cos(angle_rad)
    right_dy = arm_length * np.sin(angle_rad)

    right_elbow = right_shoulder + np.array([right_dx, right_dy])
    right_wrist = right_elbow + np.array([right_dx, right_dy])
    keypoints[8] = [right_elbow[0], right_elbow[1], confidence]  # 오른팔꿈치
    keypoints[10] = [right_wrist[0], right_wrist[1], confidence]  # 오른손목

    # 하체 (11~16: 엉덩이, 무릎, 발목)
    keypoints[11] = [280, 450, confidence]  # 왼 엉덩이
    keypoints[12] = [360, 450, confidence]  # 오른 엉덩이
    keypoints[13] = [280, 550, confidence]  # 왼 무릎
    keypoints[14] = [360, 550, confidence]  # 오른 무릎
    keypoints[15] = [280, 650, confidence]  # 왼 발목
    keypoints[16] = [360, 650, confidence]  # 오른 발목

    return keypoints


def _make_arms_down_keypoints(confidence: float = 0.9) -> np.ndarray:
    """양팔이 아래로 내려간 키포인트를 생성한다.

    팔이 몸통 옆으로 내려간 자세 (T-pose 아님).

    Returns:
        [17, 3] float32 키포인트 배열
    """
    # 양팔이 90도 아래로 내려간 자세
    return _make_tpose_keypoints(confidence=confidence, arm_angle_deg=90.0)


def _make_one_arm_up_keypoints(confidence: float = 0.9) -> np.ndarray:
    """왼팔만 수평이고 오른팔은 아래로 내려간 키포인트를 생성한다.

    Returns:
        [17, 3] float32 키포인트 배열
    """
    keypoints = _make_tpose_keypoints(confidence=confidence, arm_angle_deg=0.0)

    # 오른팔만 아래로 내림 (90도)
    right_shoulder = keypoints[IDX_RIGHT_SHOULDER, :2]
    arm_length = 70.0
    angle_rad = np.radians(90.0)

    right_dx = arm_length * np.cos(angle_rad)
    right_dy = arm_length * np.sin(angle_rad)

    right_elbow = right_shoulder + np.array([right_dx, right_dy])
    right_wrist = right_elbow + np.array([right_dx, right_dy])

    keypoints[8] = [right_elbow[0], right_elbow[1], confidence]
    keypoints[10] = [right_wrist[0], right_wrist[1], confidence]

    return keypoints


def _make_test_image(
    height: int = 480,
    width: int = 640,
) -> np.ndarray:
    """테스트용 더미 이미지를 생성한다.

    Returns:
        [H, W, 3] uint8 이미지
    """
    return np.zeros((height, width, 3), dtype=np.uint8)


# ---------------------------------------------------------------------------
# BDD: CalibrationResult 데이터 구조
# ---------------------------------------------------------------------------


class TestCalibrationResult데이터구조:
    """CalibrationResult 데이터 구조를 검증한다."""

    def test_shape_params_numpy_배열(self) -> None:
        """shape_params는 numpy 배열이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        assert isinstance(result.shape_params, np.ndarray)

    def test_pose_params_numpy_배열(self) -> None:
        """pose_params는 numpy 배열이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        assert isinstance(result.pose_params, np.ndarray)

    def test_shape_params_형태_10(self) -> None:
        """shape_params는 (10,) 형태이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        assert result.shape_params.shape == (SMPL_SHAPE_DIM,)

    def test_pose_params_형태_72(self) -> None:
        """pose_params는 (72,) 형태이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        assert result.pose_params.shape == (SMPL_POSE_DIM,)

    def test_timestamp_양수(self) -> None:
        """timestamp는 양수이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.5,
        )
        assert result.timestamp > 0

    def test_vertices_None_허용(self) -> None:
        """vertices는 None일 수 있다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        assert result.vertices is None

    def test_vertices_numpy_배열(self) -> None:
        """vertices가 주어지면 numpy 배열이어야 한다."""
        verts = np.zeros((6890, 3), dtype=np.float32)
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=verts,
            timestamp=1.0,
        )
        assert isinstance(result.vertices, np.ndarray)
        assert result.vertices.shape == (6890, 3)

    def test_frozen_dataclass(self) -> None:
        """CalibrationResult는 불변(frozen)이어야 한다."""
        result = CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=1.0,
        )
        with pytest.raises(AttributeError):
            result.timestamp = 2.0  # type: ignore[misc]


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — T-pose 감지 성공
# ---------------------------------------------------------------------------


class TestTPoseDetectorT자세감지성공:
    """양팔 수평 T-pose 자세 감지 성공을 검증한다."""

    def test_완벽한_T_pose_감지(self) -> None:
        """양팔이 완벽히 수평인 자세는 T-pose로 감지되어야 한다."""
        detector = TPoseDetector()
        keypoints = _make_tpose_keypoints(arm_angle_deg=0.0)

        result = detector.is_tpose(keypoints)

        assert result is True

    def test_약간_기울어진_T_pose_감지(self) -> None:
        """양팔이 약간(10도) 기울어져도 T-pose로 감지되어야 한다."""
        detector = TPoseDetector(angle_tolerance=30.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=10.0)

        result = detector.is_tpose(keypoints)

        assert result is True

    def test_허용_범위_경계값_감지(self) -> None:
        """양팔이 허용 범위 경계(29도)일 때 T-pose로 감지되어야 한다."""
        detector = TPoseDetector(angle_tolerance=30.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=29.0)

        result = detector.is_tpose(keypoints)

        assert result is True


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — T-pose가 아닌 자세
# ---------------------------------------------------------------------------


class TestTPoseDetectorT자세아닌자세:
    """T-pose가 아닌 자세 감지를 검증한다."""

    def test_양팔_내려간_자세_미감지(self) -> None:
        """양팔이 아래로 내려간 자세는 T-pose가 아니어야 한다."""
        detector = TPoseDetector()
        keypoints = _make_arms_down_keypoints()

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_양팔_45도_기울기_미감지(self) -> None:
        """양팔이 45도 기울어지면 기본 tolerance(30도)로 감지 실패해야 한다."""
        detector = TPoseDetector(angle_tolerance=30.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=45.0)

        result = detector.is_tpose(keypoints)

        assert result is False


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — 한쪽 팔만 수평
# ---------------------------------------------------------------------------


class TestTPoseDetector한쪽팔만수평:
    """한쪽 팔만 수평인 자세 감지를 검증한다."""

    def test_왼팔만_수평_오른팔_내림(self) -> None:
        """왼팔만 수평이고 오른팔이 내려가면 T-pose가 아니어야 한다."""
        detector = TPoseDetector()
        keypoints = _make_one_arm_up_keypoints()

        result = detector.is_tpose(keypoints)

        assert result is False


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — 낮은 confidence
# ---------------------------------------------------------------------------


class TestTPoseDetector낮은Confidence:
    """낮은 confidence 키포인트 처리를 검증한다."""

    def test_전체_confidence_낮음(self) -> None:
        """모든 키포인트의 confidence가 낮으면 T-pose 미감지이어야 한다."""
        detector = TPoseDetector(confidence_threshold=0.8)
        keypoints = _make_tpose_keypoints(confidence=0.3)

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_팔_키포인트_confidence만_낮음(self) -> None:
        """팔 키포인트 중 하나의 confidence만 낮아도 미감지이어야 한다."""
        detector = TPoseDetector(confidence_threshold=0.8)
        keypoints = _make_tpose_keypoints(confidence=0.9)

        # 왼쪽 손목의 confidence만 낮게 설정
        keypoints[IDX_LEFT_WRIST, 2] = 0.3

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_confidence_정확히_threshold일때(self) -> None:
        """confidence가 정확히 threshold와 같으면 감지되어야 한다 (>=)."""
        threshold = 0.8
        detector = TPoseDetector(confidence_threshold=threshold)
        keypoints = _make_tpose_keypoints(confidence=threshold)

        result = detector.is_tpose(keypoints)

        assert result is True


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — 커스텀 angle_tolerance
# ---------------------------------------------------------------------------


class TestTPoseDetector커스텀AngleTolerance:
    """커스텀 angle_tolerance 설정을 검증한다."""

    def test_좁은_tolerance에서_15도_미감지(self) -> None:
        """angle_tolerance=10일 때 15도 기울기는 미감지이어야 한다."""
        detector = TPoseDetector(angle_tolerance=10.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=15.0)

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_넓은_tolerance에서_20도_감지(self) -> None:
        """angle_tolerance=30일 때 20도 기울기는 감지되어야 한다."""
        detector = TPoseDetector(angle_tolerance=30.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=20.0)

        result = detector.is_tpose(keypoints)

        assert result is True

    def test_tolerance_정확히_경계에서_미감지(self) -> None:
        """각도가 tolerance를 약간 초과하면 미감지이어야 한다."""
        detector = TPoseDetector(angle_tolerance=10.0)
        keypoints = _make_tpose_keypoints(arm_angle_deg=11.0)

        result = detector.is_tpose(keypoints)

        assert result is False


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — 엣지 케이스
# ---------------------------------------------------------------------------


class TestTPoseDetector엣지케이스:
    """TPoseDetector 엣지 케이스를 검증한다."""

    def test_빈_키포인트(self) -> None:
        """빈 키포인트 배열은 False를 반환해야 한다."""
        detector = TPoseDetector()
        keypoints = np.zeros((0, 3), dtype=np.float32)

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_키포인트_부족(self) -> None:
        """11개 미만의 키포인트는 False를 반환해야 한다."""
        detector = TPoseDetector()
        keypoints = np.zeros((5, 3), dtype=np.float32)

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_1차원_키포인트(self) -> None:
        """1차원 배열은 False를 반환해야 한다."""
        detector = TPoseDetector()
        keypoints = np.zeros(51, dtype=np.float32)

        result = detector.is_tpose(keypoints)

        assert result is False

    def test_속성_접근(self) -> None:
        """confidence_threshold와 angle_tolerance 속성이 올바르게 반환되어야 한다."""
        detector = TPoseDetector(confidence_threshold=0.7, angle_tolerance=25.0)

        assert detector.confidence_threshold == 0.7
        assert detector.angle_tolerance == 25.0

    def test_repr_형식(self) -> None:
        """repr에 주요 파라미터가 포함되어야 한다."""
        detector = TPoseDetector(confidence_threshold=0.7, angle_tolerance=25.0)
        r = repr(detector)

        assert "TPoseDetector" in r
        assert "0.7" in r
        assert "25.0" in r


# ---------------------------------------------------------------------------
# BDD: TPoseDetector — 각도 계산 정확도
# ---------------------------------------------------------------------------


class TestTPoseDetector각도계산:
    """TPoseDetector 내부 각도 계산 정확도를 검증한다."""

    def test_수평_벡터_0도(self) -> None:
        """수평 오른쪽 벡터는 0도이어야 한다."""
        shoulder = np.array([100.0, 200.0])
        wrist = np.array([200.0, 200.0])

        angle = TPoseDetector._compute_arm_angle(shoulder, wrist)

        assert angle == pytest.approx(0.0, abs=0.1)

    def test_수직_아래_벡터_90도(self) -> None:
        """수직 아래 벡터는 90도이어야 한다."""
        shoulder = np.array([100.0, 200.0])
        wrist = np.array([100.0, 300.0])

        angle = TPoseDetector._compute_arm_angle(shoulder, wrist)

        assert angle == pytest.approx(90.0, abs=0.1)

    def test_수평_왼쪽_벡터_180도(self) -> None:
        """수평 왼쪽 벡터는 ±180도이어야 한다."""
        shoulder = np.array([200.0, 200.0])
        wrist = np.array([100.0, 200.0])

        angle = TPoseDetector._compute_arm_angle(shoulder, wrist)

        assert abs(angle) == pytest.approx(180.0, abs=0.1)

    def test_45도_기울기(self) -> None:
        """45도 기울기가 올바르게 계산되어야 한다."""
        shoulder = np.array([100.0, 200.0])
        wrist = np.array([200.0, 300.0])

        angle = TPoseDetector._compute_arm_angle(shoulder, wrist)

        assert angle == pytest.approx(45.0, abs=0.1)


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — 캘리브레이션 전 상태
# ---------------------------------------------------------------------------


class TestHMRCalibrator초기상태:
    """HMRCalibrator 초기 상태를 검증한다."""

    def test_생성_직후_미캘리브레이션(self) -> None:
        """생성 직후 is_calibrated는 False이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")

        assert calibrator.is_calibrated is False

    def test_생성_직후_cached_result_None(self) -> None:
        """생성 직후 cached_result는 None이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")

        assert calibrator.cached_result is None

    def test_device_속성(self) -> None:
        """device 속성이 올바르게 반환되어야 한다."""
        calibrator = HMRCalibrator(device="cpu")

        assert calibrator.device == "cpu"

    def test_tpose_detector_속성(self) -> None:
        """tpose_detector가 기본 생성되어야 한다."""
        calibrator = HMRCalibrator(device="cpu")

        assert isinstance(calibrator.tpose_detector, TPoseDetector)

    def test_커스텀_tpose_detector_주입(self) -> None:
        """커스텀 TPoseDetector를 주입할 수 있어야 한다."""
        custom_detector = TPoseDetector(confidence_threshold=0.5)
        calibrator = HMRCalibrator(device="cpu", tpose_detector=custom_detector)

        assert calibrator.tpose_detector is custom_detector
        assert calibrator.tpose_detector.confidence_threshold == 0.5


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — HMR 미설치 시 폴백 캘리브레이션
# ---------------------------------------------------------------------------


class TestHMRCalibrator폴백캘리브레이션:
    """HMR 미설치 시 기본 SMPL 파라미터 폴백을 검증한다."""

    def test_T_pose에서_CalibrationResult_반환(self) -> None:
        """T-pose 입력 시 CalibrationResult가 반환되어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        assert isinstance(result, CalibrationResult)

    def test_shape_params_형태(self) -> None:
        """shape_params는 (10,) 형태이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        assert result.shape_params.shape == (SMPL_SHAPE_DIM,)

    def test_pose_params_형태(self) -> None:
        """pose_params는 (72,) 형태이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        assert result.pose_params.shape == (SMPL_POSE_DIM,)

    def test_폴백_shape_params_zeros(self) -> None:
        """HMR 미설치 시 shape_params는 zeros이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        np.testing.assert_array_equal(
            result.shape_params, np.zeros(SMPL_SHAPE_DIM, dtype=np.float32)
        )

    def test_폴백_pose_params_zeros(self) -> None:
        """HMR 미설치 시 pose_params는 zeros이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        np.testing.assert_array_equal(
            result.pose_params, np.zeros(SMPL_POSE_DIM, dtype=np.float32)
        )

    def test_폴백_vertices_None(self) -> None:
        """HMR 미설치 시 vertices는 None이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        assert result.vertices is None

    def test_timestamp_양수(self) -> None:
        """캘리브레이션 결과의 timestamp는 양수이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is not None
        assert result.timestamp > 0


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — 캘리브레이션 결과 캐싱
# ---------------------------------------------------------------------------


class TestHMRCalibrator캐싱:
    """캘리브레이션 결과 캐싱을 검증한다."""

    def test_캘리브레이션_후_is_calibrated_True(self) -> None:
        """성공적 캘리브레이션 후 is_calibrated는 True이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        calibrator.calibrate(image, keypoints)

        assert calibrator.is_calibrated is True

    def test_캘리브레이션_후_cached_result_존재(self) -> None:
        """성공적 캘리브레이션 후 cached_result가 있어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        calibrator.calibrate(image, keypoints)

        assert calibrator.cached_result is not None

    def test_중복_캘리브레이션_캐시_반환(self) -> None:
        """이미 캘리브레이션된 상태에서 다시 호출하면 캐시를 반환해야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result1 = calibrator.calibrate(image, keypoints)
        result2 = calibrator.calibrate(image, keypoints)

        # 동일한 객체여야 한다 (새로운 추론 없음)
        assert result1 is result2

    def test_캐싱_후_다른_키포인트로_호출해도_캐시_반환(self) -> None:
        """캐싱된 후에는 다른 키포인트로 호출해도 캐시를 반환해야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints1 = _make_tpose_keypoints(confidence=0.9)

        result1 = calibrator.calibrate(image, keypoints1)

        # 다른 키포인트로 재호출
        keypoints2 = _make_tpose_keypoints(confidence=0.85)
        result2 = calibrator.calibrate(image, keypoints2)

        assert result1 is result2


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — T-pose 미감지 시 None 반환
# ---------------------------------------------------------------------------


class TestHMRCalibratorT자세미감지:
    """T-pose가 아닌 자세에서의 캘리브레이션을 검증한다."""

    def test_T_pose_아닌_자세_None_반환(self) -> None:
        """T-pose가 아닌 자세로 calibrate()하면 None이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_arms_down_keypoints()

        result = calibrator.calibrate(image, keypoints)

        assert result is None

    def test_T_pose_아닌_자세_is_calibrated_False(self) -> None:
        """T-pose 미감지 후 is_calibrated는 False이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_arms_down_keypoints()

        calibrator.calibrate(image, keypoints)

        assert calibrator.is_calibrated is False

    def test_낮은_confidence_None_반환(self) -> None:
        """낮은 confidence 키포인트로 calibrate()하면 None이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints(confidence=0.2)

        result = calibrator.calibrate(image, keypoints)

        assert result is None


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — reset()
# ---------------------------------------------------------------------------


class TestHMRCalibratorReset:
    """reset() 호출 시 캐시 초기화를 검증한다."""

    def test_reset_후_is_calibrated_False(self) -> None:
        """reset() 후 is_calibrated는 False이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        calibrator.calibrate(image, keypoints)
        assert calibrator.is_calibrated is True

        calibrator.reset()

        assert calibrator.is_calibrated is False

    def test_reset_후_cached_result_None(self) -> None:
        """reset() 후 cached_result는 None이어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        calibrator.calibrate(image, keypoints)
        assert calibrator.cached_result is not None

        calibrator.reset()

        assert calibrator.cached_result is None

    def test_reset_후_재캘리브레이션_가능(self) -> None:
        """reset() 후 다시 캘리브레이션할 수 있어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        result1 = calibrator.calibrate(image, keypoints)
        calibrator.reset()
        result2 = calibrator.calibrate(image, keypoints)

        # 새로운 결과 (다른 객체)
        assert result1 is not result2
        assert result2 is not None


# ---------------------------------------------------------------------------
# BDD: HMRCalibrator — repr
# ---------------------------------------------------------------------------


class TestHMRCalibrator표현:
    """HMRCalibrator __repr__을 검증한다."""

    def test_repr_형식(self) -> None:
        """repr에 주요 정보가 포함되어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        r = repr(calibrator)

        assert "HMRCalibrator" in r
        assert "cpu" in r

    def test_repr_캘리브레이션_상태(self) -> None:
        """repr에 캘리브레이션 상태가 포함되어야 한다."""
        calibrator = HMRCalibrator(device="cpu")
        r = repr(calibrator)
        assert "is_calibrated=False" in r

        image = _make_test_image()
        keypoints = _make_tpose_keypoints()
        calibrator.calibrate(image, keypoints)

        r = repr(calibrator)
        assert "is_calibrated=True" in r


# ---------------------------------------------------------------------------
# BDD: 상수 검증
# ---------------------------------------------------------------------------


class TestHMRCalibration상수:
    """HMR 캘리브레이션 상수를 검증한다."""

    def test_SMPL_SHAPE_DIM(self) -> None:
        """SMPL shape 차원은 10이어야 한다."""
        assert SMPL_SHAPE_DIM == 10

    def test_SMPL_POSE_DIM(self) -> None:
        """SMPL pose 차원은 72이어야 한다."""
        assert SMPL_POSE_DIM == 72

    def test_TPOSE_KEYPOINT_INDICES_6개(self) -> None:
        """T-pose 감지에 사용되는 키포인트는 6개이어야 한다."""
        assert len(TPOSE_KEYPOINT_INDICES) == 6

    def test_TPOSE_KEYPOINT_INDICES_범위(self) -> None:
        """T-pose 키포인트 인덱스는 5~10 범위이어야 한다."""
        for idx in TPOSE_KEYPOINT_INDICES:
            assert 5 <= idx <= 10


# ---------------------------------------------------------------------------
# BDD: 통합 시나리오 — 전체 캘리브레이션 워크플로우
# ---------------------------------------------------------------------------


class TestHMRCalibration통합워크플로우:
    """전체 캘리브레이션 워크플로우를 검증한다."""

    def test_감지_후_캘리브레이션_성공_워크플로우(self) -> None:
        """T-pose 감지 → 캘리브레이션 → 캐싱 전체 워크플로우를 검증한다."""
        detector = TPoseDetector(confidence_threshold=0.8, angle_tolerance=30.0)
        calibrator = HMRCalibrator(device="cpu", tpose_detector=detector)
        image = _make_test_image()
        keypoints = _make_tpose_keypoints(confidence=0.9, arm_angle_deg=5.0)

        # 1. T-pose 감지
        assert detector.is_tpose(keypoints) is True

        # 2. 캘리브레이션
        result = calibrator.calibrate(image, keypoints)
        assert result is not None
        assert calibrator.is_calibrated is True

        # 3. 캐싱 확인
        cached = calibrator.cached_result
        assert cached is result

        # 4. shape/pose 형태 확인
        assert result.shape_params.shape == (SMPL_SHAPE_DIM,)
        assert result.pose_params.shape == (SMPL_POSE_DIM,)

    def test_비T_pose_후_T_pose로_캘리브레이션(self) -> None:
        """비-T-pose 실패 후 T-pose로 캘리브레이션 성공하는 워크플로우."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()

        # 1. 비-T-pose 시도 → 실패
        bad_kp = _make_arms_down_keypoints()
        result1 = calibrator.calibrate(image, bad_kp)
        assert result1 is None
        assert calibrator.is_calibrated is False

        # 2. T-pose 시도 → 성공
        good_kp = _make_tpose_keypoints()
        result2 = calibrator.calibrate(image, good_kp)
        assert result2 is not None
        assert calibrator.is_calibrated is True

    def test_리셋_후_재캘리브레이션_워크플로우(self) -> None:
        """캘리브레이션 → 리셋 → 재캘리브레이션 워크플로우를 검증한다."""
        calibrator = HMRCalibrator(device="cpu")
        image = _make_test_image()
        keypoints = _make_tpose_keypoints()

        # 1. 첫 캘리브레이션
        result1 = calibrator.calibrate(image, keypoints)
        assert result1 is not None

        # 2. 리셋
        calibrator.reset()
        assert calibrator.is_calibrated is False
        assert calibrator.cached_result is None

        # 3. 재캘리브레이션
        result2 = calibrator.calibrate(image, keypoints)
        assert result2 is not None
        assert result1 is not result2  # 새로운 객체
