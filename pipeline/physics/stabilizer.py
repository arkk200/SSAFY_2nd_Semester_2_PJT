"""물리 엔진 안정화 모듈.

XPBD 물리 시뮬레이션의 안정성을 실시간으로 모니터링하고,
불안정 감지 시 compliance/damping/substep 파라미터를 자동 튜닝한다.

핵심 기능:
- 관통률 모니터링: 의류 정점 중 바디 내부 진입 비율 추적
- 메쉬 떨림 감지: 정점 이동량 분산 기반 시각적 떨림 측정
- 스텝 시간 모니터링: 물리 스텝 소요 시간 추적
- 발산 감지: NaN/Inf 검출, 최대 이동량 초과 검출
- 자동 튜닝: 불안정 시 damping/substep 파라미터 자동 조정

안정성 기준:
1. 관통률 3% 이내
2. 물리 스텝 시간 8ms 이내 (60fps 프레임 예산의 50%)
3. 메쉬 떨림: 정점 이동량 분산 < 임계값
4. 발산 감지: NaN/Inf 미검출, 최대 이동량 1.0m 이내

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
"""

from __future__ import annotations

import collections
from dataclasses import dataclass, field

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수 정의
# ---------------------------------------------------------------------------

# 기본 관통률 임계값 (3%)
DEFAULT_MAX_PENETRATION_RATIO: float = 0.03

# 기본 물리 스텝 시간 제한 (ms)
DEFAULT_MAX_STEP_TIME_MS: float = 8.0

# 기본 떨림 측정 윈도우 (프레임)
DEFAULT_JITTER_WINDOW: int = 30

# 떨림 크기 임계값 (정점 이동량 분산, 미터^2)
# 시각적으로 감지 가능한 떨림의 하한
DEFAULT_JITTER_THRESHOLD: float = 1e-4

# 최대 정점 이동량 임계값 (미터)
# 한 프레임에 1m 이상 이동하면 발산으로 판정
DEFAULT_MAX_DISPLACEMENT: float = 1.0


# ---------------------------------------------------------------------------
# StabilityReport 데이터 클래스
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class StabilityReport:
    """물리 안정성 보고.

    단일 프레임의 물리 시뮬레이션 안정성 메트릭을 포함한다.
    PhysicsStabilizer.monitor_step()의 반환값이다.

    Attributes:
        penetration_ratio: 관통률 (0~1, 바디 내부 진입 정점 비율)
        step_time_ms: 스텝 소요 시간 (ms)
        jitter_magnitude: 떨림 크기 (정점 이동량 분산, 미터^2)
        max_vertex_displacement: 최대 정점 이동량 (미터)
        is_stable: 안정 판정 (모든 기준 충족 여부)
        issues: 발견된 문제 목록 (빈 리스트 = 안정)
    """

    penetration_ratio: float
    step_time_ms: float
    jitter_magnitude: float
    max_vertex_displacement: float
    is_stable: bool
    issues: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# DampingTuner 클래스
# ---------------------------------------------------------------------------
class DampingTuner:
    """XPBD damping 자동 튜닝.

    떨림과 관통 메트릭에 기반하여 속도 감쇠 계수를 자동 조정한다.
    떨림이 크면 damping을 증가시키고, 안정적이면 점진적으로 감소시킨다.

    사용 예시::

        tuner = DampingTuner(initial_damping=0.01)
        new_damping = tuner.suggest_damping(jitter=0.001, penetration=0.01)

    Attributes:
        min_damping: 최소 damping 값
        max_damping: 최대 damping 값
    """

    def __init__(
        self,
        initial_damping: float = 0.01,
        min_damping: float = 0.001,
        max_damping: float = 0.1,
    ) -> None:
        """감쇠 범위를 설정한다.

        Args:
            initial_damping: 초기 damping 값
            min_damping: 최소 damping 값
            max_damping: 최대 damping 값
        """
        self.min_damping = min_damping
        self.max_damping = max_damping
        self._current_damping = float(np.clip(initial_damping, min_damping, max_damping))

        logger.debug(
            "DampingTuner 초기화 완료",
            initial=self._current_damping,
            min=min_damping,
            max=max_damping,
        )

    @property
    def current_damping(self) -> float:
        """현재 damping 값을 반환한다."""
        return self._current_damping

    def suggest_damping(self, jitter: float, penetration: float) -> float:
        """떨림/관통 기반 damping 제안.

        떨림이 크면 damping을 증가시켜 에너지 소산을 강화한다.
        안정적이면 damping을 점진적으로 감소시켜 반응성을 유지한다.
        관통이 심하면 damping 증가를 억제한다 (강성 문제이므로).

        Args:
            jitter: 떨림 크기 (정점 이동량 분산)
            penetration: 관통률 (0~1)

        Returns:
            제안된 damping 값 (min_damping ~ max_damping 범위)
        """
        # 떨림 기반 조정 비율
        # jitter가 임계값의 2배를 초과하면 damping을 최대 50%까지 선형 증가
        jitter_ratio = jitter / max(DEFAULT_JITTER_THRESHOLD, 1e-10)

        if jitter_ratio > 2.0:
            # 임계값(2배) 초과 구간에서만 damping을 선형 증가 (최대 50% 증가)
            increase_factor = min(1.0 + (jitter_ratio - 2.0) * 0.25, 1.5)
            suggested = self._current_damping * increase_factor
        elif jitter_ratio < 0.5:
            # 떨림이 작으면 damping 점진적 감소 (5% 감소)
            suggested = self._current_damping * 0.95
        else:
            # 적절한 범위이면 유지
            suggested = self._current_damping

        # 관통이 심하면 damping 증가를 억제 (관통 문제는 substep으로 해결)
        if penetration > DEFAULT_MAX_PENETRATION_RATIO:
            suggested = min(suggested, self._current_damping * 1.1)

        # 범위 클램핑
        suggested = float(np.clip(suggested, self.min_damping, self.max_damping))
        self._current_damping = suggested

        return suggested


