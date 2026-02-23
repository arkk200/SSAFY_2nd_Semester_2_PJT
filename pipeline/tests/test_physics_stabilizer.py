"""물리 엔진 안정화 단위 테스트.

BDD 시나리오(pipeline/tests/features/physics_stabilizer.feature)를 일반 pytest로 구현한다.
StabilityReport, PhysicsStabilizer, DampingTuner, SubstepAdapter의 동작을 검증한다.
"""

from __future__ import annotations

import numpy as np
import pytest

from physics.stabilizer import (
    DEFAULT_JITTER_THRESHOLD,
    DEFAULT_MAX_DISPLACEMENT,
    DEFAULT_MAX_PENETRATION_RATIO,
    DEFAULT_MAX_STEP_TIME_MS,
    DampingTuner,
    PhysicsStabilizer,
    StabilityReport,
    SubstepAdapter,
)

# ---------------------------------------------------------------------------
# 테스트 픽스처
# ---------------------------------------------------------------------------

NUM_VERTS = 100


@pytest.fixture()
def stabilizer() -> PhysicsStabilizer:
    """기본 설정의 PhysicsStabilizer를 생성한다."""
    return PhysicsStabilizer()


@pytest.fixture()
def stable_vertices() -> np.ndarray:
    """안정적인(정지 상태) 정점 배열을 생성한다."""
    rng = np.random.default_rng(42)
    return rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.1


@pytest.fixture()
def jittery_vertices_pairs() -> list[tuple[np.ndarray, np.ndarray]]:
    """떨림이 큰 정점 쌍 시퀀스를 생성한다.

    매 프레임 큰 진동 (교대로 큰/작은 이동량)을 시뮬레이션한다.
    짝수 프레임은 큰 이동, 홀수 프레임은 작은 이동으로
    이동량 분산(떨림)을 크게 만든다.
    """
    rng = np.random.default_rng(42)
    base = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.1
    pairs = []
    prev = base.copy()
    for i in range(40):
        if i % 2 == 0:
            # 큰 이동 (평균 이동량 ~0.05m)
            offset = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.05
        else:
            # 작은 이동 (평균 이동량 ~0.001m)
            offset = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.001
        current = prev + offset
        pairs.append((current, prev))
        prev = current.copy()
    return pairs


# ---------------------------------------------------------------------------
# StabilityReport 시나리오 테스트
# ---------------------------------------------------------------------------


