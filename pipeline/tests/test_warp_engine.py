"""Warp XPBD 천 시뮬레이션 엔진 단위 테스트.

BDD 시나리오(pipeline/tests/features/warp_engine.feature)를 일반 pytest로 구현한다.
메쉬 로드, 중력 적용, 바닥 충돌, 거리 제약, 리셋, 감쇠, 성능 검증을 포함한다.

Warp 미설치 환경에서도 CPU fallback으로 모든 테스트가 통과해야 한다.
"""

from __future__ import annotations

import numpy as np
import pytest

from physics.warp_engine import (
    DAMPING,
    FLOOR_Y,
    GRAVITY,
    XPBD_ITERATIONS,
    WarpClothEngine,
)

# ---------------------------------------------------------------------------
# 테스트 픽스처: 간단한 사각형 메쉬 (4정점, 2삼각형)
# ---------------------------------------------------------------------------

# 사각형 천: 높이 2m에서 수평으로 배치
#
#  v0(0,2,0) --- v1(1,2,0)
#  |           / |
#  |         /   |
#  |       /     |
#  v2(0,2,1) --- v3(1,2,1)
#
QUAD_VERTICES = np.array(
    [
        [0.0, 2.0, 0.0],
        [1.0, 2.0, 0.0],
        [0.0, 2.0, 1.0],
        [1.0, 2.0, 1.0],
    ],
    dtype=np.float32,
)

QUAD_TRIANGLES = np.array(
    [
        [0, 1, 2],
        [1, 3, 2],
    ],
    dtype=np.int32,
)


@pytest.fixture()
def quad_mesh() -> tuple[np.ndarray, np.ndarray]:
    """사각형 테스트 메쉬를 반환한다."""
    return QUAD_VERTICES.copy(), QUAD_TRIANGLES.copy()


@pytest.fixture()
def engine() -> WarpClothEngine:
    """CPU fallback 엔진을 반환한다."""
    # 테스트에서는 항상 CPU 모드로 동작
    eng = WarpClothEngine(device="cpu")
    eng._use_warp = False
    return eng


@pytest.fixture()
def loaded_engine(
    engine: WarpClothEngine,
    quad_mesh: tuple[np.ndarray, np.ndarray],
) -> WarpClothEngine:
    """메쉬가 로드된 엔진을 반환한다."""
    vertices, triangles = quad_mesh
    engine.load_mesh(vertices, triangles)
    return engine


# ---------------------------------------------------------------------------
# 더 큰 테스트 메쉬 (그리드)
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


@pytest.fixture()
def grid_mesh() -> tuple[np.ndarray, np.ndarray]:
    """10x10 그리드 테스트 메쉬를 반환한다."""
    return _create_grid_mesh(rows=10, cols=10, height=3.0)


# ===========================================================================
# Scenario: 메쉬 로드
# ===========================================================================


