"""관절 거리 기반 신체 치수 산출 테스트 (DATA-019-C).

3D 관절 위치(COCO 17 키포인트)에서 어깨너비, 소매길이, 몸통길이, 인심을
유클리드 거리로 산출하는 BodyMeasurementCalculator를 검증한다.
BDD 시나리오(body_measurements.feature) 기반 테스트이다.

모든 테스트는 해부학적으로 근사한 시뮬레이션 3D 관절 좌표를 사용하며
실제 카메라/추론 없이 실행 가능하다.
"""

from __future__ import annotations

import numpy as np
import pytest

from vision.body_measurements import (
    LEFT_ANKLE,
    LEFT_ELBOW,
    LEFT_HIP,
    LEFT_KNEE,
    LEFT_SHOULDER,
    LEFT_WRIST,
    METER_TO_CM,
    NUM_KEYPOINTS,
    RIGHT_ANKLE,
    RIGHT_ELBOW,
    RIGHT_HIP,
    RIGHT_KNEE,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
    SHOULDER_HEIGHT_RATIO_MAX,
    SHOULDER_HEIGHT_RATIO_MIN,
    SLEEVE_HEIGHT_RATIO_MAX,
    SLEEVE_HEIGHT_RATIO_MIN,
    BodyMeasurementCalculator,
    BodyMeasurements,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------

# 170cm 인물의 해부학적 근사 3D 관절 좌표 (미터 단위, 카메라 정면 기준)
# Y축: 아래 방향, Z축: 카메라 방향 (depth)
# 참고: 실제 관절 위치는 인물 체형/자세에 따라 다름

HEIGHT_170CM_M = 1.70


def _make_anatomical_joints_170cm() -> np.ndarray:
    """170cm 인물의 해부학적 근사 3D 관절 좌표 [17, 4]를 생성한다.

    모든 관절은 미터 단위, 카메라 좌표계(Y 아래, Z 전방).
    인물 정면 기준, depth(Z)는 2.0m로 통일.

    비율 참고 (인체 공학):
        - 어깨너비: 약 0.42m (170cm 기준 ~24.7%)
        - 소매길이: 약 0.58m (170cm 기준 ~34.1%)
        - 몸통길이: 약 0.48m (170cm 기준 ~28.2%)
        - 인심: 약 0.78m (170cm 기준 ~45.9%)
    """
    joints = np.zeros((NUM_KEYPOINTS, 4), dtype=np.float32)

    z_base = 2.0  # 기준 깊이 (미터)

    # 코 (0) — 머리 중심
    joints[0] = [0.0, 0.0, z_base, 1.0]

    # 눈 (1, 2)
    joints[1] = [-0.03, -0.01, z_base, 1.0]  # 왼눈
    joints[2] = [0.03, -0.01, z_base, 1.0]   # 오른눈

    # 귀 (3, 4)
    joints[3] = [-0.07, 0.0, z_base, 1.0]    # 왼귀
    joints[4] = [0.07, 0.0, z_base, 1.0]     # 오른귀

    # 어깨 (5, 6) — 어깨너비 약 0.42m
    joints[LEFT_SHOULDER] = [-0.21, 0.15, z_base, 1.0]   # 왼쪽 어깨
    joints[RIGHT_SHOULDER] = [0.21, 0.15, z_base, 1.0]   # 오른쪽 어깨

    # 팔꿈치 (7, 8) — 어깨에서 약 0.30m 아래
    joints[LEFT_ELBOW] = [-0.23, 0.45, z_base, 1.0]      # 왼쪽 팔꿈치
    joints[RIGHT_ELBOW] = [0.23, 0.45, z_base, 1.0]      # 오른쪽 팔꿈치

    # 손목 (9, 10) — 팔꿈치에서 약 0.28m 아래
    joints[LEFT_WRIST] = [-0.24, 0.73, z_base, 1.0]      # 왼쪽 손목
    joints[RIGHT_WRIST] = [0.24, 0.73, z_base, 1.0]      # 오른쪽 손목

    # 엉덩이 (11, 12) — 어깨에서 약 0.48m 아래
    joints[LEFT_HIP] = [-0.10, 0.63, z_base, 1.0]        # 왼쪽 엉덩이
    joints[RIGHT_HIP] = [0.10, 0.63, z_base, 1.0]        # 오른쪽 엉덩이

    # 무릎 (13, 14) — 엉덩이에서 약 0.42m 아래
    joints[LEFT_KNEE] = [-0.10, 1.05, z_base, 1.0]       # 왼쪽 무릎
    joints[RIGHT_KNEE] = [0.10, 1.05, z_base, 1.0]       # 오른쪽 무릎

    # 발목 (15, 16) — 무릎에서 약 0.42m 아래
    joints[LEFT_ANKLE] = [-0.10, 1.47, z_base, 1.0]      # 왼쪽 발목
    joints[RIGHT_ANKLE] = [0.10, 1.47, z_base, 1.0]      # 오른쪽 발목

    return joints


def _make_all_invalid_joints() -> np.ndarray:
    """모든 관절의 valid 플래그가 0인 [17, 4] 배열을 생성한다."""
    joints = np.zeros((NUM_KEYPOINTS, 4), dtype=np.float32)
    # valid 열은 이미 0
    return joints


def _invalidate_joints(
    joints: np.ndarray,
    indices: list[int],
) -> np.ndarray:
    """지정된 관절의 valid 플래그를 0으로 설정한 복사본을 반환한다."""
    result = joints.copy()
    for idx in indices:
        result[idx, 3] = 0.0
    return result


# ===========================================================================
# BDD: BodyMeasurements 데이터클래스 기본 생성
# ===========================================================================


class TestBodyMeasurements데이터클래스:
    """BodyMeasurements 데이터클래스 기본 동작을 검증한다."""

    def test_필드_존재(self) -> None:
        """BodyMeasurements에 6개 필드가 있어야 한다."""
        m = BodyMeasurements(
            shoulder_cm=42.0,
            sleeve_cm=58.0,
            torso_cm=48.0,
            inseam_cm=78.0,
            height_cm=170.0,
            valid=True,
        )
        assert m.shoulder_cm == 42.0
        assert m.sleeve_cm == 58.0
        assert m.torso_cm == 48.0
        assert m.inseam_cm == 78.0
        assert m.height_cm == 170.0
        assert m.valid is True

    def test_frozen_불변성(self) -> None:
        """frozen=True이므로 필드 수정 시 에러가 발생해야 한다."""
        m = BodyMeasurements(
            shoulder_cm=42.0,
            sleeve_cm=58.0,
            torso_cm=48.0,
            inseam_cm=78.0,
            height_cm=170.0,
            valid=True,
        )
        with pytest.raises(AttributeError):
            m.shoulder_cm = 50.0  # type: ignore[misc]


# ===========================================================================
# BDD: joint_distance — 3D 유클리드 거리
# ===========================================================================


class TestJointDistance:
    """joint_distance() 정적 메서드를 검증한다."""

    def test_3_4_0_삼각형_거리(self) -> None:
        """(0,0,0)과 (3,4,0) 사이 거리는 5.0이어야 한다."""
        p1 = np.array([0.0, 0.0, 0.0])
        p2 = np.array([3.0, 4.0, 0.0])
        dist = BodyMeasurementCalculator.joint_distance(p1, p2)
        assert dist == pytest.approx(5.0)

    def test_동일점_거리_0(self) -> None:
        """동일한 두 점 사이 거리는 0.0이어야 한다."""
        p = np.array([1.0, 2.0, 3.0])
        dist = BodyMeasurementCalculator.joint_distance(p, p)
        assert dist == pytest.approx(0.0)

    def test_3D_대각선_거리(self) -> None:
        """(0,0,0)과 (1,1,1) 사이 거리는 sqrt(3)이어야 한다."""
        p1 = np.array([0.0, 0.0, 0.0])
        p2 = np.array([1.0, 1.0, 1.0])
        dist = BodyMeasurementCalculator.joint_distance(p1, p2)
        assert dist == pytest.approx(np.sqrt(3.0))

    def test_음수_좌표_거리(self) -> None:
        """음수 좌표에서도 거리가 올바르게 계산되어야 한다."""
        p1 = np.array([-1.0, -2.0, -3.0])
        p2 = np.array([1.0, 2.0, 3.0])
        expected = np.sqrt(4 + 16 + 36)  # sqrt(56)
        dist = BodyMeasurementCalculator.joint_distance(p1, p2)
        assert dist == pytest.approx(expected)


# ===========================================================================
# BDD: calculate — 기본 동작
# ===========================================================================


class TestCalculate기본동작:
    """모든 관절이 유효한 경우 4종 치수 산출을 검증한다."""

    def test_4종_치수_양수(self) -> None:
        """모든 관절 유효 시 shoulder/sleeve/torso/inseam이 양수이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        assert result.shoulder_cm > 0
        assert result.sleeve_cm > 0
        assert result.torso_cm > 0
        assert result.inseam_cm > 0

    def test_valid_True(self) -> None:
        """모든 관절 유효 시 valid가 True이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        assert result.valid is True

    def test_height_cm_전달(self) -> None:
        """height_cm이 결과에 포함되어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        assert result.height_cm == pytest.approx(170.0)


class TestCalculateWithoutHeight:
    """키 정보 없이도 치수 산출이 가능함을 검증한다."""

    def test_height_None_치수_산출(self) -> None:
        """height_cm=None이어도 4종 치수가 양수이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=None)

        result = calc.calculate(joints)

        assert result.shoulder_cm > 0
        assert result.sleeve_cm > 0
        assert result.torso_cm > 0
        assert result.inseam_cm > 0
        assert result.valid is True

    def test_height_None_결과_height_0(self) -> None:
        """height_cm=None이면 결과의 height_cm은 0.0이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=None)

        result = calc.calculate(joints)

        assert result.height_cm == pytest.approx(0.0)


# ===========================================================================
# BDD: calculate — 양쪽 비교 로직
# ===========================================================================


class TestCalculate양쪽소매비교:
    """소매길이 양쪽 비교 로직을 검증한다."""

    def test_양쪽_유효_시_평균(self) -> None:
        """양쪽 팔 관절이 모두 유효하면 sleeve_cm은 좌우 평균이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 직접 계산하여 검증
        left_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[LEFT_SHOULDER, :3], joints[LEFT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[LEFT_ELBOW, :3], joints[LEFT_WRIST, :3]
            )
        )
        right_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_SHOULDER, :3], joints[RIGHT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_ELBOW, :3], joints[RIGHT_WRIST, :3]
            )
        )
        expected_cm = (left_sleeve + right_sleeve) / 2.0 * METER_TO_CM

        assert result.sleeve_cm == pytest.approx(expected_cm, rel=1e-5)

    def test_왼쪽만_유효(self) -> None:
        """왼쪽 팔만 유효하면 sleeve_cm은 왼쪽 소매 길이이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        # 오른쪽 팔 관절 무효화
        joints = _invalidate_joints(
            joints, [RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_WRIST]
        )
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 왼쪽 소매 길이 직접 계산
        left_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[LEFT_SHOULDER, :3], joints[LEFT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[LEFT_ELBOW, :3], joints[LEFT_WRIST, :3]
            )
        )
        expected_cm = left_sleeve * METER_TO_CM

        assert result.sleeve_cm == pytest.approx(expected_cm, rel=1e-5)

    def test_오른쪽만_유효(self) -> None:
        """오른쪽 팔만 유효하면 sleeve_cm은 오른쪽 소매 길이이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        # 왼쪽 팔 관절 무효화
        joints = _invalidate_joints(
            joints, [LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST]
        )
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 오른쪽 소매 길이 직접 계산
        right_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_SHOULDER, :3], joints[RIGHT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_ELBOW, :3], joints[RIGHT_WRIST, :3]
            )
        )
        expected_cm = right_sleeve * METER_TO_CM

        assert result.sleeve_cm == pytest.approx(expected_cm, rel=1e-5)