# ---------------------------------------------------------------------------
# SubstepAdapter 클래스
# ---------------------------------------------------------------------------
class SubstepAdapter:
    """서브스텝 수 자동 조정.

    관통률과 스텝 시간에 기반하여 XPBD 서브스텝 수를 자동 조정한다.
    관통이 심하면 서브스텝을 증가시키고, 스텝 시간이 초과하면 감소시킨다.

    사용 예시::

        adapter = SubstepAdapter(min_substeps=1, max_substeps=8)
        new_substeps = adapter.suggest_substeps(step_time_ms=6.0, penetration=0.05)

    Attributes:
        min_substeps: 최소 서브스텝 수
        max_substeps: 최대 서브스텝 수
        target_step_ms: 목표 스텝 시간 (ms)
    """

    def __init__(
        self,
        min_substeps: int = 1,
        max_substeps: int = 8,
        target_step_ms: float = 8.0,
    ) -> None:
        """서브스텝 범위를 설정한다.

        Args:
            min_substeps: 최소 서브스텝 수
            max_substeps: 최대 서브스텝 수
            target_step_ms: 목표 스텝 시간 (ms)
        """
        self.min_substeps = max(1, min_substeps)
        self.max_substeps = max(self.min_substeps, max_substeps)
        self.target_step_ms = target_step_ms
        self._current_substeps = self.min_substeps

        logger.debug(
            "SubstepAdapter 초기화 완료",
            min=self.min_substeps,
            max=self.max_substeps,
            target_ms=target_step_ms,
        )

    @property
    def current_substeps(self) -> int:
        """현재 서브스텝 수를 반환한다."""
        return self._current_substeps

    def suggest_substeps(self, step_time_ms: float, penetration: float) -> int:
        """성능/정확도 트레이드오프 기반 서브스텝 제안.

        관통이 심하고 시간 여유가 있으면 서브스텝 증가 (정확도 우선).
        스텝 시간이 초과하면 서브스텝 감소 (성능 우선).

        Args:
            step_time_ms: 현재 스텝 소요 시간 (ms)
            penetration: 관통률 (0~1)

        Returns:
            제안된 서브스텝 수 (min_substeps ~ max_substeps 범위)
        """
        suggested = self._current_substeps

        # 스텝 시간 초과 시 서브스텝 감소 (성능 우선)
        if step_time_ms > self.target_step_ms:
            suggested = max(self._current_substeps - 1, self.min_substeps)
        # 관통 초과 & 시간 여유 있으면 서브스텝 증가 (정확도 우선)
        elif penetration > DEFAULT_MAX_PENETRATION_RATIO:
            # 시간 여유가 50% 이상일 때만 증가
            if step_time_ms < self.target_step_ms * 0.5:
                suggested = min(self._current_substeps + 1, self.max_substeps)
        # 안정적이고 시간 여유 있으면 점진적 감소 (불필요한 서브스텝 제거)
        elif (
            penetration < DEFAULT_MAX_PENETRATION_RATIO * 0.5
            and self._current_substeps > 1
            and step_time_ms < self.target_step_ms * 0.3
        ):
            suggested = max(self._current_substeps - 1, self.min_substeps)

        # 범위 클램핑
        suggested = int(np.clip(suggested, self.min_substeps, self.max_substeps))
        self._current_substeps = suggested

        return suggested


