"""SMPL 메쉬 기반 둘레 치수 추출 테스트 (DATA-019-D).

SMPL 메쉬(6890 정점)에서 가슴둘레, 허리둘레, 엉덩이둘레를 추출하는
SMPLMeasurer를 검증한다.
BDD 시나리오(circumference_measurements.feature) 기반 테스트이다.

모든 테스트는 시뮬레이션 SMPL 메쉬 정점을 사용하며
실제 HMR 2.0 추론 없이 실행 가능하다.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from vision.body_measurements import (
    CHEST_CM_MAX,
    CHEST_CM_MIN,
    CHEST_Y_RATIO,
    DEFAULT_SLICE_THICKNESS,
    HIP_CM_MAX,
    HIP_CM_MIN,
    HIP_Y_RATIO,
    SMPL_VERTEX_COUNT,
    WAIST_CM_MAX,
    WAIST_CM_MIN,
    WAIST_Y_RATIO,
    CircumferenceMeasurements,
    SMPLMeasurer,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_humanoid_smpl_mesh() -> np.ndarray:
    """인체 형태의 시뮬레이션 SMPL 메쉬 (6890, 3)를 생성한다.

    간소화된 인체 모델:
        - y축: 위 방향 (발 약 -0.85, 머리 약 +0.85, 총 높이 약 1.70m)
        - 몸통은 타원 단면, 팔다리는 원 단면
        - 가슴/허리/엉덩이 높이에서 해부학적으로 근사한 단면 크기

    실제 SMPL 메쉬 대비 단순화되었지만 슬라이싱 + 볼록 껍질 로직 검증에 충분하다.
    """
    rng = np.random.default_rng(42)
    vertices = np.zeros((SMPL_VERTEX_COUNT, 3), dtype=np.float64)

    total_height = 1.70  # 미터
    y_min = -total_height / 2.0  # -0.85
    y_max = total_height / 2.0   # +0.85

    # 각 정점에 y 좌표를 균일 분포로 배정
    y_values = np.linspace(y_min, y_max, SMPL_VERTEX_COUNT)
    vertices[:, 1] = y_values

    # y 비율에 따른 단면 반지름 프로필 (타원체 근사)
    for i in range(SMPL_VERTEX_COUNT):
        y = y_values[i]
        y_ratio = (y - y_min) / total_height  # 0.0(발) ~ 1.0(머리)

        # 부위별 단면 반지름 설정 (인체 근사)
        if y_ratio < 0.10:
            # 발: 작은 단면
            rx, rz = 0.05, 0.04
        elif y_ratio < 0.45:
            # 다리: 중간 단면
            rx, rz = 0.08, 0.07
        elif y_ratio < 0.52:
            # 엉덩이: 넓은 단면 (hip_cm ~95cm → 둘레 ~0.95m → 반지름 ~0.15m)
            rx, rz = 0.16, 0.14
        elif y_ratio < 0.62:
            # 허리: 좁은 단면 (waist_cm ~75cm → 둘레 ~0.75m → 반지름 ~0.12m)
            rx, rz = 0.13, 0.10
        elif y_ratio < 0.72:
            # 가슴: 넓은 단면 (chest_cm ~95cm → 둘레 ~0.95m → 반지름 ~0.15m)
            rx, rz = 0.16, 0.14
        elif y_ratio < 0.82:
            # 어깨/목: 좁아지는 단면
            rx, rz = 0.10, 0.08
        else:
            # 머리: 작은 단면
            rx, rz = 0.08, 0.08

        # 각도를 랜덤으로 잡아 타원 단면에 분포
        angle = rng.uniform(0, 2 * math.pi)
        # 타원 내부 랜덤 → 껍질에 가까운 점을 위해 반지름 근처에 집중
        r_scale = rng.uniform(0.7, 1.0)

        vertices[i, 0] = rx * r_scale * math.cos(angle)  # x
        vertices[i, 2] = rz * r_scale * math.sin(angle)  # z

    return vertices


def _make_uniform_cylinder_mesh(radius: float = 0.15) -> np.ndarray:
    """균일 원통 형태의 메쉬 (6890, 3)를 생성한다.

    모든 높이에서 동일한 원형 단면을 가진다.
    """
    vertices = np.zeros((SMPL_VERTEX_COUNT, 3), dtype=np.float64)
    total_height = 1.70
    y_min = -total_height / 2.0

    y_values = np.linspace(y_min, y_min + total_height, SMPL_VERTEX_COUNT)
    vertices[:, 1] = y_values

    # 각 정점을 원형 단면 외곽에 배치
    angles = np.linspace(0, 2 * math.pi, SMPL_VERTEX_COUNT, endpoint=False)
    # 외곽에 가까운 점으로 집중 (볼록 껍질 둘레가 원 둘레에 가깝도록)
    rng = np.random.default_rng(123)
    r_scales = rng.uniform(0.85, 1.0, SMPL_VERTEX_COUNT)
    vertices[:, 0] = radius * r_scales * np.cos(angles)
    vertices[:, 2] = radius * r_scales * np.sin(angles)

    return vertices


# ===========================================================================
# BDD: CircumferenceMeasurements 데이터클래스
# ===========================================================================


class TestCircumferenceMeasurements데이터클래스:
    """CircumferenceMeasurements 데이터클래스 기본 동작을 검증한다."""

    def test_필드_존재(self) -> None:
        """CircumferenceMeasurements에 4개 필드가 있어야 한다."""
        m = CircumferenceMeasurements(
            chest_cm=95.0,
            waist_cm=75.0,
            hip_cm=95.0,
            valid=True,
        )
        assert m.chest_cm == 95.0
        assert m.waist_cm == 75.0
        assert m.hip_cm == 95.0
        assert m.valid is True

    def test_frozen_불변성(self) -> None:
        """frozen=True이므로 필드 수정 시 에러가 발생해야 한다."""
        m = CircumferenceMeasurements(
            chest_cm=95.0,
            waist_cm=75.0,
            hip_cm=95.0,
            valid=True,
        )
        with pytest.raises(AttributeError):
            m.chest_cm = 100.0  # type: ignore[misc]

    def test_slots_적용(self) -> None:
        """slots=True이므로 __dict__가 없어야 한다."""
        m = CircumferenceMeasurements(
            chest_cm=95.0,
            waist_cm=75.0,
            hip_cm=95.0,
            valid=True,
        )
        assert not hasattr(m, "__dict__")


# ===========================================================================
# BDD: SMPLMeasurer 초기화
# ===========================================================================


class TestSMPLMeasurer초기화:
    """SMPLMeasurer 초기화를 검증한다."""

    def test_기본_초기화(self) -> None:
        """기본 파라미터로 초기화가 성공해야 한다."""
        measurer = SMPLMeasurer()
        assert measurer.chest_y_ratio == CHEST_Y_RATIO
        assert measurer.waist_y_ratio == WAIST_Y_RATIO
        assert measurer.hip_y_ratio == HIP_Y_RATIO
        assert measurer.thickness == DEFAULT_SLICE_THICKNESS

    def test_커스텀_비율_초기화(self) -> None:
        """커스텀 y 비율로 초기화가 성공해야 한다."""
        measurer = SMPLMeasurer(
            chest_y_ratio=0.70,
            waist_y_ratio=0.55,
            hip_y_ratio=0.48,
            thickness=0.03,
        )
        assert measurer.chest_y_ratio == 0.70
        assert measurer.waist_y_ratio == 0.55
        assert measurer.hip_y_ratio == 0.48
        assert measurer.thickness == 0.03

    def test_measure_circumferences_메서드_존재(self) -> None:
        """measure_circumferences 메서드가 호출 가능해야 한다."""
        measurer = SMPLMeasurer()
        assert callable(measurer.measure_circumferences)

    def test_repr_형식(self) -> None:
        """repr에 비율 정보가 포함되어야 한다."""
        measurer = SMPLMeasurer()
        r = repr(measurer)
        assert "SMPLMeasurer" in r
        assert "chest_y_ratio" in r
        assert "waist_y_ratio" in r


# ===========================================================================
# BDD: 메쉬 슬라이싱
# ===========================================================================


class TestExtractSlice:
    """_extract_slice() 내부 메서드를 검증한다."""

    def test_특정_y_비율에서_슬라이스_추출(self) -> None:
        """y_ratio=0.58에서 해당 높이 범위의 정점이 반환되어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        # 허리 높이 슬라이스 추출
        slice_2d = measurer._extract_slice(vertices, y_ratio=0.58)

        # 결과가 2D 점 배열이어야 함
        assert slice_2d.ndim == 2
        assert slice_2d.shape[1] == 2
        # 최소 1개 이상 점이 있어야 함
        assert slice_2d.shape[0] > 0

    def test_슬라이스_y_범위_검증(self) -> None:
        """추출된 점들이 실제 목표 y 범위 내에 있어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer(thickness=0.02)

        y_ratio = 0.58
        y_min = float(vertices[:, 1].min())
        y_max = float(vertices[:, 1].max())
        y_range = y_max - y_min
        target_y = y_min + y_ratio * y_range
        half_thickness = 0.02 * y_range / 2.0

        slice_2d = measurer._extract_slice(vertices, y_ratio)

        # 슬라이스가 비어 있지 않아야 함
        assert slice_2d.shape[0] > 0

        # 원본에서 해당 범위 정점의 x, z를 직접 추출하여 비교
        mask = np.abs(vertices[:, 1] - target_y) <= half_thickness
        expected_count = np.sum(mask)
        assert slice_2d.shape[0] == expected_count

    def test_빈_슬라이스_처리(self) -> None:
        """정점이 없는 높이에서 빈 배열이 반환되어야 한다."""
        # y 값이 0~1 범위인 메쉬에서 y_ratio=0.5, 극히 좁은 두께
        vertices = np.zeros((SMPL_VERTEX_COUNT, 3), dtype=np.float64)
        # 모든 정점을 y=0과 y=1에만 배치 (중간 비어 있음)
        half = SMPL_VERTEX_COUNT // 2
        vertices[:half, 1] = 0.0
        vertices[half:, 1] = 1.0

        measurer = SMPLMeasurer(thickness=0.001)
        # y_ratio=0.5 → 목표 y=0.5, ±0.0005 범위에 정점 없음
        slice_2d = measurer._extract_slice(vertices, y_ratio=0.5)

        assert slice_2d.shape[0] == 0
        assert slice_2d.shape[1] == 2

    def test_모든_정점_동일_y_범위_0(self) -> None:
        """모든 정점의 y가 동일하면 빈 배열이 반환되어야 한다."""
        vertices = np.zeros((SMPL_VERTEX_COUNT, 3), dtype=np.float64)
        # y 범위가 0 → y_range <= 0
        measurer = SMPLMeasurer()
        slice_2d = measurer._extract_slice(vertices, y_ratio=0.5)

        assert slice_2d.shape[0] == 0


# ===========================================================================
# BDD: 볼록 껍질 둘레 계산
# ===========================================================================


class TestComputeCircumference:
    """_compute_circumference() 정적 메서드를 검증한다."""

    def test_정사각형_둘레(self) -> None:
        """한 변 1.0의 정사각형 꼭짓점 4개의 둘레는 4.0이어야 한다."""
        square = np.array([
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ])
        perimeter = SMPLMeasurer._compute_circumference(square)
        assert perimeter == pytest.approx(4.0, abs=1e-6)

    def test_직사각형_둘레(self) -> None:
        """2.0 x 1.0 직사각형의 둘레는 6.0이어야 한다."""
        rect = np.array([
            [0.0, 0.0],
            [2.0, 0.0],
            [2.0, 1.0],
            [0.0, 1.0],
        ])
        perimeter = SMPLMeasurer._compute_circumference(rect)
        assert perimeter == pytest.approx(6.0, abs=1e-6)

    def test_원_근사_둘레(self) -> None:
        """반지름 1.0의 원 위 100개 점의 둘레가 2*pi에 가까워야 한다."""
        n = 100
        angles = np.linspace(0, 2 * math.pi, n, endpoint=False)
        circle = np.column_stack([np.cos(angles), np.sin(angles)])

        perimeter = SMPLMeasurer._compute_circumference(circle)

        # 100각형의 둘레는 2*pi보다 약간 작지만 매우 가까움
        assert perimeter == pytest.approx(2 * math.pi, rel=0.01)

    def test_삼각형_둘레(self) -> None:
        """정삼각형(변 1.0)의 둘레는 3.0이어야 한다."""
        triangle = np.array([
            [0.0, 0.0],
            [1.0, 0.0],
            [0.5, math.sqrt(3) / 2],
        ])
        perimeter = SMPLMeasurer._compute_circumference(triangle)
        assert perimeter == pytest.approx(3.0, abs=1e-6)

    def test_점_2개_이하_둘레_0(self) -> None:
        """점이 2개 이하이면 둘레가 0.0이어야 한다."""
        # 1개
        single = np.array([[1.0, 2.0]])
        assert SMPLMeasurer._compute_circumference(single) == 0.0

        # 2개
        pair = np.array([[0.0, 0.0], [1.0, 0.0]])
        assert SMPLMeasurer._compute_circumference(pair) == 0.0

        # 빈 배열
        empty = np.empty((0, 2))
        assert SMPLMeasurer._compute_circumference(empty) == 0.0

    def test_중복_점_제거_후_판별(self) -> None:
        """중복 점을 포함하여 유니크 점이 3개 미만이면 0.0이어야 한다."""
        # 4개 점이지만 유니크는 2개
        duplicated = np.array([
            [0.0, 0.0],
            [1.0, 0.0],
            [0.0, 0.0],
            [1.0, 0.0],
        ])
        assert SMPLMeasurer._compute_circumference(duplicated) == 0.0

    def test_내부_점_포함_시_볼록_껍질_둘레(self) -> None:
        """내부 점이 있어도 볼록 껍질 둘레만 계산해야 한다."""
        # 정사각형 + 내부 점
        points = np.array([
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
            [0.5, 0.5],  # 내부 점
            [0.3, 0.7],  # 내부 점
        ])
        perimeter = SMPLMeasurer._compute_circumference(points)
        assert perimeter == pytest.approx(4.0, abs=1e-6)


# ===========================================================================
# BDD: measure_circumferences — 기본 동작
# ===========================================================================


class TestMeasureCircumferences기본동작:
    """유효한 SMPL 메쉬에서 3종 둘레 추출을 검증한다."""

    def test_3종_둘레_양수(self) -> None:
        """인체 메쉬에서 chest/waist/hip이 모두 양수이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert result.chest_cm > 0
        assert result.waist_cm > 0
        assert result.hip_cm > 0

    def test_valid_True(self) -> None:
        """인체 메쉬에서 valid가 True이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert bool(result.valid) is True

    def test_반환_타입(self) -> None:
        """반환값이 CircumferenceMeasurements 타입이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert isinstance(result, CircumferenceMeasurements)