class TestCalculate양쪽인심비교:
    """인심 양쪽 비교 로직을 검증한다."""

    def test_양쪽_유효_시_평균(self) -> None:
        """양쪽 다리 관절이 모두 유효하면 inseam_cm은 좌우 평균이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 직접 계산
        left_inseam = (
            BodyMeasurementCalculator.joint_distance(
                joints[LEFT_HIP, :3], joints[LEFT_KNEE, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[LEFT_KNEE, :3], joints[LEFT_ANKLE, :3]
            )
        )
        right_inseam = (
            BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_HIP, :3], joints[RIGHT_KNEE, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_KNEE, :3], joints[RIGHT_ANKLE, :3]
            )
        )
        expected_cm = (left_inseam + right_inseam) / 2.0 * METER_TO_CM

        assert result.inseam_cm == pytest.approx(expected_cm, rel=1e-5)

    def test_왼쪽_다리만_유효(self) -> None:
        """왼쪽 다리만 유효하면 inseam_cm은 왼쪽 인심이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        joints = _invalidate_joints(
            joints, [RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE]
        )
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        left_inseam = (
            BodyMeasurementCalculator.joint_distance(
                joints[LEFT_HIP, :3], joints[LEFT_KNEE, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[LEFT_KNEE, :3], joints[LEFT_ANKLE, :3]
            )
        )
        expected_cm = left_inseam * METER_TO_CM

        assert result.inseam_cm == pytest.approx(expected_cm, rel=1e-5)


# ===========================================================================
# BDD: calculate — 유효성 검증
# ===========================================================================


class TestCalculate유효성검증:
    """유효성 판정 로직을 검증한다."""

    def test_어깨_무효_시_valid_False(self) -> None:
        """양쪽 어깨가 모두 무효이면 valid가 False이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        joints = _invalidate_joints(joints, [LEFT_SHOULDER, RIGHT_SHOULDER])
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        assert result.valid is False
        assert result.shoulder_cm == pytest.approx(0.0)

    def test_모든_관절_무효_시_치수_0(self) -> None:
        """모든 관절이 무효이면 모든 치수가 0.0이어야 한다."""
        joints = _make_all_invalid_joints()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        assert result.shoulder_cm == pytest.approx(0.0)
        assert result.sleeve_cm == pytest.approx(0.0)
        assert result.torso_cm == pytest.approx(0.0)
        assert result.inseam_cm == pytest.approx(0.0)
        assert result.valid is False

    def test_어깨만_유효_나머지_무효(self) -> None:
        """어깨만 유효하고 나머지 모두 무효이면 valid=False이어야 한다.

        valid 조건: 어깨 > 0 AND (소매 > 0 OR 몸통 > 0 OR 인심 > 0)
        어깨만 유효하면 소매/몸통/인심이 0 → valid=False
        """
        joints = _make_all_invalid_joints()
        # 양쪽 어깨만 유효하게 설정
        joints[LEFT_SHOULDER] = [-0.21, 0.15, 2.0, 1.0]
        joints[RIGHT_SHOULDER] = [0.21, 0.15, 2.0, 1.0]
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        assert result.shoulder_cm > 0
        assert result.valid is False  # 어깨 외 치수가 없으므로


# ===========================================================================
# BDD: calculate — 비율 검증
# ===========================================================================


class TestCalculate비율검증:
    """키 대비 치수 비율을 검증한다."""

    def test_어깨_키_비율_범위(self) -> None:
        """어깨/키 비율이 0.20~0.30 범위이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        ratio = result.shoulder_cm / result.height_cm
        assert SHOULDER_HEIGHT_RATIO_MIN <= ratio <= SHOULDER_HEIGHT_RATIO_MAX, (
            f"어깨/키 비율 {ratio:.3f}이 범위 "
            f"[{SHOULDER_HEIGHT_RATIO_MIN}, {SHOULDER_HEIGHT_RATIO_MAX}] 밖"
        )

    def test_소매_키_비율_범위(self) -> None:
        """소매/키 비율이 0.30~0.40 범위이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        ratio = result.sleeve_cm / result.height_cm
        assert SLEEVE_HEIGHT_RATIO_MIN <= ratio <= SLEEVE_HEIGHT_RATIO_MAX, (
            f"소매/키 비율 {ratio:.3f}이 범위 "
            f"[{SLEEVE_HEIGHT_RATIO_MIN}, {SLEEVE_HEIGHT_RATIO_MAX}] 밖"
        )


# ===========================================================================
# BDD: calculate — 입력 형태 검증
# ===========================================================================


class TestCalculate입력검증:
    """입력 배열 형태 검증을 검증한다."""

    def test_17x3_ValueError(self) -> None:
        """[17, 3] 형태 입력은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32)
        calc = BodyMeasurementCalculator()

        with pytest.raises(ValueError, match="4개 값"):
            calc.calculate(bad_input)

    def test_15x4_ValueError(self) -> None:
        """[15, 4] 형태 입력은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((15, 4), dtype=np.float32)
        calc = BodyMeasurementCalculator()

        with pytest.raises(ValueError, match="17"):
            calc.calculate(bad_input)

    def test_1차원_ValueError(self) -> None:
        """1차원 배열은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros(68, dtype=np.float32)
        calc = BodyMeasurementCalculator()

        with pytest.raises(ValueError, match="2차원"):
            calc.calculate(bad_input)

    def test_3차원_ValueError(self) -> None:
        """3차원 배열은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((1, NUM_KEYPOINTS, 4), dtype=np.float32)
        calc = BodyMeasurementCalculator()

        with pytest.raises(ValueError, match="2차원"):
            calc.calculate(bad_input)


# ===========================================================================
# BDD: 미터 → cm 변환
# ===========================================================================


class TestCalculate단위변환:
    """미터 → cm 변환 정확성을 검증한다."""

    def test_cm_단위_출력(self) -> None:
        """결과 치수가 cm 단위이어야 한다.

        170cm 인물의 어깨너비는 대략 40~46cm(미터로 0.40~0.46m).
        cm 변환 시 40~46 범위에 있어야 한다.
        """
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 어깨너비 40~46cm 검증 (합리적 범위)
        assert 35.0 <= result.shoulder_cm <= 50.0, (
            f"어깨너비 {result.shoulder_cm:.1f}cm이 합리적 범위 밖"
        )

    def test_미터_직접_계산과_일치(self) -> None:
        """직접 미터 단위 거리 * 100과 결과가 일치해야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 어깨너비 직접 계산 (미터)
        shoulder_m = BodyMeasurementCalculator.joint_distance(
            joints[LEFT_SHOULDER, :3], joints[RIGHT_SHOULDER, :3]
        )
        expected_cm = shoulder_m * METER_TO_CM

        assert result.shoulder_cm == pytest.approx(expected_cm, rel=1e-5)


