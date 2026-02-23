"""XPBD 솔버 재질 파라미터 매핑 단위 테스트.

BDD 시나리오(pipeline/tests/features/xpbd_material.feature)를 일반 pytest로 구현한다.
재질 프리셋 로드, 재질 → XPBD 제약 매핑, 서브스텝 분할,
재질별 시뮬레이션 차이, 기존 API 호환성을 검증한다.

Warp 미설치 환경에서도 CPU fallback으로 모든 테스트가 통과해야 한다.
"""

from __future__ import annotations

import numpy as np
import pytest

from core.material_presets import (
    BUILTIN_PRESETS,
    MaterialPreset,
)
from physics.warp_engine import (
    BENDING_COMPLIANCE,
    DEFAULT_SUBSTEPS,
    DISTANCE_COMPLIANCE,
    SHEAR_COMPLIANCE,
    WarpClothEngine,
)

# ---------------------------------------------------------------------------
# 테스트 메쉬 생성 헬퍼
# ---------------------------------------------------------------------------


def _create_grid_mesh(
    rows: int = 10,
    cols: int = 10,
    height: float = 3.0,
    spacing: float = 0.1,
) -> tuple[np.ndarray, np.ndarray]:
    """그리드 형태의 천 메쉬를 생성한다.

    Args:
        rows: 행 수
        cols: 열 수
        height: 초기 높이 (y좌표)
        spacing: 정점 간 간격 (미터)

    Returns:
        (vertices, triangles) 튜플
    """
    vertices = []
    for r in range(rows):
        for c in range(cols):
            vertices.append([c * spacing, height, r * spacing])

    triangles = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            i = r * cols + c
            triangles.append([i, i + 1, i + cols])
            triangles.append([i + 1, i + cols + 1, i + cols])

    return (
        np.array(vertices, dtype=np.float32),
        np.array(triangles, dtype=np.int32),
    )


# ---------------------------------------------------------------------------
# 픽스처
# ---------------------------------------------------------------------------


@pytest.fixture()
def grid_mesh() -> tuple[np.ndarray, np.ndarray]:
    """10x10 그리드 테스트 메쉬를 반환한다."""
    return _create_grid_mesh(rows=10, cols=10, height=3.0)


@pytest.fixture()
def engine() -> WarpClothEngine:
    """CPU fallback 엔진을 반환한다 (서브스텝 1)."""
    eng = WarpClothEngine(device="cpu")
    eng._use_warp = False
    return eng


@pytest.fixture()
def engine_substep4() -> WarpClothEngine:
    """서브스텝 4의 CPU fallback 엔진을 반환한다."""
    eng = WarpClothEngine(device="cpu", substeps=4)
    eng._use_warp = False
    return eng


@pytest.fixture()
def loaded_engine(
    engine: WarpClothEngine,
    grid_mesh: tuple[np.ndarray, np.ndarray],
) -> WarpClothEngine:
    """메쉬가 로드된 엔진을 반환한다."""
    vertices, triangles = grid_mesh
    engine.load_mesh(vertices, triangles)
    return engine


@pytest.fixture()
def cotton_preset() -> MaterialPreset:
    """면 직물 프리셋을 반환한다."""
    return BUILTIN_PRESETS["cotton_woven"]


@pytest.fixture()
def knit_preset() -> MaterialPreset:
    """니트 프리셋을 반환한다."""
    return BUILTIN_PRESETS["knit"]


@pytest.fixture()
def stretch_preset() -> MaterialPreset:
    """스트레치 혼방 프리셋을 반환한다."""
    return BUILTIN_PRESETS["stretch_blend"]


# ===========================================================================
# Scenario: 재질 프리셋 로드
# ===========================================================================