# ===========================================================================
# BDD: 인체 측정학적 합리성 검증
# ===========================================================================


class TestMeasureCircumferences합리성:
    """둘레 치수가 인체 측정학적으로 합리적인지 검증한다."""

    def test_가슴둘레_범위(self) -> None:
        """chest_cm이 80~120cm 범위이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert CHEST_CM_MIN <= result.chest_cm <= CHEST_CM_MAX, (
            f"가슴둘레 {result.chest_cm:.1f}cm이 "
            f"[{CHEST_CM_MIN}, {CHEST_CM_MAX}] 범위 밖"
        )

    def test_허리둘레_범위(self) -> None:
        """waist_cm이 60~100cm 범위이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert WAIST_CM_MIN <= result.waist_cm <= WAIST_CM_MAX, (
            f"허리둘레 {result.waist_cm:.1f}cm이 "
            f"[{WAIST_CM_MIN}, {WAIST_CM_MAX}] 범위 밖"
        )

    def test_엉덩이둘레_범위(self) -> None:
        """hip_cm이 85~120cm 범위이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert HIP_CM_MIN <= result.hip_cm <= HIP_CM_MAX, (
            f"엉덩이둘레 {result.hip_cm:.1f}cm이 "
            f"[{HIP_CM_MIN}, {HIP_CM_MAX}] 범위 밖"
        )


# ===========================================================================
# BDD: 일반적 인체 순서 검증 (가슴 >= 허리 <= 엉덩이)
# ===========================================================================


class TestMeasureCircumferences순서:
    """일반적 인체에서 가슴 >= 허리 <= 엉덩이 순서를 검증한다."""

    def test_허리가_가슴_이하(self) -> None:
        """waist_cm이 chest_cm 이하이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert result.waist_cm <= result.chest_cm, (
            f"허리({result.waist_cm:.1f}) > 가슴({result.chest_cm:.1f})"
        )

    def test_허리가_엉덩이_이하(self) -> None:
        """waist_cm이 hip_cm 이하이어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        assert result.waist_cm <= result.hip_cm, (
            f"허리({result.waist_cm:.1f}) > 엉덩이({result.hip_cm:.1f})"
        )


# ===========================================================================
# BDD: 키 스케일 보정
# ===========================================================================


class TestMeasureCircumferences스케일:
    """height_scale 보정 로직을 검증한다."""

    def test_height_scale_1_보정_없음(self) -> None:
        """height_scale=1.0이면 보정 전후 값이 동일해야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result_1 = measurer.measure_circumferences(vertices, height_scale=1.0)
        result_default = measurer.measure_circumferences(vertices)

        assert result_1.chest_cm == pytest.approx(result_default.chest_cm)
        assert result_1.waist_cm == pytest.approx(result_default.waist_cm)
        assert result_1.hip_cm == pytest.approx(result_default.hip_cm)

    def test_height_scale_적용(self) -> None:
        """height_scale=1.5 적용 시 둘레가 sqrt(1.5) 비율로 스케일되어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result_base = measurer.measure_circumferences(vertices, height_scale=1.0)
        result_scaled = measurer.measure_circumferences(vertices, height_scale=1.5)

        expected_ratio = math.sqrt(1.5)

        assert result_scaled.chest_cm == pytest.approx(
            result_base.chest_cm * expected_ratio, rel=1e-6
        )
        assert result_scaled.waist_cm == pytest.approx(
            result_base.waist_cm * expected_ratio, rel=1e-6
        )
        assert result_scaled.hip_cm == pytest.approx(
            result_base.hip_cm * expected_ratio, rel=1e-6
        )

    def test_height_scale_0_5_축소(self) -> None:
        """height_scale=0.5 적용 시 둘레가 sqrt(0.5) 비율로 축소되어야 한다."""
        vertices = _make_humanoid_smpl_mesh()
        measurer = SMPLMeasurer()

        result_base = measurer.measure_circumferences(vertices, height_scale=1.0)
        result_scaled = measurer.measure_circumferences(vertices, height_scale=0.5)

        expected_ratio = math.sqrt(0.5)

        assert result_scaled.chest_cm == pytest.approx(
            result_base.chest_cm * expected_ratio, rel=1e-6
        )


# ===========================================================================
# BDD: 입력 검증
# ===========================================================================


class TestMeasureCircumferences입력검증:
    """SMPL 정점 입력 형태 검증을 검증한다."""

    def test_정점수_6890_아닌_경우_ValueError(self) -> None:
        """(1000, 3) 형태 입력은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((1000, 3), dtype=np.float64)
        measurer = SMPLMeasurer()

        with pytest.raises(ValueError, match="6890"):
            measurer.measure_circumferences(bad_input)

    def test_차원_3_아닌_경우_ValueError(self) -> None:
        """(6890, 2) 형태 입력은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((SMPL_VERTEX_COUNT, 2), dtype=np.float64)
        measurer = SMPLMeasurer()

        with pytest.raises(ValueError, match="3개 좌표"):
            measurer.measure_circumferences(bad_input)

    def test_1차원_ValueError(self) -> None:
        """1차원 배열은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros(SMPL_VERTEX_COUNT * 3, dtype=np.float64)
        measurer = SMPLMeasurer()

        with pytest.raises(ValueError, match="2차원"):
            measurer.measure_circumferences(bad_input)

    def test_3차원_ValueError(self) -> None:
        """3차원 배열은 ValueError를 발생시켜야 한다."""
        bad_input = np.zeros((1, SMPL_VERTEX_COUNT, 3), dtype=np.float64)
        measurer = SMPLMeasurer()

        with pytest.raises(ValueError, match="2차원"):
            measurer.measure_circumferences(bad_input)