# ===========================================================================
# 어깨너비 정확도 검증
# ===========================================================================


class TestCalculate어깨너비정확도:
    """어깨너비 계산 정확도를 검증한다."""

    def test_170cm_인물_어깨너비(self) -> None:
        """170cm 인물의 어깨너비가 약 42cm이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator(height_cm=170.0)

        result = calc.calculate(joints)

        # 0.42m = 42cm (좌우 어깨 사이 0.21 + 0.21)
        assert result.shoulder_cm == pytest.approx(42.0, abs=1.0)


# ===========================================================================
# 몸통길이 계산 검증
# ===========================================================================


class TestCalculate몸통길이:
    """몸통길이 계산을 검증한다."""

    def test_어깨중점_엉덩이중점_거리(self) -> None:
        """몸통길이가 어깨 중점-엉덩이 중점 거리 * 100이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 직접 계산
        shoulder_mid = (joints[LEFT_SHOULDER, :3] + joints[RIGHT_SHOULDER, :3]) / 2.0
        hip_mid = (joints[LEFT_HIP, :3] + joints[RIGHT_HIP, :3]) / 2.0
        expected_cm = BodyMeasurementCalculator.joint_distance(
            shoulder_mid, hip_mid
        ) * METER_TO_CM

        assert result.torso_cm == pytest.approx(expected_cm, rel=1e-5)

    def test_엉덩이_무효_시_몸통_0(self) -> None:
        """양쪽 엉덩이 무효 시 torso_cm이 0이어야 한다."""
        joints = _make_anatomical_joints_170cm()
        joints = _invalidate_joints(joints, [LEFT_HIP, RIGHT_HIP])
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        assert result.torso_cm == pytest.approx(0.0)


