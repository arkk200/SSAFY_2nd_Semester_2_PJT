"""신체 치수 산출 모듈 (DATA-019-C, DATA-019-D).

DATA-019-C: 관절 거리 기반 선형 치수 (어깨너비, 소매길이, 몸통길이, 인심)
DATA-019-D: SMPL 메쉬 기반 둘레 치수 (가슴둘레, 허리둘레, 엉덩이둘레)

[DATA-019-C] 3D 관절 위치(COCO 17 키포인트)에서 유클리드 거리로 선형 치수를 산출한다.
[DATA-019-D] SMPL 메쉬(6890 정점)에서 수평 단면 슬라이싱 + 볼록 껍질 둘레로 둘레 치수를 산출한다.

COCO 17 키포인트 인덱스:
    0: nose, 1: left_eye, 2: right_eye, 3: left_ear, 4: right_ear
    5: left_shoulder, 6: right_shoulder
    7: left_elbow, 8: right_elbow
    9: left_wrist, 10: right_wrist
    11: left_hip, 12: right_hip
    13: left_knee, 14: right_knee
    15: left_ankle, 16: right_ankle

선형 치수 계산 공식:
    - 어깨너비: ||P5 - P6||
    - 소매길이: 좌 ||P5-P7|| + ||P7-P9||, 우 ||P6-P8|| + ||P8-P10||
    - 몸통길이: ||(P5+P6)/2 - (P11+P12)/2||
    - 인심: 좌 ||P11-P13|| + ||P13-P15||, 우 ||P12-P14|| + ||P14-P16||

둘레 치수 계산 공식:
    - SMPL 메쉬의 특정 y 높이에서 수평 슬라이스 추출
    - x, z 좌표를 2D 평면에 투영
    - 볼록 껍질(Convex Hull) 둘레 = 외곽 점 순서대로 거리 합산
    - height_scale 보정: circumference * sqrt(height_scale)

사용법:
    # 선형 치수
    calculator = BodyMeasurementCalculator(height_cm=170.0)
    measurements = calculator.calculate(joint_positions_3d)

    # 둘레 치수
    measurer = SMPLMeasurer()
    circumferences = measurer.measure_circumferences(vertices, height_scale=1.0)

참조:
    - DATA-019 (HMR 2.0 캘리브레이션)
    - DATA-019-A (DepthDeprojector)
    - DATA-019-B (HeightEstimator)
    - pipeline/core/types.py (BodyState)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# COCO 17 키포인트 수
NUM_KEYPOINTS = 17

# COCO 17 키포인트 인덱스 매핑
LEFT_SHOULDER = 5
RIGHT_SHOULDER = 6
LEFT_ELBOW = 7
RIGHT_ELBOW = 8
LEFT_WRIST = 9
RIGHT_WRIST = 10
LEFT_HIP = 11
RIGHT_HIP = 12
LEFT_KNEE = 13
RIGHT_KNEE = 14
LEFT_ANKLE = 15
RIGHT_ANKLE = 16

# 미터 → cm 변환 계수
METER_TO_CM = 100.0

# 키 대비 비율 검증 범위 (경고용, 결과 무효화하지 않음)
SHOULDER_HEIGHT_RATIO_MIN = 0.20
SHOULDER_HEIGHT_RATIO_MAX = 0.30
SLEEVE_HEIGHT_RATIO_MIN = 0.30
SLEEVE_HEIGHT_RATIO_MAX = 0.40


# ---------------------------------------------------------------------------
# BodyMeasurements 데이터클래스
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BodyMeasurements:
    """신체 치수 결과.

    3D 관절 위치에서 유클리드 거리 기반으로 산출된 4종 선형 치수.
    모든 값은 cm 단위이다.

    Attributes:
        shoulder_cm: 어깨너비 (양쪽 어깨 3D 유클리드 거리)
        sleeve_cm: 소매길이 (어깨→팔꿈치→손목 경로 합)
        torso_cm: 몸통길이 (어깨 중점→엉덩이 중점 거리)
        inseam_cm: 인심 (엉덩이→무릎→발목 경로 합)
        height_cm: 키 참조값 (비율 검증용, 0.0이면 미제공)
        valid: 유효 여부 (핵심 관절 유효 + 최소 치수 > 0)
    """

    shoulder_cm: float
    sleeve_cm: float
    torso_cm: float
    inseam_cm: float
    height_cm: float
    valid: bool


# ---------------------------------------------------------------------------
# BodyMeasurementCalculator
# ---------------------------------------------------------------------------


class BodyMeasurementCalculator:
    """3D 관절 위치에서 신체 치수를 산출한다.

    COCO 17 키포인트의 3D 좌표([17, 4]: X, Y, Z, valid)를 입력받아
    어깨너비, 소매길이, 몸통길이, 인심 4종 치수를 유클리드 거리로 계산한다.

    양쪽(좌/우) 비교 로직:
        - 양쪽 모두 유효 → 평균
        - 한쪽만 유효 → 해당 값 사용
        - 양쪽 모두 무효 → 0.0

    키(height_cm) 제공 시 비율 검증을 수행하여 경고를 로깅한다.

    Attributes:
        height_cm: 키 참조값 (cm). None이면 비율 검증 생략
    """

    def __init__(self, height_cm: float | None = None) -> None:
        """BodyMeasurementCalculator를 초기화한다.

        Args:
            height_cm: 키 참조값 (cm). None이면 비율 검증 생략
        """
        self._height_cm = height_cm

        logger.info(
            "BodyMeasurementCalculator 초기화 완료",
            height_cm=height_cm,
        )

    def calculate(self, joint_positions_3d: np.ndarray) -> BodyMeasurements:
        """3D 관절 위치에서 4종 신체 치수를 산출한다.

        입력 배열은 [17, 4] 형태이어야 하며, 각 행은 (X, Y, Z, valid) 형식이다.
        valid == 1.0인 관절만 계산에 사용된다.
        좌표는 미터 단위이며, 결과는 cm 단위로 변환된다.

        Args:
            joint_positions_3d: 3D 관절 위치 [17, 4] (X, Y, Z, valid) — 미터 단위

        Returns:
            BodyMeasurements: 4종 치수 + 키 참조값 + 유효 여부

        Raises:
            ValueError: 입력 형태가 [17, 4]가 아닌 경우
        """
        self._validate_input(joint_positions_3d)

        # 좌표와 유효 플래그 분리
        coords = joint_positions_3d[:, :3]  # [17, 3]
        valid_flags = joint_positions_3d[:, 3]  # [17]

        # 어깨너비 계산
        shoulder_m = self._calculate_shoulder(coords, valid_flags)

        # 소매길이 계산
        sleeve_m = self._calculate_sleeve(coords, valid_flags)

        # 몸통길이 계산
        torso_m = self._calculate_torso(coords, valid_flags)

        # 인심 계산
        inseam_m = self._calculate_inseam(coords, valid_flags)

        # 미터 → cm 변환
        shoulder_cm = shoulder_m * METER_TO_CM
        sleeve_cm = sleeve_m * METER_TO_CM
        torso_cm = torso_m * METER_TO_CM
        inseam_cm = inseam_m * METER_TO_CM

        # 키 참조값
        height_cm = self._height_cm if self._height_cm is not None else 0.0

        # 유효성 판정: 어깨 + 최소 1종 이상 치수 > 0
        is_valid = shoulder_cm > 0.0 and (
            sleeve_cm > 0.0 or torso_cm > 0.0 or inseam_cm > 0.0
        )

        # 비율 검증 (경고만, 무효화하지 않음)
        if is_valid and self._height_cm is not None and self._height_cm > 0:
            self._check_proportions(shoulder_cm, sleeve_cm, self._height_cm)

        result = BodyMeasurements(
            shoulder_cm=shoulder_cm,
            sleeve_cm=sleeve_cm,
            torso_cm=torso_cm,
            inseam_cm=inseam_cm,
            height_cm=height_cm,
            valid=is_valid,
        )

        logger.debug(
            "신체 치수 산출 완료",
            shoulder_cm=round(shoulder_cm, 1),
            sleeve_cm=round(sleeve_cm, 1),
            torso_cm=round(torso_cm, 1),
            inseam_cm=round(inseam_cm, 1),
            valid=is_valid,
        )

        return result

    @staticmethod
    def joint_distance(p1: np.ndarray, p2: np.ndarray) -> float:
        """두 3D 점 사이의 유클리드 거리를 계산한다.

        Args:
            p1: 첫 번째 3D 점 [3]
            p2: 두 번째 3D 점 [3]

        Returns:
            3D 유클리드 거리
        """
        return float(np.linalg.norm(p1 - p2))

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _validate_input(self, joint_positions_3d: np.ndarray) -> None:
        """입력 배열의 형태를 검증한다.

        Args:
            joint_positions_3d: 입력 배열

        Raises:
            ValueError: 형태가 [17, 4]가 아닌 경우
        """
        if joint_positions_3d.ndim != 2:
            msg = (
                f"입력 배열은 2차원이어야 합니다. "
                f"현재: {joint_positions_3d.ndim}차원"
            )
            raise ValueError(msg)

        if joint_positions_3d.shape[0] != NUM_KEYPOINTS:
            msg = (
                f"키포인트 수가 {NUM_KEYPOINTS}이어야 합니다. "
                f"현재: {joint_positions_3d.shape[0]}"
            )
            raise ValueError(msg)

        if joint_positions_3d.shape[1] != 4:
            msg = (
                f"각 키포인트는 4개 값(X, Y, Z, valid)이어야 합니다. "
                f"현재: {joint_positions_3d.shape[1]}"
            )
            raise ValueError(msg)

    def _is_valid(self, valid_flags: np.ndarray, idx: int) -> bool:
        """특정 관절의 유효 여부를 확인한다.

        Args:
            valid_flags: 유효 플래그 배열 [17]
            idx: 관절 인덱스

        Returns:
            valid flag가 1.0 이상이면 True
        """
        return bool(valid_flags[idx] >= 1.0)

    def _calculate_shoulder(
        self, coords: np.ndarray, valid_flags: np.ndarray
    ) -> float:
        """어깨너비를 계산한다 (미터).

        양쪽 어깨(P5, P6) 사이 3D 유클리드 거리.

        Args:
            coords: 3D 좌표 [17, 3]
            valid_flags: 유효 플래그 [17]

        Returns:
            어깨너비 (미터). 관절 무효 시 0.0
        """
        if not (
            self._is_valid(valid_flags, LEFT_SHOULDER)
            and self._is_valid(valid_flags, RIGHT_SHOULDER)
        ):
            return 0.0

        return self.joint_distance(
            coords[LEFT_SHOULDER], coords[RIGHT_SHOULDER]
        )

    def _calculate_sleeve(
        self, coords: np.ndarray, valid_flags: np.ndarray
    ) -> float:
        """소매길이를 계산한다 (미터).

        좌: ||P5→P7|| + ||P7→P9|| (어깨→팔꿈치→손목)
        우: ||P6→P8|| + ||P8→P10||
        양쪽 유효 시 평균, 한쪽만 유효 시 해당 값.

        Args:
            coords: 3D 좌표 [17, 3]
            valid_flags: 유효 플래그 [17]

        Returns:
            소매길이 (미터). 양쪽 모두 무효 시 0.0
        """
        left_valid = (
            self._is_valid(valid_flags, LEFT_SHOULDER)
            and self._is_valid(valid_flags, LEFT_ELBOW)
            and self._is_valid(valid_flags, LEFT_WRIST)
        )
        right_valid = (
            self._is_valid(valid_flags, RIGHT_SHOULDER)
            and self._is_valid(valid_flags, RIGHT_ELBOW)
            and self._is_valid(valid_flags, RIGHT_WRIST)
        )

        left_len = 0.0
        right_len = 0.0

        if left_valid:
            left_len = (
                self.joint_distance(coords[LEFT_SHOULDER], coords[LEFT_ELBOW])
                + self.joint_distance(coords[LEFT_ELBOW], coords[LEFT_WRIST])
            )

        if right_valid:
            right_len = (
                self.joint_distance(coords[RIGHT_SHOULDER], coords[RIGHT_ELBOW])
                + self.joint_distance(coords[RIGHT_ELBOW], coords[RIGHT_WRIST])
            )

        return self._average_valid(left_len, left_valid, right_len, right_valid)

    def _calculate_torso(
        self, coords: np.ndarray, valid_flags: np.ndarray
    ) -> float:
        """몸통길이를 계산한다 (미터).

        어깨 중점(P5+P6)/2 → 엉덩이 중점(P11+P12)/2 사이 거리.
        4개 관절(양쪽 어깨, 양쪽 엉덩이) 모두 유효해야 한다.

        Args:
            coords: 3D 좌표 [17, 3]
            valid_flags: 유효 플래그 [17]

        Returns:
            몸통길이 (미터). 관절 무효 시 0.0
        """
        required = [LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP]
        if not all(self._is_valid(valid_flags, idx) for idx in required):
            return 0.0

        shoulder_mid = (coords[LEFT_SHOULDER] + coords[RIGHT_SHOULDER]) / 2.0
        hip_mid = (coords[LEFT_HIP] + coords[RIGHT_HIP]) / 2.0

        return self.joint_distance(shoulder_mid, hip_mid)

    def _calculate_inseam(
        self, coords: np.ndarray, valid_flags: np.ndarray
    ) -> float:
        """인심을 계산한다 (미터).

        좌: ||P11→P13|| + ||P13→P15|| (엉덩이→무릎→발목)
        우: ||P12→P14|| + ||P14→P16||
        양쪽 유효 시 평균, 한쪽만 유효 시 해당 값.

        Args:
            coords: 3D 좌표 [17, 3]
            valid_flags: 유효 플래그 [17]

        Returns:
            인심 (미터). 양쪽 모두 무효 시 0.0
        """
        left_valid = (
            self._is_valid(valid_flags, LEFT_HIP)
            and self._is_valid(valid_flags, LEFT_KNEE)
            and self._is_valid(valid_flags, LEFT_ANKLE)
        )
        right_valid = (
            self._is_valid(valid_flags, RIGHT_HIP)
            and self._is_valid(valid_flags, RIGHT_KNEE)
            and self._is_valid(valid_flags, RIGHT_ANKLE)
        )

        left_len = 0.0
        right_len = 0.0

        if left_valid:
            left_len = (
                self.joint_distance(coords[LEFT_HIP], coords[LEFT_KNEE])
                + self.joint_distance(coords[LEFT_KNEE], coords[LEFT_ANKLE])
            )

        if right_valid:
            right_len = (
                self.joint_distance(coords[RIGHT_HIP], coords[RIGHT_KNEE])
                + self.joint_distance(coords[RIGHT_KNEE], coords[RIGHT_ANKLE])
            )

        return self._average_valid(left_len, left_valid, right_len, right_valid)

    @staticmethod
    def _average_valid(
        left_val: float,
        left_valid: bool,
        right_val: float,
        right_valid: bool,
    ) -> float:
        """유효한 좌우 값의 평균을 반환한다.

        Args:
            left_val: 왼쪽 측정값
            left_valid: 왼쪽 유효 여부
            right_val: 오른쪽 측정값
            right_valid: 오른쪽 유효 여부

        Returns:
            양쪽 유효 시 평균, 한쪽만 유효 시 해당 값, 모두 무효 시 0.0
        """
        if left_valid and right_valid:
            return (left_val + right_val) / 2.0
        if left_valid:
            return left_val
        if right_valid:
            return right_val
        return 0.0

    def _check_proportions(
        self,
        shoulder_cm: float,
        sleeve_cm: float,
        height_cm: float,
    ) -> None:
        """키 대비 치수 비율을 검증한다 (경고 로깅).

        범위 밖이면 경고를 로깅하지만 결과를 무효화하지는 않는다.

        Args:
            shoulder_cm: 어깨너비 (cm)
            sleeve_cm: 소매길이 (cm)
            height_cm: 키 (cm)
        """
        if shoulder_cm > 0 and height_cm > 0:
            ratio = shoulder_cm / height_cm
            if not (SHOULDER_HEIGHT_RATIO_MIN <= ratio <= SHOULDER_HEIGHT_RATIO_MAX):
                logger.warning(
                    "어깨/키 비율이 정상 범위 밖",
                    ratio=round(ratio, 3),
                    expected_min=SHOULDER_HEIGHT_RATIO_MIN,
                    expected_max=SHOULDER_HEIGHT_RATIO_MAX,
                )

        if sleeve_cm > 0 and height_cm > 0:
            ratio = sleeve_cm / height_cm
            if not (SLEEVE_HEIGHT_RATIO_MIN <= ratio <= SLEEVE_HEIGHT_RATIO_MAX):
                logger.warning(
                    "소매/키 비율이 정상 범위 밖",
                    ratio=round(ratio, 3),
                    expected_min=SLEEVE_HEIGHT_RATIO_MIN,
                    expected_max=SLEEVE_HEIGHT_RATIO_MAX,
                )

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def height_cm(self) -> float | None:
        """키 참조값을 반환한다 (cm)."""
        return self._height_cm

    def __repr__(self) -> str:
        return f"BodyMeasurementCalculator(height_cm={self._height_cm})"


# ---------------------------------------------------------------------------
# SMPL 둘레 치수 상수 (DATA-019-D)
# ---------------------------------------------------------------------------

# SMPL 메쉬 정점 수
SMPL_VERTEX_COUNT = 6890

# 둘레 슬라이싱 y 비율 (전체 높이 대비)
# SMPL 메쉬는 y축이 위 방향(머리 양수, 발 음수)이므로 비율도 이에 맞춤
CHEST_Y_RATIO = 0.68  # 가슴: 상체 중간
WAIST_Y_RATIO = 0.58  # 허리: 배꼽 높이
HIP_Y_RATIO = 0.50  # 엉덩이: 골반

# 슬라이스 두께 (정규화된 높이 대비)
DEFAULT_SLICE_THICKNESS = 0.02

# 둘레 치수 합리성 범위 (cm) — 일반 성인 기준
CHEST_CM_MIN = 80.0
CHEST_CM_MAX = 120.0
WAIST_CM_MIN = 60.0
WAIST_CM_MAX = 100.0
HIP_CM_MIN = 85.0
HIP_CM_MAX = 120.0

# 볼록 껍질 계산 최소 점 수
MIN_HULL_POINTS = 3


# ---------------------------------------------------------------------------
# CircumferenceMeasurements 데이터클래스
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CircumferenceMeasurements:
    """SMPL 기반 둘레 치수.

    SMPL 메쉬(6890 정점)의 수평 단면 볼록 껍질 둘레로 산출한 3종 둘레 치수.
    모든 값은 cm 단위이다.

    Attributes:
        chest_cm: 가슴둘레 (cm)
        waist_cm: 허리둘레 (cm)
        hip_cm: 엉덩이둘레 (cm)
        valid: 유효 여부 (3종 모두 양수이면 True)
    """

    chest_cm: float
    waist_cm: float
    hip_cm: float
    valid: bool


# ---------------------------------------------------------------------------
# SMPLMeasurer
# ---------------------------------------------------------------------------


class SMPLMeasurer:
    """SMPL 메쉬에서 둘레 치수를 추출한다.

    SMPL 6890개 정점의 3D 좌표에서 특정 y 높이의 수평 단면을 추출하고,
    x-z 평면에 투영한 2D 볼록 껍질 둘레로 가슴/허리/엉덩이 둘레를 계산한다.

    키 스케일 보정(height_scale)을 적용하여 실제 인물 크기에 맞춘다.
    볼록 껍질은 순수 numpy로 구현한다 (scipy 불필요).

    사용법:
        measurer = SMPLMeasurer()
        result = measurer.measure_circumferences(vertices, height_scale=1.2)

    Attributes:
        chest_y_ratio: 가슴 슬라이스 y 비율
        waist_y_ratio: 허리 슬라이스 y 비율
        hip_y_ratio: 엉덩이 슬라이스 y 비율
        thickness: 슬라이스 두께 (정규화된 높이 대비)
    """

    def __init__(
        self,
        chest_y_ratio: float = CHEST_Y_RATIO,
        waist_y_ratio: float = WAIST_Y_RATIO,
        hip_y_ratio: float = HIP_Y_RATIO,
        thickness: float = DEFAULT_SLICE_THICKNESS,
    ) -> None:
        """SMPLMeasurer를 초기화한다.

        Args:
            chest_y_ratio: 가슴 슬라이스 y 비율 (0.0~1.0, 발=0, 머리=1)
            waist_y_ratio: 허리 슬라이스 y 비율
            hip_y_ratio: 엉덩이 슬라이스 y 비율
            thickness: 슬라이스 두께 (정규화된 높이 대비)
        """
        self._chest_y_ratio = chest_y_ratio
        self._waist_y_ratio = waist_y_ratio
        self._hip_y_ratio = hip_y_ratio
        self._thickness = thickness

        logger.info(
            "SMPLMeasurer 초기화 완료",
            chest_y_ratio=chest_y_ratio,
            waist_y_ratio=waist_y_ratio,
            hip_y_ratio=hip_y_ratio,
            thickness=thickness,
        )

    def measure_circumferences(
        self,
        vertices: np.ndarray,
        height_scale: float = 1.0,
    ) -> CircumferenceMeasurements:
        """SMPL 메쉬에서 3종 둘레 치수를 추출한다.

        1. 메쉬의 y 범위에서 가슴/허리/엉덩이 높이 슬라이스 추출
        2. 각 슬라이스의 x, z 좌표로 2D 볼록 껍질 둘레 계산
        3. 미터 → cm 변환 후 height_scale 보정 적용

        Args:
            vertices: SMPL 메쉬 정점 (6890, 3) — 미터 단위
            height_scale: 키 스케일 보정 계수 (기본 1.0, 보정 없음)

        Returns:
            CircumferenceMeasurements: 3종 둘레 치수 + 유효 여부

        Raises:
            ValueError: 정점 형태가 (6890, 3)이 아닌 경우
        """
        self._validate_vertices(vertices)

        # 가슴 둘레
        chest_m = self._measure_at_ratio(vertices, self._chest_y_ratio)

        # 허리 둘레
        waist_m = self._measure_at_ratio(vertices, self._waist_y_ratio)

        # 엉덩이 둘레
        hip_m = self._measure_at_ratio(vertices, self._hip_y_ratio)

        # 미터 → cm 변환 + 키 스케일 보정
        scale_factor = np.sqrt(height_scale) * METER_TO_CM
        chest_cm = chest_m * scale_factor
        waist_cm = waist_m * scale_factor
        hip_cm = hip_m * scale_factor

        # 유효성 판정: 3종 모두 양수
        is_valid = chest_cm > 0.0 and waist_cm > 0.0 and hip_cm > 0.0

        result = CircumferenceMeasurements(
            chest_cm=chest_cm,
            waist_cm=waist_cm,
            hip_cm=hip_cm,
            valid=is_valid,
        )

        logger.debug(
            "SMPL 둘레 치수 산출 완료",
            chest_cm=round(chest_cm, 1),
            waist_cm=round(waist_cm, 1),
            hip_cm=round(hip_cm, 1),
            height_scale=height_scale,
            valid=is_valid,
        )

        return result

    def _extract_slice(
        self,
        vertices: np.ndarray,
        y_ratio: float,
        thickness: float | None = None,
    ) -> np.ndarray:
        """특정 y 높이 비율에서 수평 슬라이스 정점을 추출한다.

        메쉬의 y 최소/최대에서 전체 높이를 구하고,
        y_ratio 비율 높이 ± thickness/2 범위의 정점을 수집한다.

        Args:
            vertices: 메쉬 정점 (N, 3)
            y_ratio: y 높이 비율 (0.0=최하단, 1.0=최상단)
            thickness: 슬라이스 두께 (정규화 높이 대비). None이면 기본값 사용

        Returns:
            슬라이스 정점의 x, z 좌표 (M, 2). 해당 범위에 정점이 없으면 빈 배열
        """
        if thickness is None:
            thickness = self._thickness

        y_coords = vertices[:, 1]
        y_min = float(y_coords.min())
        y_max = float(y_coords.max())
        y_range = y_max - y_min

        if y_range <= 0.0:
            return np.empty((0, 2), dtype=np.float64)

        # 목표 y 높이 및 허용 범위
        target_y = y_min + y_ratio * y_range
        half_thickness = thickness * y_range / 2.0

        # 범위 내 정점 마스크
        mask = np.abs(y_coords - target_y) <= half_thickness
        slice_vertices = vertices[mask]

        if slice_vertices.shape[0] == 0:
            return np.empty((0, 2), dtype=np.float64)

        # x, z 좌표 추출 (2D 투영)
        return np.column_stack([slice_vertices[:, 0], slice_vertices[:, 2]])

    @staticmethod
    def _compute_circumference(points_2d: np.ndarray) -> float:
        """2D 점들의 볼록 껍질 둘레를 계산한다.

        Andrew's monotone chain 알고리즘으로 볼록 껍질을 구한 뒤,
        외곽 점들의 순서대로 연결한 총 거리를 반환한다.
        순수 numpy 구현 (scipy 불필요).

        Args:
            points_2d: 2D 점 배열 (N, 2)

        Returns:
            볼록 껍질 둘레 (동일 단위). 점이 3개 미만이면 0.0
        """
        if points_2d.shape[0] < MIN_HULL_POINTS:
            return 0.0

        # 중복 점 제거
        unique_pts = np.unique(points_2d, axis=0)
        if unique_pts.shape[0] < MIN_HULL_POINTS:
            return 0.0

        # Andrew's monotone chain 알고리즘
        hull = SMPLMeasurer._convex_hull_2d(unique_pts)

        if len(hull) < MIN_HULL_POINTS:
            return 0.0

        # 볼록 껍질 둘레 계산 (순환 경로)
        hull_arr = np.array(hull)
        diffs = np.diff(hull_arr, axis=0, append=hull_arr[:1])
        perimeter = float(np.sum(np.sqrt(np.sum(diffs**2, axis=1))))

        return perimeter

    @staticmethod
    def _convex_hull_2d(points: np.ndarray) -> list[np.ndarray]:
        """2D 볼록 껍질을 Andrew's monotone chain 알고리즘으로 계산한다.

        Args:
            points: 유니크한 2D 점 배열 (N, 2), N >= 3

        Returns:
            볼록 껍질 꼭짓점 리스트 (반시계 방향, 시작점 미중복)
        """
        # x 기준 정렬, 동일 x면 y 기준
        sorted_indices = np.lexsort((points[:, 1], points[:, 0]))
        pts = points[sorted_indices]

        # 외적 부호로 좌회전/우회전 판별
        def cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
            return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))

        # 하부 껍질 (왼쪽→오른쪽)
        lower: list[np.ndarray] = []
        for p in pts:
            while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
                lower.pop()
            lower.append(p)

        # 상부 껍질 (오른쪽→왼쪽)
        upper: list[np.ndarray] = []
        for p in reversed(pts):
            while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
                upper.pop()
            upper.append(p)

        # 합체 (양 끝점 중복 제거)
        hull = lower[:-1] + upper[:-1]

        return hull

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _measure_at_ratio(self, vertices: np.ndarray, y_ratio: float) -> float:
        """특정 y 비율 높이에서 둘레를 측정한다 (미터).

        슬라이스 추출 → 2D 투영 → 볼록 껍질 둘레.

        Args:
            vertices: SMPL 메쉬 정점 (N, 3)
            y_ratio: y 높이 비율

        Returns:
            둘레 (미터). 슬라이스가 비어 있으면 0.0
        """
        slice_2d = self._extract_slice(vertices, y_ratio)
        return self._compute_circumference(slice_2d)

    @staticmethod
    def _validate_vertices(vertices: np.ndarray) -> None:
        """SMPL 메쉬 정점의 형태를 검증한다.

        Args:
            vertices: 입력 정점 배열

        Raises:
            ValueError: 형태가 (6890, 3)이 아닌 경우
        """
        if vertices.ndim != 2:
            msg = f"정점 배열은 2차원이어야 합니다. 현재: {vertices.ndim}차원"
            raise ValueError(msg)

        if vertices.shape[0] != SMPL_VERTEX_COUNT:
            msg = (
                f"SMPL 정점 수가 {SMPL_VERTEX_COUNT}이어야 합니다. "
                f"현재: {vertices.shape[0]}"
            )
            raise ValueError(msg)

        if vertices.shape[1] != 3:
            msg = f"각 정점은 3개 좌표(X, Y, Z)이어야 합니다. 현재: {vertices.shape[1]}"
            raise ValueError(msg)

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def chest_y_ratio(self) -> float:
        """가슴 슬라이스 y 비율을 반환한다."""
        return self._chest_y_ratio

    @property
    def waist_y_ratio(self) -> float:
        """허리 슬라이스 y 비율을 반환한다."""
        return self._waist_y_ratio

    @property
    def hip_y_ratio(self) -> float:
        """엉덩이 슬라이스 y 비율을 반환한다."""
        return self._hip_y_ratio

    @property
    def thickness(self) -> float:
        """슬라이스 두께를 반환한다."""
        return self._thickness

    def __repr__(self) -> str:
        return (
            f"SMPLMeasurer("
            f"chest_y_ratio={self._chest_y_ratio}, "
            f"waist_y_ratio={self._waist_y_ratio}, "
            f"hip_y_ratio={self._hip_y_ratio}, "
            f"thickness={self._thickness})"
        )