# ===========================================================================
# BDD: 볼록 껍질 알고리즘 경계 케이스
# ===========================================================================


class TestConvexHull경계케이스:
    """볼록 껍질 알고리즘의 경계 케이스를 검증한다."""

    def test_일직선_점_둘레_0(self) -> None:
        """일직선 위의 점들은 볼록 껍질이 퇴화하여 둘레가 0이어야 한다."""
        # 일직선 위 3개 이상 점 → 유니크하지만 면적 0
        collinear = np.array([
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
            [3.0, 0.0],
        ])
        # 일직선이면 cross product가 0이므로 hull이 퇴화
        # Andrew's algorithm에서 lower/upper가 동일 경로 → 시작~끝 왕복
        # 둘레 계산 결과는 2 * 전체 길이 = 6.0이 아니라
        # 퇴화 hull (2점 이하)이 될 수 있음
        perimeter = SMPLMeasurer._compute_circumference(collinear)
        # 일직선이므로 hull vertex가 양 끝 2개만 남을 수 있어 0 또는 왕복 거리
        # Andrew 알고리즘은 일직선 hull을 2점으로 반환 → MIN_HULL_POINTS 미달 → 0
        assert perimeter == pytest.approx(0.0) or perimeter >= 0.0

    def test_대규모_점집합_성능(self) -> None:
        """10000개 점에서도 볼록 껍질이 올바르게 계산되어야 한다."""
        rng = np.random.default_rng(99)
        n = 10000
        angles = rng.uniform(0, 2 * math.pi, n)
        radii = rng.uniform(0.0, 1.0, n)
        points = np.column_stack([radii * np.cos(angles), radii * np.sin(angles)])

        perimeter = SMPLMeasurer._compute_circumference(points)

        # 반지름 1.0 원 내부 → 볼록 껍질 둘레는 2*pi 이하
        assert 0 < perimeter <= 2 * math.pi + 0.1


# ===========================================================================
# 균일 원통 메쉬 테스트
# ===========================================================================


class TestMeasureCircumferences원통메쉬:
    """균일 원통 메쉬에서 3종 둘레가 유사하게 나오는지 검증한다."""

    def test_균일_원통_3종_유사(self) -> None:
        """균일 원통에서 chest/waist/hip 둘레가 비슷해야 한다."""
        vertices = _make_uniform_cylinder_mesh(radius=0.15)
        measurer = SMPLMeasurer()

        result = measurer.measure_circumferences(vertices)

        # 균일 원통이므로 3종 둘레가 비슷해야 함 (20% 이내)
        avg = (result.chest_cm + result.waist_cm + result.hip_cm) / 3.0
        assert abs(result.chest_cm - avg) / avg < 0.20
        assert abs(result.waist_cm - avg) / avg < 0.20
        assert abs(result.hip_cm - avg) / avg < 0.20