# ===========================================================================
# 초기화 및 속성 검증
# ===========================================================================


class TestCalculator초기화:
    """BodyMeasurementCalculator 초기화를 검증한다."""

    def test_height_cm_속성(self) -> None:
        """height_cm 속성이 초기화 값과 동일해야 한다."""
        calc = BodyMeasurementCalculator(height_cm=175.0)
        assert calc.height_cm == pytest.approx(175.0)

    def test_height_None_속성(self) -> None:
        """height_cm=None 시 속성이 None이어야 한다."""
        calc = BodyMeasurementCalculator(height_cm=None)
        assert calc.height_cm is None

    def test_repr_형식(self) -> None:
        """repr에 height_cm 정보가 포함되어야 한다."""
        calc = BodyMeasurementCalculator(height_cm=170.0)
        r = repr(calc)
        assert "height_cm=170.0" in r

    def test_기본_초기화(self) -> None:
        """인자 없이 초기화 시 height_cm=None이어야 한다."""
        calc = BodyMeasurementCalculator()
        assert calc.height_cm is None


# ===========================================================================
# 비대칭 관절 위치 테스트
# ===========================================================================


class TestCalculate비대칭:
    """좌우 비대칭 관절 위치에서의 양쪽 비교 로직을 검증한다."""

    def test_소매_비대칭_좌_길고_우_짧으면_평균(self) -> None:
        """좌우 소매 길이가 다르면 평균이 사용되어야 한다."""
        joints = _make_anatomical_joints_170cm()
        # 왼쪽 손목을 더 아래로 이동 (소매 길이 증가)
        joints[LEFT_WRIST] = [-0.24, 0.83, 2.0, 1.0]  # 10cm 더 아래
        calc = BodyMeasurementCalculator()

        result = calc.calculate(joints)

        # 직접 계산
        left_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[LEFT_SHOULDER, :3], joints[LEFT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[LEFT_ELBOW, :3], joints[LEFT_WRIST, :3]
            )
        )
        right_sleeve = (
            BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_SHOULDER, :3], joints[RIGHT_ELBOW, :3]
            )
            + BodyMeasurementCalculator.joint_distance(
                joints[RIGHT_ELBOW, :3], joints[RIGHT_WRIST, :3]
            )
        )
        expected_cm = (left_sleeve + right_sleeve) / 2.0 * METER_TO_CM

        assert result.sleeve_cm == pytest.approx(expected_cm, rel=1e-5)
        # 좌가 더 길어야 함
        assert left_sleeve > right_sleeve