class TestMeshLoad:
    """메쉬 로드 시나리오 테스트."""

    def test_정점수와_삼각형수가_원본과_일치해야_한다(
        self,
        engine: WarpClothEngine,
        quad_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """Given 간소화된 의류 메쉬가 준비되어 있다
        When WarpClothEngine에 메쉬를 로드한다
        Then 정점 수와 삼각형 수가 원본과 일치해야 한다
        """
        vertices, triangles = quad_mesh
        engine.load_mesh(vertices, triangles)

        assert engine.num_vertices == vertices.shape[0]
        assert engine.num_triangles == triangles.shape[0]

    def test_내부_버퍼가_할당되어야_한다(
        self,
        engine: WarpClothEngine,
        quad_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """Given 간소화된 의류 메쉬가 준비되어 있다
        When WarpClothEngine에 메쉬를 로드한다
        Then 내부 GPU 버퍼가 할당되어야 한다 (CPU fallback에서는 CPU 배열)
        """
        vertices, triangles = quad_mesh
        engine.load_mesh(vertices, triangles)

        assert engine._positions is not None
        assert engine._velocities is not None
        assert engine._edge_indices is not None
        assert engine._rest_lengths is not None
        assert engine.is_loaded is True

    def test_잘못된_정점_shape_시_ValueError(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """정점 배열의 shape이 올바르지 않으면 ValueError가 발생해야 한다."""
        bad_vertices = np.zeros((4, 2), dtype=np.float32)
        triangles = QUAD_TRIANGLES.copy()

        with pytest.raises(ValueError, match="정점 배열"):
            engine.load_mesh(bad_vertices, triangles)

    def test_잘못된_삼각형_shape_시_ValueError(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """삼각형 배열의 shape이 올바르지 않으면 ValueError가 발생해야 한다."""
        vertices = QUAD_VERTICES.copy()
        bad_triangles = np.zeros((2, 4), dtype=np.int32)

        with pytest.raises(ValueError, match="삼각형 배열"):
            engine.load_mesh(vertices, bad_triangles)


# ===========================================================================
# Scenario: 중력 적용
# ===========================================================================


class TestGravity:
    """중력 적용 시나리오 테스트."""

    def test_물리_스텝_후_y좌표가_감소해야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 1회 실행한다
        Then 모든 정점의 y좌표가 초기 위치보다 감소해야 한다
        """
        initial_y = loaded_engine.vertices[:, 1].copy()
        loaded_engine.step(dt=1.0 / 60.0)
        updated_y = loaded_engine.vertices[:, 1]

        assert np.all(updated_y < initial_y), (
            f"모든 정점의 y좌표가 감소해야 합니다. "
            f"초기: {initial_y}, 업데이트: {updated_y}"
        )

    def test_중력_방향이_올바르다(self) -> None:
        """중력 벡터가 (0, -9.81, 0) m/s^2인지 확인한다."""
        np.testing.assert_allclose(GRAVITY, [0.0, -9.81, 0.0])


# ===========================================================================
# Scenario: 바닥 충돌 평면
# ===========================================================================


class TestFloorCollision:
    """바닥 충돌 평면 시나리오 테스트."""

    def test_충분한_낙하_후_바닥_위에_있어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        And 바닥 평면이 y=0에 설정되어 있다
        When 물리 스텝을 충분히 실행하여 메쉬가 낙하한다
        Then 모든 정점의 y좌표가 0 이상이어야 한다
        """
        # 200 스텝 실행 (약 3.3초, 자유낙하로 충분히 바닥에 도달)
        for _ in range(200):
            loaded_engine.step(dt=1.0 / 60.0)

        verts = loaded_engine.vertices
        assert np.all(verts[:, 1] >= FLOOR_Y - 1e-6), (
            f"모든 정점이 바닥(y={FLOOR_Y}) 위에 있어야 합니다. "
            f"최소 y: {verts[:, 1].min()}"
        )

    def test_바닥_충돌_시_y속도가_0이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """바닥에 닿은 정점의 y방향 속도가 0이어야 한다."""
        for _ in range(200):
            loaded_engine.step(dt=1.0 / 60.0)

        # 바닥에 닿은 정점들의 y속도가 0에 가까워야 한다
        floor_mask = loaded_engine._positions[:, 1] <= FLOOR_Y + 1e-4
        if np.any(floor_mask) and loaded_engine._velocities is not None:
            floor_vy = loaded_engine._velocities[floor_mask, 1]
            np.testing.assert_allclose(
                floor_vy, 0.0, atol=0.5,
                err_msg="바닥에 닿은 정점의 y속도가 0에 가까워야 합니다",
            )


# ===========================================================================
# Scenario: 거리 제약 유지
# ===========================================================================


class TestDistanceConstraint:
    """거리 제약 유지 시나리오 테스트."""

    def test_엣지_길이_변화율이_20퍼센트_이내여야_한다(
        self,
        engine: WarpClothEngine,
        grid_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 10회 실행한다
        Then 엣지 길이의 변화율이 원본 대비 20% 이내여야 한다
        """
        vertices, triangles = grid_mesh
        engine.load_mesh(vertices, triangles)

        rest_lengths = engine._rest_lengths
        assert rest_lengths is not None

        # 10 스텝 실행
        for _ in range(10):
            engine.step(dt=1.0 / 60.0)

        # 현재 엣지 길이 계산
        current_verts = engine.vertices
        assert engine._edge_indices is not None
        v0 = current_verts[engine._edge_indices[:, 0]]
        v1 = current_verts[engine._edge_indices[:, 1]]
        current_lengths = np.linalg.norm(v1 - v0, axis=1)

        # 변화율 계산
        change_ratio = np.abs(current_lengths - rest_lengths) / (rest_lengths + 1e-8)
        max_change = np.max(change_ratio)

        assert max_change < 0.20, (
            f"엣지 길이 최대 변화율({max_change:.2%})이 20%를 초과합니다"
        )

    def test_엣지_추출이_올바르다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """사각형 메쉬에서 5개의 고유 엣지가 추출되어야 한다."""
        # 사각형 (2삼각형): 엣지 = (0,1), (0,2), (1,2), (1,3), (2,3)
        assert loaded_engine._edge_indices is not None
        assert len(loaded_engine._edge_indices) == 5


# ===========================================================================
# Scenario: 시간 스텝 성능
# ===========================================================================


class TestPerformance:
    """시간 스텝 성능 시나리오 테스트."""

    def test_소요_시간이_기록되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 1회 실행한다
        Then 소요 시간이 기록되어야 한다
        """
        loaded_engine.step(dt=1.0 / 60.0)
        assert loaded_engine.last_step_time_ms > 0.0

    def test_작은_메쉬_스텝_시간이_합리적이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """작은 메쉬(4정점)의 CPU fallback 스텝이 100ms 미만이어야 한다."""
        loaded_engine.step(dt=1.0 / 60.0)
        # CPU fallback이므로 여유있게 100ms로 설정
        assert loaded_engine.last_step_time_ms < 100.0

    def test_그리드_메쉬_CPU_성능(
        self,
        engine: WarpClothEngine,
        grid_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """10x10 그리드 메쉬(100정점)의 CPU 스텝이 합리적 시간 내에 완료되어야 한다."""
        vertices, triangles = grid_mesh
        engine.load_mesh(vertices, triangles)

        # 워밍업
        engine.step(dt=1.0 / 60.0)

        # 측정
        engine.step(dt=1.0 / 60.0)
        # CPU fallback은 GPU보다 느리므로 500ms로 여유 설정
        assert engine.last_step_time_ms < 500.0


# ===========================================================================
# Scenario: 리셋 기능
# ===========================================================================


class TestReset:
    """리셋 기능 시나리오 테스트."""

    def test_리셋_후_초기_상태로_복원되어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        And 물리 스텝을 여러 회 실행하여 정점이 이동한 상태이다
        When 엔진을 리셋한다
        Then 정점 좌표가 초기 상태로 복원되어야 한다
        """
        initial_verts = loaded_engine.vertices.copy()

        # 여러 스텝 실행하여 정점 이동
        for _ in range(10):
            loaded_engine.step(dt=1.0 / 60.0)

        # 이동 확인
        moved_verts = loaded_engine.vertices
        assert not np.allclose(moved_verts, initial_verts), (
            "스텝 후 정점이 이동해야 합니다"
        )

        # 리셋
        loaded_engine.reset()

        # 초기 상태로 복원 확인
        reset_verts = loaded_engine.vertices
        np.testing.assert_allclose(
            reset_verts,
            initial_verts,
            err_msg="리셋 후 정점이 초기 상태와 일치해야 합니다",
        )

    def test_리셋_후_속도가_0이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """리셋 후 모든 정점의 속도가 0이어야 한다."""
        for _ in range(10):
            loaded_engine.step(dt=1.0 / 60.0)

        loaded_engine.reset()

        assert loaded_engine._velocities is not None
        np.testing.assert_allclose(
            loaded_engine._velocities,
            0.0,
            err_msg="리셋 후 속도가 0이어야 합니다",
        )

    def test_메쉬_미로드_시_리셋_RuntimeError(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """메쉬가 로드되지 않은 상태에서 리셋하면 RuntimeError가 발생해야 한다."""
        with pytest.raises(RuntimeError, match="메쉬가 로드되지 않았습니다"):
            engine.reset()


# ===========================================================================
# Scenario: 감쇠 효과
# ===========================================================================


class TestDamping:
    """감쇠 효과 시나리오 테스트."""

    def test_감쇠_적용_시_속도가_점차_감소해야_한다(
        self,
        quad_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 연속 실행한다
        Then 정점의 속도가 시간이 지남에 따라 감소해야 한다

        높은 감쇠를 적용하여 바닥 도달 전에 감쇠 효과를 확인한다.
        """
        # 높은 감쇠를 적용한 엔진
        engine = WarpClothEngine(device="cpu", damping=0.1)
        engine._use_warp = False

        vertices, triangles = quad_mesh
        # 높은 위치에서 시작 (바닥 충돌 없이 감쇠 효과만 확인)
        high_vertices = vertices.copy()
        high_vertices[:, 1] = 100.0
        engine.load_mesh(high_vertices, triangles)

        # 10 스텝 실행 후 속도 기록
        for _ in range(10):
            engine.step(dt=1.0 / 60.0)
        speed_early = np.mean(np.linalg.norm(engine._velocities, axis=1))

        # 감쇠 없는 엔진과 비교
        engine_no_damp = WarpClothEngine(device="cpu", damping=0.0)
        engine_no_damp._use_warp = False
        engine_no_damp.load_mesh(high_vertices.copy(), triangles.copy())

        for _ in range(10):
            engine_no_damp.step(dt=1.0 / 60.0)
        speed_no_damp = np.mean(np.linalg.norm(engine_no_damp._velocities, axis=1))

        # 감쇠 적용 시 속도가 더 낮아야 한다
        assert speed_early < speed_no_damp, (
            f"감쇠 적용 속도({speed_early:.4f})가 "
            f"감쇠 미적용 속도({speed_no_damp:.4f})보다 낮아야 합니다"
        )

    def test_기본_감쇠_계수가_올바르다(self) -> None:
        """기본 감쇠 계수가 0.01인지 확인한다."""
        assert pytest.approx(0.01) == DAMPING


# ===========================================================================
# Scenario: PhysicsOutput 타입 반환
# ===========================================================================


class TestOutputType:
    """PhysicsOutput 타입 반환 시나리오 테스트."""

    def test_vertices_속성은_numpy_배열이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 실행하고 결과를 조회한다
        Then vertices 속성은 numpy 배열이어야 한다
        """
        loaded_engine.step(dt=1.0 / 60.0)
        verts = loaded_engine.vertices

        assert isinstance(verts, np.ndarray)

    def test_배열의_shape는_정점수_3이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """Given WarpClothEngine에 메쉬가 로드되어 있다
        When 물리 스텝을 실행하고 결과를 조회한다
        Then 배열의 shape는 (정점수, 3)이어야 한다
        """
        loaded_engine.step(dt=1.0 / 60.0)
        verts = loaded_engine.vertices

        assert verts.shape == (loaded_engine.num_vertices, 3)

    def test_step_반환값도_numpy_배열이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """step() 메서드의 반환값도 numpy 배열이어야 한다."""
        result = loaded_engine.step(dt=1.0 / 60.0)

        assert isinstance(result, np.ndarray)
        assert result.shape == (loaded_engine.num_vertices, 3)

    def test_vertices는_복사본이어야_한다(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """vertices 속성은 내부 상태의 복사본이어야 한다 (외부 수정 방지)."""
        loaded_engine.step(dt=1.0 / 60.0)

        v1 = loaded_engine.vertices
        v2 = loaded_engine.vertices

        # 같은 값이지만 다른 객체여야 한다
        np.testing.assert_array_equal(v1, v2)
        assert v1 is not v2


# ===========================================================================
# 엣지 케이스
# ===========================================================================


class TestEdgeCases:
    """엣지 케이스 테스트."""

    def test_메쉬_미로드_시_step_RuntimeError(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """메쉬가 로드되지 않은 상태에서 step()을 호출하면 RuntimeError가 발생해야 한다."""
        with pytest.raises(RuntimeError, match="메쉬가 로드되지 않았습니다"):
            engine.step()

    def test_메쉬_미로드_시_vertices_RuntimeError(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """메쉬가 로드되지 않은 상태에서 vertices를 조회하면 RuntimeError가 발생해야 한다."""
        with pytest.raises(RuntimeError, match="메쉬가 로드되지 않았습니다"):
            _ = engine.vertices

    def test_XPBD_반복_횟수_기본값(self) -> None:
        """XPBD 반복 횟수 기본값이 10인지 확인한다."""
        assert XPBD_ITERATIONS == 10

    def test_커스텀_파라미터_초기화(self) -> None:
        """커스텀 파라미터로 엔진을 초기화할 수 있어야 한다."""
        engine = WarpClothEngine(
            device="cpu",
            xpbd_iterations=20,
            damping=0.05,
            floor_y=-1.0,
        )
        engine._use_warp = False

        assert engine.xpbd_iterations == 20
        assert engine.damping == pytest.approx(0.05)
        assert engine.floor_y == pytest.approx(-1.0)

    def test_다중_메쉬_로드_시_상태_갱신(
        self,
        engine: WarpClothEngine,
        quad_mesh: tuple[np.ndarray, np.ndarray],
    ) -> None:
        """새로운 메쉬를 로드하면 이전 상태가 완전히 대체되어야 한다."""
        vertices, triangles = quad_mesh
        engine.load_mesh(vertices, triangles)

        # 다른 메쉬 로드
        new_vertices = np.array(
            [[0.0, 5.0, 0.0], [1.0, 5.0, 0.0], [0.5, 5.0, 1.0]],
            dtype=np.float32,
        )
        new_triangles = np.array([[0, 1, 2]], dtype=np.int32)
        engine.load_mesh(new_vertices, new_triangles)

        assert engine.num_vertices == 3
        assert engine.num_triangles == 1

    def test_단일_삼각형_메쉬(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """단일 삼각형 메쉬도 정상 동작해야 한다."""
        vertices = np.array(
            [[0.0, 3.0, 0.0], [1.0, 3.0, 0.0], [0.5, 3.0, 1.0]],
            dtype=np.float32,
        )
        triangles = np.array([[0, 1, 2]], dtype=np.int32)

        engine.load_mesh(vertices, triangles)
        result = engine.step(dt=1.0 / 60.0)

        assert result.shape == (3, 3)
        # 중력으로 y좌표가 감소해야 한다
        assert np.all(result[:, 1] < 3.0)

    def test_float64_입력도_float32로_변환(
        self,
        engine: WarpClothEngine,
    ) -> None:
        """float64 정점 입력이 내부적으로 float32로 변환되어야 한다."""
        vertices = QUAD_VERTICES.astype(np.float64)
        triangles = QUAD_TRIANGLES.astype(np.int64)

        engine.load_mesh(vertices, triangles)
        assert engine._positions is not None
        assert engine._positions.dtype == np.float32

    def test_연속_step_안정성(
        self,
        loaded_engine: WarpClothEngine,
    ) -> None:
        """100회 연속 스텝 후에도 NaN/Inf 없이 안정적이어야 한다."""
        for _ in range(100):
            loaded_engine.step(dt=1.0 / 60.0)

        verts = loaded_engine.vertices
        assert not np.any(np.isnan(verts)), "NaN이 발생하면 안 됩니다"
        assert not np.any(np.isinf(verts)), "Inf가 발생하면 안 됩니다"