class TestMaterialPresetLoad:
    """재질 프리셋 로드 시나리오 테스트."""

    def test_cotton_woven_프리셋이_존재해야_한다(self) -> None:
        """Given "cotton_woven" 재질 프리셋이 정의되어 있다
        When 프리셋을 MaterialPreset으로 로드한다
        Then stretch, bending, shear, density 속성을 가져야 한다
        """
        preset = BUILTIN_PRESETS["cotton_woven"]

        assert preset.name == "cotton_woven"
        assert preset.stretch_warp > 0
        assert preset.stretch_weft > 0
        assert preset.bending_stiffness > 0
        assert preset.shear_coeff > 0
        assert preset.areal_density > 0

    def test_모든_내장_프리셋이_필수_속성을_가져야_한다(self) -> None:
        """모든 내장 프리셋이 필수 물리 파라미터를 포함해야 한다."""
        for name, preset in BUILTIN_PRESETS.items():
            assert preset.name == name, f"프리셋 이름 불일치: {preset.name} != {name}"
            assert preset.stretch_warp >= 0, f"{name}: stretch_warp 음수"
            assert preset.stretch_weft >= 0, f"{name}: stretch_weft 음수"
            assert preset.bending_stiffness >= 0, f"{name}: bending_stiffness 음수"
            assert preset.shear_coeff >= 0, f"{name}: shear_coeff 음수"
            assert preset.areal_density > 0, f"{name}: areal_density는 양수여야 함"

    def test_프리셋_수가_3개_이상이어야_한다(self) -> None:
        """내장 프리셋이 최소 3개 (knit, cotton_woven, stretch_blend) 있어야 한다."""
        assert len(BUILTIN_PRESETS) >= 3
        assert "knit" in BUILTIN_PRESETS
        assert "cotton_woven" in BUILTIN_PRESETS
        assert "stretch_blend" in BUILTIN_PRESETS

    def test_avg_stretch_계산이_올바르다(self, cotton_preset: MaterialPreset) -> None:
        """평균 신축률이 (warp + weft) / 2로 계산되어야 한다."""
        expected = (cotton_preset.stretch_warp + cotton_preset.stretch_weft) / 2.0
        assert cotton_preset.avg_stretch == pytest.approx(expected)

    def test_distance_compliance_계산이_올바르다(self, cotton_preset: MaterialPreset) -> None:
        """거리 제약 컴플라이언스가 avg_stretch에 비례해야 한다."""
        assert cotton_preset.distance_compliance >= 0
        # 면직물은 낮은 신축성 → 낮은 컴플라이언스
        stretch_blend = BUILTIN_PRESETS["stretch_blend"]
        assert cotton_preset.distance_compliance < stretch_blend.distance_compliance

    def test_bending_compliance_계산이_올바르다(self, cotton_preset: MaterialPreset) -> None:
        """굽힘 컴플라이언스가 bending_stiffness의 역수에 비례해야 한다."""
        assert cotton_preset.bending_compliance > 0
        # 면직물은 높은 굽힘 강성 → 낮은 컴플라이언스
        knit = BUILTIN_PRESETS["knit"]
        assert cotton_preset.bending_compliance < knit.bending_compliance

    def test_shear_compliance_계산이_올바르다(self, cotton_preset: MaterialPreset) -> None:
        """전단 컴플라이언스가 shear_coeff의 역수에 비례해야 한다."""
        assert cotton_preset.shear_compliance > 0
        # 면직물은 높은 전단 강성 → 낮은 컴플라이언스
        knit = BUILTIN_PRESETS["knit"]
        assert cotton_preset.shear_compliance < knit.shear_compliance

    def test_particle_mass_scale_계산이_올바르다(self, cotton_preset: MaterialPreset) -> None:
        """입자 질량 스케일이 면적 밀도에 비례해야 한다."""
        assert cotton_preset.particle_mass_scale > 0
        # 면직물(180)이 니트(150)보다 무거움
        knit = BUILTIN_PRESETS["knit"]
        assert cotton_preset.particle_mass_scale > knit.particle_mass_scale


# ===========================================================================
# Scenario: 재질 파라미터를 엔진에 적용
# ===========================================================================