# ---------------------------------------------------------------------------
# PhysicsStabilizer 클래스
# ---------------------------------------------------------------------------
class PhysicsStabilizer:
    """물리 시뮬레이션 안정성 모니터링 및 자동 튜닝.

    매 프레임 물리 시뮬레이션 결과를 분석하여 안정성을 판정하고,
    불안정 감지 시 damping/substep 파라미터를 자동 조정한다.

    사용 예시::

        stabilizer = PhysicsStabilizer()
        report = stabilizer.monitor_step(
            vertices=updated_verts,
            prev_vertices=prev_verts,
            penetration_ratio=0.02,
            step_time_ms=5.0,
        )
        if not report.is_stable:
            params = stabilizer.auto_tune(report)
            engine.damping = params.get("damping", engine.damping)
            engine.substeps = params.get("substeps", engine.substeps)

    Attributes:
        max_penetration_ratio: 관통률 임계값 (기본 3%)
        max_step_time_ms: 스텝 시간 제한 (기본 8ms)
        jitter_window: 떨림 측정 윈도우 (기본 30프레임)
    """

    def __init__(
        self,
        max_penetration_ratio: float = DEFAULT_MAX_PENETRATION_RATIO,
        max_step_time_ms: float = DEFAULT_MAX_STEP_TIME_MS,
        jitter_window: int = DEFAULT_JITTER_WINDOW,
    ) -> None:
        """안정성 기준값을 설정한다.

        Args:
            max_penetration_ratio: 최대 허용 관통률 (기본 0.03 = 3%)
            max_step_time_ms: 최대 허용 스텝 시간 (ms, 기본 8.0)
            jitter_window: 떨림 측정 윈도우 크기 (프레임, 기본 30)
        """
        self.max_penetration_ratio = max_penetration_ratio
        self.max_step_time_ms = max_step_time_ms
        self.jitter_window = max(1, jitter_window)

        # 떨림 측정용 이동량 히스토리 (윈도우 크기만큼 유지)
        self._displacement_history: collections.deque[float] = collections.deque(
            maxlen=self.jitter_window,
        )

        # 마지막 안정성 보고
        self._last_report: StabilityReport | None = None

        # 자동 튜닝 모듈
        self._damping_tuner = DampingTuner()
        self._substep_adapter = SubstepAdapter()

        logger.info(
            "PhysicsStabilizer 초기화 완료",
            max_penetration=max_penetration_ratio,
            max_step_ms=max_step_time_ms,
            jitter_window=jitter_window,
        )

    def monitor_step(
        self,
        vertices: np.ndarray,
        prev_vertices: np.ndarray | None,
        penetration_ratio: float,
        step_time_ms: float,
    ) -> StabilityReport:
        """안정성 메트릭을 수집하고 보고한다.

        현재 프레임의 정점 위치, 이전 프레임 정점 위치, 관통률,
        스텝 시간을 분석하여 안정성 보고를 생성한다.

        Args:
            vertices: 현재 프레임 정점 좌표 [V, 3]
            prev_vertices: 이전 프레임 정점 좌표 [V, 3] 또는 None (첫 프레임)
            penetration_ratio: 관통률 (0~1)
            step_time_ms: 스텝 소요 시간 (ms)

        Returns:
            StabilityReport: 안정성 메트릭 및 판정 결과
        """
        verts = np.asarray(vertices, dtype=np.float32)
        issues: list[str] = []

        # -------------------------------------------------------------------
        # 1. 발산 감지 (NaN/Inf)
        # -------------------------------------------------------------------
        has_nan_inf = bool(np.any(~np.isfinite(verts)))
        if has_nan_inf:
            issues.append("발산 감지: NaN 또는 Inf 정점 존재")

        # -------------------------------------------------------------------
        # 2. 정점 이동량 계산
        # -------------------------------------------------------------------
        max_displacement = 0.0
        mean_displacement = 0.0

        if prev_vertices is not None and not has_nan_inf:
            prev = np.asarray(prev_vertices, dtype=np.float32)
            if prev.shape == verts.shape:
                displacements = np.linalg.norm(verts - prev, axis=1)
                max_displacement = float(np.max(displacements))
                mean_displacement = float(np.mean(displacements))

                # 이동량 히스토리에 추가 (떨림 계산용)
                self._displacement_history.append(mean_displacement)
        elif prev_vertices is None:
            # 첫 프레임: 이동량 0
            self._displacement_history.append(0.0)

        # -------------------------------------------------------------------
        # 3. 최대 이동량 초과 감지
        # -------------------------------------------------------------------
        if max_displacement > DEFAULT_MAX_DISPLACEMENT:
            issues.append(
                f"최대 이동량 초과: {max_displacement:.4f}m > {DEFAULT_MAX_DISPLACEMENT}m"
            )

        # -------------------------------------------------------------------
        # 4. 관통률 초과 감지
        # -------------------------------------------------------------------
        if penetration_ratio > self.max_penetration_ratio:
            issues.append(
                f"관통률 초과: {penetration_ratio:.4f} > {self.max_penetration_ratio}"
            )

        # -------------------------------------------------------------------
        # 5. 스텝 시간 초과 감지
        # -------------------------------------------------------------------
        if step_time_ms > self.max_step_time_ms:
            issues.append(
                f"스텝 시간 초과: {step_time_ms:.2f}ms > {self.max_step_time_ms}ms"
            )

        # -------------------------------------------------------------------
        # 6. 떨림 크기 계산 (윈도우 내 이동량 분산)
        # -------------------------------------------------------------------
        jitter_magnitude = 0.0
        if len(self._displacement_history) >= 2:
            history_arr = np.array(list(self._displacement_history))
            jitter_magnitude = float(np.var(history_arr))

        if jitter_magnitude > DEFAULT_JITTER_THRESHOLD:
            issues.append(
                f"떨림 초과: {jitter_magnitude:.6f} > {DEFAULT_JITTER_THRESHOLD}"
            )

        # -------------------------------------------------------------------
        # 7. 안정 판정
        # -------------------------------------------------------------------
        is_stable = len(issues) == 0

        report = StabilityReport(
            penetration_ratio=penetration_ratio,
            step_time_ms=step_time_ms,
            jitter_magnitude=jitter_magnitude,
            max_vertex_displacement=max_displacement,
            is_stable=is_stable,
            issues=list(issues),
        )

        self._last_report = report

        if not is_stable:
            logger.warning("물리 불안정 감지", issues=issues)

        return report

    def auto_tune(self, report: StabilityReport) -> dict[str, float | int]:
        """불안정 시 파라미터를 자동 조정한다.

        StabilityReport의 문제 목록을 분석하여 적절한 파라미터 조정을 제안한다:
        - 떨림 증가 → damping 증가 (에너지 소산 강화)
        - 관통 증가 → substep 증가 (해상도 향상)
        - 스텝 시간 초과 → substep 감소 (성능 우선)

        Args:
            report: 안정성 보고

        Returns:
            조정된 파라미터 딕셔너리 (비어 있으면 조정 불필요)
            예: {"damping": 0.02, "substeps": 4}
        """
        if report.is_stable:
            return {}

        params: dict[str, float | int] = {}

        # 떨림 문제 → damping 조정
        if report.jitter_magnitude > DEFAULT_JITTER_THRESHOLD:
            new_damping = self._damping_tuner.suggest_damping(
                jitter=report.jitter_magnitude,
                penetration=report.penetration_ratio,
            )
            params["damping"] = new_damping

        # 관통 문제 → substep 조정
        if report.penetration_ratio > self.max_penetration_ratio:
            new_substeps = self._substep_adapter.suggest_substeps(
                step_time_ms=report.step_time_ms,
                penetration=report.penetration_ratio,
            )
            params["substeps"] = new_substeps

        # 스텝 시간 초과 → substep 감소
        if report.step_time_ms > self.max_step_time_ms:
            new_substeps = self._substep_adapter.suggest_substeps(
                step_time_ms=report.step_time_ms,
                penetration=report.penetration_ratio,
            )
            params["substeps"] = new_substeps

        # 발산 감지 → damping 최대 + substep 최소 (긴급 안정화)
        if any("발산" in issue for issue in report.issues):
            params["damping"] = self._damping_tuner.max_damping
            params["substeps"] = self._substep_adapter.min_substeps

        if params:
            logger.info("자동 튜닝 적용", params=params)

        return params

    @property
    def is_stable(self) -> bool:
        """현재 안정 상태 여부를 반환한다.

        마지막 monitor_step 호출 결과를 기반으로 판정한다.
        monitor_step이 한 번도 호출되지 않았으면 안정으로 간주한다.

        Returns:
            안정 상태 여부 (True = 안정)
        """
        if self._last_report is None:
            return True
        return self._last_report.is_stable

    def reset(self) -> None:
        """모니터링 상태를 리셋한다.

        이동량 히스토리, 마지막 보고, 튜너 상태를 초기화한다.
        시뮬레이션 재시작 시 호출한다.
        """
        self._displacement_history.clear()
        self._last_report = None
        self._damping_tuner = DampingTuner()
        self._substep_adapter = SubstepAdapter()

        logger.info("PhysicsStabilizer 리셋 완료")

    @property
    def damping_tuner(self) -> DampingTuner:
        """내부 DampingTuner 인스턴스를 반환한다."""
        return self._damping_tuner

    @property
    def substep_adapter(self) -> SubstepAdapter:
        """내부 SubstepAdapter 인스턴스를 반환한다."""
        return self._substep_adapter