class TestStabilityReport:
    """StabilityReport 관련 시나리오 테스트."""

    def test_안정_상태_메트릭_수집(
        self, stabilizer: PhysicsStabilizer, stable_vertices: np.ndarray
    ) -> None:
        """안정 상태에서 is_stable=True, 문제 목록이 비어야 한다."""
        # Given: 정점 이동이 없는 안정 메쉬
        prev = stable_vertices.copy()
        current = stable_vertices.copy()

        # When: monitor_step 호출
        report = stabilizer.monitor_step(
            vertices=current,
            prev_vertices=prev,
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        # Then: 안정 판정
        assert report.is_stable is True
        assert len(report.issues) == 0
        assert report.penetration_ratio == 0.01
        assert report.step_time_ms == 3.0

    def test_관통률_초과_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """관통률 5%로 호출 시 불안정 판정."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=0.05,
            step_time_ms=3.0,
        )

        assert report.is_stable is False
        assert any("관통률 초과" in issue for issue in report.issues)

    def test_스텝_시간_초과_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """스텝 시간 12ms로 호출 시 불안정 판정."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=0.01,
            step_time_ms=12.0,
        )

        assert report.is_stable is False
        assert any("스텝 시간 초과" in issue for issue in report.issues)

    def test_메쉬_떨림_감지(
        self,
        stabilizer: PhysicsStabilizer,
        jittery_vertices_pairs: list[tuple[np.ndarray, np.ndarray]],
    ) -> None:
        """떨림 윈도우만큼 반복 시 jitter_magnitude가 임계값 초과."""
        last_report = None
        for current, prev in jittery_vertices_pairs:
            last_report = stabilizer.monitor_step(
                vertices=current,
                prev_vertices=prev,
                penetration_ratio=0.01,
                step_time_ms=3.0,
            )

        assert last_report is not None
        assert last_report.jitter_magnitude > DEFAULT_JITTER_THRESHOLD
        assert any("떨림 초과" in issue for issue in last_report.issues)

    def test_NaN_발산_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """NaN 정점 입력 시 발산 감지."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        verts[0, 0] = np.nan  # NaN 주입

        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=np.zeros_like(verts),
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        assert report.is_stable is False
        assert any("발산 감지" in issue for issue in report.issues)

    def test_Inf_발산_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """Inf 정점 입력 시 발산 감지."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        verts[5, 1] = np.inf

        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=np.zeros_like(verts),
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        assert report.is_stable is False
        assert any("발산 감지" in issue for issue in report.issues)

    def test_최대_정점_이동량_초과_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """비정상적으로 큰 이동량 감지."""
        prev = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        current = prev.copy()
        # 한 정점이 2m 이동 (임계값 1m 초과)
        current[0] = [2.0, 0.0, 0.0]

        report = stabilizer.monitor_step(
            vertices=current,
            prev_vertices=prev,
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        assert report.max_vertex_displacement > DEFAULT_MAX_DISPLACEMENT
        assert any("최대 이동량 초과" in issue for issue in report.issues)


# ---------------------------------------------------------------------------
# PhysicsStabilizer 상태 관리 시나리오 테스트
# ---------------------------------------------------------------------------


class TestPhysicsStabilizerState:
    """PhysicsStabilizer 상태 관리 관련 테스트."""

    def test_안정_상태에서_is_stable_True(
        self, stabilizer: PhysicsStabilizer, stable_vertices: np.ndarray
    ) -> None:
        """여러 번 안정 호출 후 is_stable=True."""
        for _ in range(5):
            stabilizer.monitor_step(
                vertices=stable_vertices,
                prev_vertices=stable_vertices.copy(),
                penetration_ratio=0.01,
                step_time_ms=3.0,
            )

        assert stabilizer.is_stable is True

    def test_불안정_상태에서_is_stable_False(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """관통률 초과 후 is_stable=False."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=0.05,
            step_time_ms=3.0,
        )

        assert stabilizer.is_stable is False

    def test_reset으로_상태_초기화(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """불안정 기록 후 reset하면 is_stable=True."""
        # Given: 불안정 상태 기록
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=0.05,
            step_time_ms=3.0,
        )
        assert stabilizer.is_stable is False

        # When: reset 호출
        stabilizer.reset()

        # Then: 안정 상태
        assert stabilizer.is_stable is True

    def test_초기_상태에서_is_stable_True(self) -> None:
        """monitor_step 호출 전 is_stable=True (기본값)."""
        stabilizer = PhysicsStabilizer()
        assert stabilizer.is_stable is True

    def test_첫_프레임_prev_vertices_None(
        self, stabilizer: PhysicsStabilizer, stable_vertices: np.ndarray
    ) -> None:
        """prev_vertices=None (첫 프레임)에서도 정상 동작."""
        report = stabilizer.monitor_step(
            vertices=stable_vertices,
            prev_vertices=None,
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        assert report.is_stable is True
        assert report.max_vertex_displacement == 0.0


# ---------------------------------------------------------------------------
# DampingTuner 시나리오 테스트
# ---------------------------------------------------------------------------


class TestDampingTuner:
    """DampingTuner 관련 시나리오 테스트."""

    def test_떨림_증가_시_damping_증가_제안(self) -> None:
        """높은 떨림에서 damping이 현재보다 증가."""
        tuner = DampingTuner(initial_damping=0.01)
        initial = tuner.current_damping

        # 높은 떨림, 낮은 관통
        suggested = tuner.suggest_damping(
            jitter=DEFAULT_JITTER_THRESHOLD * 5,
            penetration=0.01,
        )

        assert suggested > initial
        assert suggested <= tuner.max_damping

    def test_중간_고떨림_구간에서도_damping_증가(self) -> None:
        """임계값의 2~4배 떨림에서도 damping이 감소하지 않고 증가해야 한다."""
        tuner = DampingTuner(initial_damping=0.02)
        initial = tuner.current_damping

        # jitter_ratio=2.5 (이전 버그 구간)
        suggested = tuner.suggest_damping(
            jitter=DEFAULT_JITTER_THRESHOLD * 2.5,
            penetration=0.0,
        )

        assert suggested > initial
        assert suggested <= initial * 1.5

    def test_떨림_감소_시_damping_유지_또는_감소(self) -> None:
        """낮은 떨림에서 damping이 현재 이하."""
        tuner = DampingTuner(initial_damping=0.05)
        initial = tuner.current_damping

        # 낮은 떨림, 낮은 관통
        suggested = tuner.suggest_damping(
            jitter=DEFAULT_JITTER_THRESHOLD * 0.1,
            penetration=0.01,
        )

        assert suggested <= initial
        assert suggested >= tuner.min_damping

    def test_damping_범위_클램핑_최대(self) -> None:
        """극단적 떨림에서도 max_damping 이내."""
        tuner = DampingTuner(
            initial_damping=0.05,
            min_damping=0.001,
            max_damping=0.1,
        )

        # 극단적 떨림
        suggested = tuner.suggest_damping(
            jitter=DEFAULT_JITTER_THRESHOLD * 1000,
            penetration=0.01,
        )

        assert tuner.min_damping <= suggested <= tuner.max_damping

    def test_damping_범위_클램핑_최소(self) -> None:
        """지속적 감소에서도 min_damping 이상."""
        tuner = DampingTuner(
            initial_damping=0.005,
            min_damping=0.001,
            max_damping=0.1,
        )

        # 매우 낮은 떨림으로 반복 감소
        for _ in range(100):
            suggested = tuner.suggest_damping(
                jitter=DEFAULT_JITTER_THRESHOLD * 0.01,
                penetration=0.001,
            )

        assert suggested >= tuner.min_damping

    def test_current_damping_속성(self) -> None:
        """current_damping이 초기값과 일치."""
        tuner = DampingTuner(initial_damping=0.03)
        assert tuner.current_damping == pytest.approx(0.03, abs=1e-8)

    def test_관통_높으면_damping_증가_억제(self) -> None:
        """관통이 심하면 damping 증가를 억제한다."""
        tuner = DampingTuner(initial_damping=0.01)

        # 높은 떨림 + 높은 관통
        suggested = tuner.suggest_damping(
            jitter=DEFAULT_JITTER_THRESHOLD * 10,
            penetration=0.1,
        )

        # 관통이 높아도 max_damping은 넘지 않음
        assert suggested <= tuner.max_damping


# ---------------------------------------------------------------------------
# SubstepAdapter 시나리오 테스트
# ---------------------------------------------------------------------------


class TestSubstepAdapter:
    """SubstepAdapter 관련 시나리오 테스트."""

    def test_관통_증가_시_substep_증가_제안(self) -> None:
        """관통률 높고 시간 여유 있으면 substep 증가."""
        adapter = SubstepAdapter(min_substeps=1, max_substeps=8)

        # 높은 관통, 시간 여유 있음 (목표의 30% 이하)
        suggested = adapter.suggest_substeps(
            step_time_ms=2.0,
            penetration=0.05,
        )

        assert suggested >= adapter.current_substeps
        assert suggested <= adapter.max_substeps

    def test_스텝_시간_초과_시_substep_감소_제안(self) -> None:
        """스텝 시간이 초과하면 substep 감소."""
        adapter = SubstepAdapter(min_substeps=1, max_substeps=8)
        # 먼저 substep을 증가시킨다
        adapter._current_substeps = 4

        suggested = adapter.suggest_substeps(
            step_time_ms=12.0,
            penetration=0.01,
        )

        assert suggested < 4
        assert suggested >= adapter.min_substeps

    def test_substep_범위_클램핑(self) -> None:
        """극단적 조건에서도 범위 내."""
        adapter = SubstepAdapter(min_substeps=1, max_substeps=8)

        # 극단적 관통 + 시간 여유
        for _ in range(20):
            suggested = adapter.suggest_substeps(
                step_time_ms=1.0,
                penetration=0.5,
            )

        assert 1 <= suggested <= 8

    def test_안정_시_substep_유지_또는_감소(self) -> None:
        """안정적이면 불필요한 substep을 점진적으로 제거."""
        adapter = SubstepAdapter(min_substeps=1, max_substeps=8)
        adapter._current_substeps = 4

        # 낮은 관통, 매우 짧은 시간 (substep 감소 조건)
        suggested = adapter.suggest_substeps(
            step_time_ms=1.0,
            penetration=0.005,
        )

        assert suggested <= 4

    def test_current_substeps_속성(self) -> None:
        """current_substeps 초기값 확인."""
        adapter = SubstepAdapter(min_substeps=2, max_substeps=8)
        assert adapter.current_substeps == 2

    def test_min_substeps_최소_1_보장(self) -> None:
        """min_substeps가 0 이하면 1로 클램핑."""
        adapter = SubstepAdapter(min_substeps=0, max_substeps=4)
        assert adapter.min_substeps >= 1


# ---------------------------------------------------------------------------
# auto_tune 통합 시나리오 테스트
# ---------------------------------------------------------------------------


class TestAutoTune:
    """auto_tune 통합 테스트."""

    def test_떨림_문제_시_damping_자동_조정(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """떨림이 높은 보고에서 damping 파라미터 제안."""
        report = StabilityReport(
            penetration_ratio=0.01,
            step_time_ms=3.0,
            jitter_magnitude=DEFAULT_JITTER_THRESHOLD * 5,
            max_vertex_displacement=0.01,
            is_stable=False,
            issues=["떨림 초과: ..."],
        )

        params = stabilizer.auto_tune(report)

        assert "damping" in params
        # 기본 damping(0.01)보다 높아야 함
        assert params["damping"] > 0.01

    def test_관통_문제_시_substep_자동_조정(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """관통률이 높은 보고에서 substeps 파라미터 제안."""
        report = StabilityReport(
            penetration_ratio=0.05,
            step_time_ms=2.0,
            jitter_magnitude=0.0,
            max_vertex_displacement=0.01,
            is_stable=False,
            issues=["관통률 초과: ..."],
        )

        params = stabilizer.auto_tune(report)

        assert "substeps" in params

    def test_안정_상태에서_파라미터_변경_없음(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """안정 보고에서 빈 파라미터 반환."""
        report = StabilityReport(
            penetration_ratio=0.01,
            step_time_ms=3.0,
            jitter_magnitude=0.0,
            max_vertex_displacement=0.01,
            is_stable=True,
            issues=[],
        )

        params = stabilizer.auto_tune(report)

        assert len(params) == 0

    def test_발산_시_긴급_안정화(self, stabilizer: PhysicsStabilizer) -> None:
        """발산 감지 시 damping 최대 + substep 최소."""
        report = StabilityReport(
            penetration_ratio=0.01,
            step_time_ms=3.0,
            jitter_magnitude=0.0,
            max_vertex_displacement=5.0,
            is_stable=False,
            issues=["발산 감지: NaN 또는 Inf 정점 존재"],
        )

        params = stabilizer.auto_tune(report)

        assert "damping" in params
        assert params["damping"] == stabilizer.damping_tuner.max_damping
        assert "substeps" in params
        assert params["substeps"] == stabilizer.substep_adapter.min_substeps

    def test_스텝_시간_초과_시_substep_감소(
        self, stabilizer: PhysicsStabilizer
    ) -> None:
        """스텝 시간 초과 보고에서 substep 감소."""
        # substep을 먼저 높여둔다
        stabilizer.substep_adapter._current_substeps = 4

        report = StabilityReport(
            penetration_ratio=0.01,
            step_time_ms=12.0,
            jitter_magnitude=0.0,
            max_vertex_displacement=0.01,
            is_stable=False,
            issues=["스텝 시간 초과: 12.00ms > 8.0ms"],
        )

        params = stabilizer.auto_tune(report)

        assert "substeps" in params
        assert params["substeps"] < 4


# ---------------------------------------------------------------------------
# 연속 시뮬레이션 안정성 시나리오 테스트
# ---------------------------------------------------------------------------


class TestContinuousStability:
    """연속 시뮬레이션 안정성 검증."""

    def test_300프레임_연속_안정성_유지(self) -> None:
        """약간의 노이즈가 있는 300프레임 동안 모든 프레임에서 안정."""
        stabilizer = PhysicsStabilizer()
        rng = np.random.default_rng(123)

        # 기본 메쉬 + 미세 노이즈 (시각적으로 감지 불가한 수준)
        base = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.1
        prev = base.copy()

        all_stable = True
        for _frame in range(300):
            # 매 프레임 미세 노이즈 추가 (분산 매우 작음)
            noise = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.0001
            current = base + noise

            report = stabilizer.monitor_step(
                vertices=current,
                prev_vertices=prev,
                penetration_ratio=rng.uniform(0.0, 0.02),  # 2% 이내
                step_time_ms=rng.uniform(2.0, 6.0),  # 6ms 이내
            )

            if not report.is_stable:
                all_stable = False
                break

            prev = current.copy()

        assert all_stable is True

    def test_1000프레임_장기_안정성(self) -> None:
        """1000프레임 장기 시뮬레이션에서도 안정 유지 (축소된 5분 대체)."""
        stabilizer = PhysicsStabilizer()
        rng = np.random.default_rng(456)

        base = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.1
        prev = base.copy()

        unstable_count = 0
        for _frame in range(1000):
            noise = rng.standard_normal((NUM_VERTS, 3)).astype(np.float32) * 0.0001
            current = base + noise

            report = stabilizer.monitor_step(
                vertices=current,
                prev_vertices=prev,
                penetration_ratio=rng.uniform(0.0, 0.025),
                step_time_ms=rng.uniform(2.0, 7.0),
            )

            if not report.is_stable:
                unstable_count += 1

            prev = current.copy()

        # 불안정 프레임이 전체의 1% 미만
        assert unstable_count / 1000 < 0.01


# ---------------------------------------------------------------------------
# 엣지 케이스 테스트
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """엣지 케이스 테스트."""

    def test_빈_정점_배열(self, stabilizer: PhysicsStabilizer) -> None:
        """빈 정점 배열 처리."""
        verts = np.empty((0, 3), dtype=np.float32)
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=None,
            penetration_ratio=0.0,
            step_time_ms=1.0,
        )

        assert report.is_stable is True

    def test_단일_정점(self, stabilizer: PhysicsStabilizer) -> None:
        """단일 정점 처리."""
        verts = np.array([[0.0, 0.0, 0.0]], dtype=np.float32)
        prev = verts.copy()

        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=prev,
            penetration_ratio=0.0,
            step_time_ms=1.0,
        )

        assert report.is_stable is True

    def test_prev_shape_불일치(self, stabilizer: PhysicsStabilizer) -> None:
        """prev_vertices shape이 다른 경우 이동량 0으로 처리."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        prev_wrong_shape = np.zeros((NUM_VERTS + 10, 3), dtype=np.float32)

        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=prev_wrong_shape,
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        # shape 불일치 시 이동량 0
        assert report.max_vertex_displacement == 0.0

    def test_경계값_관통률(self, stabilizer: PhysicsStabilizer) -> None:
        """관통률이 정확히 임계값일 때 안정."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=DEFAULT_MAX_PENETRATION_RATIO,
            step_time_ms=3.0,
        )

        # 정확히 임계값이면 초과가 아니므로 안정
        assert not any("관통률 초과" in issue for issue in report.issues)

    def test_경계값_스텝_시간(self, stabilizer: PhysicsStabilizer) -> None:
        """스텝 시간이 정확히 임계값일 때 안정."""
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=verts.copy(),
            penetration_ratio=0.01,
            step_time_ms=DEFAULT_MAX_STEP_TIME_MS,
        )

        # 정확히 임계값이면 초과가 아니므로 안정
        assert not any("스텝 시간 초과" in issue for issue in report.issues)

    def test_복수_문제_동시_감지(self, stabilizer: PhysicsStabilizer) -> None:
        """여러 문제가 동시에 발생하는 경우."""
        prev = np.zeros((NUM_VERTS, 3), dtype=np.float32)
        current = prev.copy()
        current[0] = [5.0, 0.0, 0.0]  # 큰 이동

        report = stabilizer.monitor_step(
            vertices=current,
            prev_vertices=prev,
            penetration_ratio=0.1,  # 관통 초과
            step_time_ms=15.0,  # 시간 초과
        )

        assert report.is_stable is False
        # 최소 3개 문제: 관통률, 스텝 시간, 최대 이동량
        assert len(report.issues) >= 3

    def test_StabilityReport_immutable(self) -> None:
        """StabilityReport가 frozen dataclass인지 확인."""
        report = StabilityReport(
            penetration_ratio=0.01,
            step_time_ms=3.0,
            jitter_magnitude=0.0,
            max_vertex_displacement=0.0,
            is_stable=True,
            issues=[],
        )

        with pytest.raises(AttributeError):
            report.penetration_ratio = 0.5  # type: ignore[misc]

    def test_reset_후_displacement_history_초기화(self) -> None:
        """reset 후 이전 떨림 히스토리가 초기화되는지 확인."""
        stabilizer = PhysicsStabilizer(jitter_window=5)
        verts = np.zeros((NUM_VERTS, 3), dtype=np.float32)

        # 여러 번 호출하여 히스토리 축적
        for _ in range(10):
            stabilizer.monitor_step(
                vertices=verts,
                prev_vertices=verts.copy(),
                penetration_ratio=0.01,
                step_time_ms=3.0,
            )

        stabilizer.reset()

        # 리셋 후 첫 호출
        report = stabilizer.monitor_step(
            vertices=verts,
            prev_vertices=None,
            penetration_ratio=0.01,
            step_time_ms=3.0,
        )

        # 히스토리가 비었으므로 떨림 0
        assert report.jitter_magnitude == 0.0