class TestApplyMaterial:
    """재질 파라미터를 엔진에 적용하는 시나리오 테스트."""

    def test_재질_적용_후_컴플라이언스가_변경되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
        cotton_preset: MaterialPreset,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When "cotton_woven" 재질을 엔진에 적용한다
        Then 엔진의 거리 제약 강성이 재질의 stretch 값에 기반해야 한다
        """
        loaded_engine.apply_material(cotton_preset)

        assert loaded_engine.distance_compliance == pytest.approx(cotton_preset.distance_compliance)

    def test_굽힘_컴플라이언스가_적용되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
        cotton_preset: MaterialPreset,
    ) -> None:
        """재질 적용 후 굽힘 제약 컴플라이언스가 갱신되어야 한다."""
        loaded_engine.apply_material(cotton_preset)

        assert loaded_engine.bending_compliance == pytest.approx(cotton_preset.bending_compliance)

    def test_전단_컴플라이언스가_적용되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
        cotton_preset: MaterialPreset,
    ) -> None:
        """재질 적용 후 전단 제약 컴플라이언스가 갱신되어야 한다."""
        loaded_engine.apply_material(cotton_preset)

        assert loaded_engine.shear_compliance == pytest.approx(cotton_preset.shear_compliance)

    def test_입자_질량이_적용되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
        cotton_preset: MaterialPreset,
    ) -> None:
        """재질 적용 후 입자 질량이 density 기반으로 설정되어야 한다."""
        loaded_engine.apply_material(cotton_preset)

        assert loaded_engine.mass_scale == pytest.approx(cotton_preset.particle_mass_scale)
        # 입자 질량 배열도 갱신되어야 함
        assert loaded_engine._particle_masses is not None
        np.testing.assert_allclose(
            loaded_engine._particle_masses,
            cotton_preset.particle_mass_scale,
        )

    def test_재질_속성_접근자가_동작해야_한다(
        self,
        loaded_engine: WarpClothEngine,
        cotton_preset: MaterialPreset,
    ) -> None:
        """재질 적용 후 material 속성으로 적용된 프리셋을 확인할 수 있어야 한다."""
        loaded_engine.apply_material(cotton_preset)
        assert loaded_engine.material is cotton_preset

    def test_메쉬_로드_전_재질_적용이_가능해야_한다(
        self,
        cotton_preset: MaterialPreset,
        grid_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """메쉬 로드 전에 재질을 적용해도 로드 후 정상 동작해야 한다."""
        eng = WarpClothEngine(device="cpu")
        eng._use_warp = False

        # 메쉬 로드 전 재질 적용
        eng.apply_material(cotton_preset)
        assert eng.distance_compliance == pytest.approx(cotton_preset.distance_compliance)

        # 메쉬 로드
        vertices, triangles = grid_mesh
        eng.load_mesh(vertices, triangles)

        # 시뮬레이션 실행 가능
        result = eng.step(dt=1.0 / 60.0)
        assert result.shape == (eng.num_vertices, 3)


# ===========================================================================
# Scenario: 서브스텝 분할
# ===========================================================================


class TestSubsteps:
    """서브스텝 분할 시나리오 테스트."""

    def test_기본_서브스텝이_1이어야_한다(self) -> None:
        """기본 서브스텝 수가 1이어야 한다."""
        assert DEFAULT_SUBSTEPS == 1

    def test_서브스텝_4로_설정_가능해야_한다(
        self,
        engine_substep4: WarpClothEngine,
    ) -> None:
        """서브스텝 수를 4로 설정할 수 있어야 한다."""
        assert engine_substep4.substeps == 4

    def test_서브스텝_실행_횟수가_올바르다(
        self,
        engine_substep4: WarpClothEngine,
        grid_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        And 서브스텝 수가 4로 설정되어 있다
        When dt=1/60으로 물리 스텝을 실행한다
        Then 내부적으로 4번의 서브스텝이 실행되어야 한다
        """
        vertices, triangles = grid_mesh
        engine_substep4.load_mesh(vertices, triangles)
        engine_substep4.step(dt=1.0 / 60.0)

        assert engine_substep4._last_substep_count == 4

    def test_서브스텝_1과_결과가_달라야_한다(
        self,
        grid_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """서브스텝 4와 서브스텝 1의 결과가 달라야 한다 (안정성 차이)."""
        vertices, triangles = grid_mesh

        # 서브스텝 1
        eng1 = WarpClothEngine(device="cpu", substeps=1)
        eng1._use_warp = False
        eng1.load_mesh(vertices.copy(), triangles.copy())
        for _ in range(10):
            eng1.step(dt=1.0 / 60.0)
        result1 = eng1.vertices

        # 서브스텝 4
        eng4 = WarpClothEngine(device="cpu", substeps=4)
        eng4._use_warp = False
        eng4.load_mesh(vertices.copy(), triangles.copy())
        for _ in range(10):
            eng4.step(dt=1.0 / 60.0)
        result4 = eng4.vertices

        # 서브스텝 차이로 결과가 달라야 함
        assert not np.allclose(result1, result4, atol=1e-4), "서브스텝 1과 4의 결과가 달라야 합니다"

    def test_서브스텝_0_이하는_1로_클램핑(self) -> None:
        """서브스텝을 0 이하로 설정하면 1로 클램핑되어야 한다."""
        eng = WarpClothEngine(device="cpu", substeps=0)
        assert eng.substeps == 1

        eng2 = WarpClothEngine(device="cpu", substeps=-3)
        assert eng2.substeps == 1


# ===========================================================================
# Scenario: 높은 stretch 재질은 덜 늘어남
# ===========================================================================


class TestStretchDifference:
    """재질별 신축성 차이 시나리오 테스트."""

    @staticmethod
    def _simulate_with_material_pinned(
        vertices: np.ndarray,
        triangles: np.ndarray,
        preset: MaterialPreset,
        pin_row_indices: np.ndarray,
        num_steps: int = 30,
    ) -> tuple[np.ndarray, np.ndarray]:
        """상단 고정, 재질 적용 후 시뮬레이션하고 엣지 변화를 반환한다."""
        eng = WarpClothEngine(device="cpu", substeps=4)
        eng._use_warp = False
        eng.load_mesh(vertices.copy(), triangles.copy())
        eng.apply_material(preset)
        eng.pin_vertices(pin_row_indices)

        for _ in range(num_steps):
            eng.step(dt=1.0 / 60.0)

        rest_lengths = eng._rest_lengths
        assert rest_lengths is not None
        assert eng._edge_indices is not None

        current_verts = eng.vertices
        v0 = current_verts[eng._edge_indices[:, 0]]
        v1 = current_verts[eng._edge_indices[:, 1]]
        current_lengths = np.linalg.norm(v1 - v0, axis=1)
        return current_lengths, rest_lengths

    def test_낮은_신축성_재질이_덜_늘어나야_한다(
        self,
        cotton_preset: MaterialPreset,
        stretch_preset: MaterialPreset,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다 (상단 고정)
        When "cotton_woven"(낮은 신축성) 재질로 시뮬레이션한다
        And "stretch_blend"(높은 신축성) 재질로 시뮬레이션한다
        Then cotton_woven의 엣지 길이 변화가 stretch_blend보다 작아야 한다
        """
        # 5x5 수직 메쉬 (천 느낌으로 드레이프)
        vertices, triangles = _create_grid_mesh(rows=5, cols=5, height=3.0, spacing=0.2)
        # 상단 행 (첫 5개 정점) 고정
        pin_indices = np.arange(5)

        cotton_lengths, cotton_rest = self._simulate_with_material_pinned(
            vertices, triangles, cotton_preset, pin_indices
        )
        cotton_change = np.mean(np.abs(cotton_lengths - cotton_rest))

        stretch_lengths, stretch_rest = self._simulate_with_material_pinned(
            vertices, triangles, stretch_preset, pin_indices
        )
        stretch_change = np.mean(np.abs(stretch_lengths - stretch_rest))

        assert cotton_change < stretch_change, (
            f"면직물 엣지 변화({cotton_change:.6f})가 "
            f"스트레치 혼방({stretch_change:.6f})보다 작아야 합니다"
        )


# ===========================================================================
# Scenario: 높은 bending 재질은 굽힘에 저항
# ===========================================================================


class TestBendingDifference:
    """재질별 굽힘 저항 차이 시나리오 테스트.

    상단 고정 메쉬에서 중력에 의해 드레이프될 때,
    굽힘 강성이 높은 재질이 대향 정점 간 거리 변화가 적어야 한다.
    """

    @staticmethod
    def _simulate_and_measure_bending(
        vertices: np.ndarray,
        triangles: np.ndarray,
        preset: MaterialPreset,
        pin_indices: np.ndarray,
        num_steps: int = 30,
    ) -> float:
        """시뮬레이션 후 대향 정점 간 평균 거리 변화를 측정한다."""
        eng = WarpClothEngine(device="cpu", substeps=4)
        eng._use_warp = False
        eng.load_mesh(vertices.copy(), triangles.copy())
        eng.apply_material(preset)
        eng.pin_vertices(pin_indices)

        # 초기 대향 정점 간 거리
        if eng._bending_pairs is None or eng._initial_vertices is None:
            return 0.0

        initial_dists = []
        for pair in eng._bending_pairs:
            o0 = eng._initial_vertices[pair[2]]
            o1 = eng._initial_vertices[pair[3]]
            initial_dists.append(np.linalg.norm(o1 - o0))
        initial_dists_arr = np.array(initial_dists)

        for _ in range(num_steps):
            eng.step(dt=1.0 / 60.0)

        # 시뮬레이션 후 대향 정점 간 거리
        current_verts = eng.vertices
        current_dists = []
        for pair in eng._bending_pairs:
            o0 = current_verts[pair[2]]
            o1 = current_verts[pair[3]]
            current_dists.append(np.linalg.norm(o1 - o0))
        current_dists_arr = np.array(current_dists)

        return float(np.mean(np.abs(current_dists_arr - initial_dists_arr)))

    def test_높은_굽힘강성_재질이_덜_굽혀야_한다(
        self,
        cotton_preset: MaterialPreset,
        knit_preset: MaterialPreset,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다 (상단 고정)
        When "cotton_woven"(높은 굽힘 강성) 재질로 시뮬레이션한다
        And "knit"(낮은 굽힘 강성) 재질로 시뮬레이션한다
        Then cotton_woven의 대향 정점 거리 변화가 knit보다 작아야 한다
        """
        vertices, triangles = _create_grid_mesh(rows=5, cols=5, height=3.0, spacing=0.2)
        pin_indices = np.arange(5)  # 상단 행 고정

        cotton_change = self._simulate_and_measure_bending(
            vertices, triangles, cotton_preset, pin_indices
        )
        knit_change = self._simulate_and_measure_bending(
            vertices, triangles, knit_preset, pin_indices
        )

        assert cotton_change < knit_change, (
            f"면직물 굽힘 변화({cotton_change:.6f})가 니트({knit_change:.6f})보다 작아야 합니다"
        )


# ===========================================================================
# Scenario: density에 따른 낙하 속도 차이
# ===========================================================================


class TestDensityEffect:
    """면적 밀도에 따른 제약 보정 차이 시나리오 테스트.

    XPBD에서 질량이 크면 inverse mass가 작아져 제약 보정이 약해진다.
    상단 고정 메쉬에서 무거운 재질은 제약에 덜 저항하여
    자유 정점이 더 많이 처진다.
    """

    def test_높은_밀도_재질이_더_많이_처져야_한다(self) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다 (상단 고정)
        When 높은 density 재질로 시뮬레이션한다
        And 낮은 density 재질로 시뮬레이션한다
        Then 높은 density 재질의 자유 정점 낙하가 더 커야 한다
        """
        vertices, triangles = _create_grid_mesh(rows=5, cols=5, height=3.0, spacing=0.2)
        pin_indices = np.arange(5)  # 상단 행 고정
        free_indices = np.arange(5, 25)  # 나머지 자유 정점
        num_steps = 30

        initial_free_y = vertices[free_indices, 1].mean()

        # 높은 밀도 재질 (커스텀)
        heavy = MaterialPreset(
            name="heavy",
            description="테스트용 무거운 재질",
            stretch_warp=0.03,
            stretch_weft=0.04,
            bending_stiffness=0.020,
            shear_coeff=0.025,
            areal_density=800.0,  # 매우 무거움
        )

        # 낮은 밀도 재질 (커스텀)
        light = MaterialPreset(
            name="light",
            description="테스트용 가벼운 재질",
            stretch_warp=0.03,
            stretch_weft=0.04,
            bending_stiffness=0.020,
            shear_coeff=0.025,
            areal_density=20.0,  # 매우 가벼움
        )

        # 무거운 재질 시뮬레이션
        eng_heavy = WarpClothEngine(device="cpu", substeps=4)
        eng_heavy._use_warp = False
        eng_heavy.load_mesh(vertices.copy(), triangles.copy())
        eng_heavy.apply_material(heavy)
        eng_heavy.pin_vertices(pin_indices)
        for _ in range(num_steps):
            eng_heavy.step(dt=1.0 / 60.0)
        heavy_free_y = eng_heavy.vertices[free_indices, 1].mean()
        heavy_drop = initial_free_y - heavy_free_y

        # 가벼운 재질 시뮬레이션
        eng_light = WarpClothEngine(device="cpu", substeps=4)
        eng_light._use_warp = False
        eng_light.load_mesh(vertices.copy(), triangles.copy())
        eng_light.apply_material(light)
        eng_light.pin_vertices(pin_indices)
        for _ in range(num_steps):
            eng_light.step(dt=1.0 / 60.0)
        light_free_y = eng_light.vertices[free_indices, 1].mean()
        light_drop = initial_free_y - light_free_y

        # 무거운 재질의 자유 정점이 더 많이 처져야 함
        # (inverse mass가 작아 제약 보정이 약해져 중력에 더 많이 처짐)
        assert heavy_drop > light_drop, (
            f"무거운 재질 처짐({heavy_drop:.6f})이 가벼운 재질({light_drop:.6f})보다 커야 합니다"
        )


# ===========================================================================
# Scenario: 재질 미적용 시 기본값 동작
# ===========================================================================


class TestDefaultBehavior:
    """재질 미적용 시 기본값 동작 시나리오 테스트."""

    def test_재질_미적용_시_기본_컴플라이언스_사용(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        And 재질을 적용하지 않았다
        Then 기존 기본 파라미터로 동작해야 한다
        """
        assert loaded_engine.material is None
        assert loaded_engine.distance_compliance == pytest.approx(DISTANCE_COMPLIANCE)
        assert loaded_engine.bending_compliance == pytest.approx(BENDING_COMPLIANCE)
        assert loaded_engine.shear_compliance == pytest.approx(SHEAR_COMPLIANCE)
        assert loaded_engine.mass_scale == pytest.approx(1.0)

    def test_재질_미적용_시_시뮬레이션_정상_동작(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """재질 미적용 상태에서도 시뮬레이션이 정상 동작해야 한다."""
        result = loaded_engine.step(dt=1.0 / 60.0)
        assert result.shape == (loaded_engine.num_vertices, 3)
        assert not np.any(np.isnan(result))

    def test_기본_서브스텝이_1이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """재질 미적용, 기본 설정 시 서브스텝이 1이어야 한다."""
        assert loaded_engine.substeps == 1


# ===========================================================================
# Scenario: 안정성 검증
# ===========================================================================


class TestStability:
    """안정성 검증 시나리오 테스트."""

    def test_knit_재질_100스텝_안정성(
        self,
        grid_mesh: tuple[np.ndarray, np.ndarray],
        knit_preset: MaterialPreset,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        And "knit" 재질을 적용한다
        When 물리 스텝을 100회 실행한다
        Then 모든 정점에 NaN 또는 Inf가 없어야 한다
        And 모든 정점이 바닥 위에 있어야 한다
        """
        vertices, triangles = grid_mesh
        eng = WarpClothEngine(device="cpu", substeps=4)
        eng._use_warp = False
        eng.load_mesh(vertices, triangles)
        eng.apply_material(knit_preset)

        for _ in range(100):
            eng.step(dt=1.0 / 60.0)

        verts = eng.vertices
        assert not np.any(np.isnan(verts)), "NaN이 발생하면 안 됩니다"
        assert not np.any(np.isinf(verts)), "Inf가 발생하면 안 됩니다"
        assert np.all(verts[:, 1] >= eng.floor_y - 1e-6), (
            f"모든 정점이 바닥(y={eng.floor_y}) 위에 있어야 합니다"
        )

    def test_cotton_재질_100스텝_안정성(
        self,
        grid_mesh: tuple[np.ndarray, np.ndarray],
        cotton_preset: MaterialPreset,
    ) -> None:
        """면 직물 재질로 100 스텝 후에도 안정적이어야 한다."""
        vertices, triangles = grid_mesh
        eng = WarpClothEngine(device="cpu", substeps=4)
        eng._use_warp = False
        eng.load_mesh(vertices, triangles)
        eng.apply_material(cotton_preset)

        for _ in range(100):
            eng.step(dt=1.0 / 60.0)

        verts = eng.vertices
        assert not np.any(np.isnan(verts)), "NaN이 발생하면 안 됩니다"
        assert not np.any(np.isinf(verts)), "Inf가 발생하면 안 됩니다"

    def test_stretch_blend_재질_100스텝_안정성(
        self,
        grid_mesh: tuple[np.ndarray, np.ndarray],
        stretch_preset: MaterialPreset,
    ) -> None:
        """스트레치 혼방 재질로 100 스텝 후에도 안정적이어야 한다."""
        vertices, triangles = grid_mesh
        eng = WarpClothEngine(device="cpu", substeps=4)
        eng._use_warp = False
        eng.load_mesh(vertices, triangles)
        eng.apply_material(stretch_preset)

        for _ in range(100):
            eng.step(dt=1.0 / 60.0)

        verts = eng.vertices
        assert not np.any(np.isnan(verts)), "NaN이 발생하면 안 됩니다"
        assert not np.any(np.isinf(verts)), "Inf가 발생하면 안 됩니다"


# ===========================================================================
# 굽힘/전단 제약 구조 검증
# ===========================================================================


class TestConstraintStructure:
    """굽힘/전단 제약 데이터 구조 검증 테스트."""

    def test_굽힘_쌍이_추출되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """10x10 그리드 메쉬에서 굽힘 제약 쌍이 추출되어야 한다."""
        assert loaded_engine._bending_pairs is not None
        assert len(loaded_engine._bending_pairs) > 0
        # 각 쌍은 [공유엣지v0, 공유엣지v1, 대향v0, 대향v1] 형태
        assert loaded_engine._bending_pairs.shape[1] == 4

    def test_굽힘_rest_angle이_계산되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """굽힘 쌍의 초기 이면각이 계산되어야 한다."""
        assert loaded_engine._rest_bending_angles is not None
        assert len(loaded_engine._rest_bending_angles) == len(
            loaded_engine._bending_pairs  # type: ignore[arg-type]
        )

    def test_전단_엣지가_추출되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """전단 제약용 대각선 엣지가 추출되어야 한다."""
        # 그리드에서 전단 엣지(대향 정점 연결)가 존재할 수 있음
        # 존재한다면 구조가 올바른지 검증
        if loaded_engine._shear_indices is not None:
            assert loaded_engine._shear_indices.shape[1] == 2
            assert loaded_engine._rest_shear_lengths is not None
            assert len(loaded_engine._rest_shear_lengths) == len(loaded_engine._shear_indices)

    def test_평면_메쉬의_초기_이면각은_0에_가까워야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """수평 평면 메쉬의 초기 이면각은 0 (또는 파이)에 가까워야 한다."""
        if loaded_engine._rest_bending_angles is not None:
            # 수평 평면이므로 이면각이 0 또는 ±pi에 가까워야 함
            for angle in loaded_engine._rest_bending_angles:
                assert abs(angle) < 0.1 or abs(abs(angle) - np.pi) < 0.1, (
                    f"평면 메쉬의 이면각({angle:.4f})이 0 또는 pi에 가까워야 합니다"
                )
