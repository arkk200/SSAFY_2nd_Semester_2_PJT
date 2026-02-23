"""FPS 기반 5단계 QoS 품질 자동 조절 컨트롤러 (DATA-028).

파이프라인 FPS를 실시간 모니터링하여 품질 레벨을 자동으로 강등/승격한다.
히스테리시스를 적용하여 레벨 진동(chattering)을 방지한다.

QoS 5단계:
    L0 ULTRA:   FPS >= 28  →  비전: full, 물리: substep=4, 렌더: 4K
    L1 HIGH:    FPS >= 24  →  비전: full, 물리: substep=2, 렌더: 2K
    L2 MEDIUM:  FPS >= 18  →  비전: 1/2, 물리: substep=1, 렌더: 1080p
    L3 LOW:     FPS >= 12  →  비전: 1/3, 물리: skip, 렌더: 720p
    L4 MINIMAL: FPS <  12  →  비전: 1/4, 물리: skip, 렌더: 480p

강등/승격 로직:
    - 강등: FPS < 현재 레벨 최소 기준 → 1단계 아래로
    - 승격: FPS >= 한 단계 위 최소 기준 + 여유(2fps) → 1단계 위로
    - 히스테리시스: 마지막 레벨 변경 후 hysteresis_seconds 이내 재변경 금지
    - 점진적: 한 번에 1단계만 변경

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3 QoS 강등 정책
"""

from __future__ import annotations

from collections import deque
from typing import Any

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import QoSLevel
except ModuleNotFoundError:
    from pipeline.core.types import QoSLevel

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 레벨별 FPS 최소 기준 (이 값 미만이면 강등 대상)
# ---------------------------------------------------------------------------
_FPS_THRESHOLDS: dict[QoSLevel, float] = {
    QoSLevel.ULTRA: 28.0,
    QoSLevel.HIGH: 24.0,
    QoSLevel.MEDIUM: 18.0,
    QoSLevel.LOW: 12.0,
    QoSLevel.MINIMAL: 0.0,  # 최하위 레벨은 기준 없음
}

# 승격 시 상위 레벨 기준에 추가할 여유 FPS
_PROMOTE_MARGIN: float = 2.0

# ---------------------------------------------------------------------------
# QoS 레벨 → 파이프라인 파라미터 매핑
# ---------------------------------------------------------------------------
QOS_PARAMS: dict[QoSLevel, dict[str, Any]] = {
    QoSLevel.ULTRA: {"vision_skip": 1, "physics_substeps": 4, "render_scale": 1.0},
    QoSLevel.HIGH: {"vision_skip": 1, "physics_substeps": 2, "render_scale": 0.75},
    QoSLevel.MEDIUM: {"vision_skip": 2, "physics_substeps": 1, "render_scale": 0.5},
    QoSLevel.LOW: {"vision_skip": 3, "physics_substeps": 0, "render_scale": 0.35},
    QoSLevel.MINIMAL: {"vision_skip": 4, "physics_substeps": 0, "render_scale": 0.25},
}


class QoSController:
    """FPS 기반 5단계 품질 자동 조절 컨트롤러.

    슬라이딩 윈도우 방식으로 FPS를 계산하고, 목표 FPS 대비 현재 성능에 따라
    QoS 레벨을 자동으로 강등/승격한다. 히스테리시스를 적용하여
    빠른 레벨 진동을 방지한다.

    Attributes:
        target_fps: 목표 FPS (기본값: 30.0)
    """

    def __init__(
        self,
        target_fps: float = 30.0,
        window_seconds: float = 1.0,
        hysteresis_seconds: float = 3.0,
    ) -> None:
        """QoS 컨트롤러를 초기화한다.

        Args:
            target_fps: 목표 FPS (기본값: 30.0)
            window_seconds: FPS 측정 슬라이딩 윈도우 크기 (초)
            hysteresis_seconds: 레벨 변경 후 재변경 금지 시간 (초)
        """
        self._target_fps = target_fps
        self._window_seconds = window_seconds
        self._hysteresis_seconds = hysteresis_seconds

        # 현재 QoS 레벨 (초기: ULTRA)
        self._level = QoSLevel.ULTRA

        # 프레임 타임스탬프 슬라이딩 윈도우
        # maxlen은 넉넉하게 설정 (윈도우 시간 기반으로 오래된 항목 제거)
        self._frame_times: deque[float] = deque()

        # 마지막 레벨 변경 시각 (히스테리시스용)
        # None이면 아직 변경 없음 (최초 강등은 히스테리시스 미적용)
        self._last_change_time: float | None = None

        logger.info(
            "QoS 컨트롤러 초기화",
            target_fps=target_fps,
            window_seconds=window_seconds,
            hysteresis_seconds=hysteresis_seconds,
        )

    def record_frame(self, timestamp: float) -> None:
        """프레임 타임스탬프를 기록한다.

        슬라이딩 윈도우에 타임스탬프를 추가하고,
        윈도우 범위를 초과하는 오래된 항목을 제거한다.

        Args:
            timestamp: 프레임 시각 (초 단위, monotonic clock 권장)
        """
        self._frame_times.append(timestamp)
        self._prune_old_frames(timestamp)

    def adjust(self) -> QoSLevel:
        """현재 FPS를 기반으로 QoS 레벨을 조정한다.

        강등/승격 규칙:
            1. FPS < 현재 레벨 최소 기준 → 1단계 강등
            2. FPS >= 상위 레벨 최소 기준 + 여유(2fps) → 1단계 승격
            3. 히스테리시스 시간 내에는 재변경 금지 (진동 방지)
            4. 한 번에 1단계만 변경

        Returns:
            조정 후 현재 QoS 레벨
        """
        fps = self.current_fps

        # 현재 레벨의 최소 FPS 기준
        current_threshold = _FPS_THRESHOLDS[self._level]

        # --- 강등 판단 ---
        if fps < current_threshold and self._level != QoSLevel.MINIMAL:
            if self._can_change():
                new_level = QoSLevel(self._level.value + 1)
                self._apply_level_change(new_level, fps, "강등")
            return self._level

        # --- 승격 판단 ---
        if self._level != QoSLevel.ULTRA:
            upper_level = QoSLevel(self._level.value - 1)
            upper_threshold = _FPS_THRESHOLDS[upper_level]
            promote_threshold = upper_threshold + _PROMOTE_MARGIN

            if fps >= promote_threshold and self._can_change():
                self._apply_level_change(upper_level, fps, "승격")

        return self._level

    @property
    def current_level(self) -> QoSLevel:
        """현재 QoS 레벨을 반환한다."""
        return self._level

    @property
    def current_fps(self) -> float:
        """슬라이딩 윈도우 기반 현재 FPS를 반환한다.

        윈도우 내 프레임이 2개 미만이면 0.0을 반환한다.

        Returns:
            현재 FPS (초당 프레임 수)
        """
        if len(self._frame_times) < 2:
            return 0.0

        time_span = self._frame_times[-1] - self._frame_times[0]
        if time_span <= 0:
            return 0.0

        return (len(self._frame_times) - 1) / time_span

    def reset(self) -> None:
        """상태를 초기값으로 리셋한다.

        QoS 레벨을 ULTRA로 복귀시키고,
        프레임 타임스탬프와 히스테리시스 상태를 초기화한다.
        """
        self._level = QoSLevel.ULTRA
        self._frame_times.clear()
        self._last_change_time = None

        logger.info("QoS 컨트롤러 리셋 → ULTRA")

    @property
    def params(self) -> dict[str, Any]:
        """현재 레벨에 대응하는 파이프라인 파라미터를 반환한다.

        Returns:
            vision_skip, physics_substeps, render_scale을 포함하는 딕셔너리
        """
        return QOS_PARAMS[self._level]

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------

    def _prune_old_frames(self, current_time: float) -> None:
        """슬라이딩 윈도우 범위를 초과하는 오래된 프레임을 제거한다.

        Args:
            current_time: 현재 시각 (초)
        """
        cutoff = current_time - self._window_seconds
        while self._frame_times and self._frame_times[0] < cutoff:
            self._frame_times.popleft()

    def _can_change(self) -> bool:
        """히스테리시스 조건을 확인한다.

        마지막 레벨 변경 후 hysteresis_seconds가 경과했는지 확인한다.
        아직 레벨 변경이 없었으면 (최초 변경) True를 반환한다.

        Returns:
            레벨 변경 가능 여부
        """
        if self._last_change_time is None:
            return True

        if not self._frame_times:
            return True

        # 가장 최근 프레임 시각을 현재 시각으로 사용
        current_time = self._frame_times[-1]
        elapsed = current_time - self._last_change_time
        return elapsed >= self._hysteresis_seconds

    def _apply_level_change(
        self,
        new_level: QoSLevel,
        fps: float,
        direction: str,
    ) -> None:
        """레벨 변경을 적용하고 로그를 남긴다.

        Args:
            new_level: 새로운 QoS 레벨
            fps: 변경 시점의 FPS
            direction: 변경 방향 ("강등" 또는 "승격")
        """
        old_level = self._level
        self._level = new_level

        # 가장 최근 프레임 시각을 변경 시각으로 기록
        if self._frame_times:
            self._last_change_time = self._frame_times[-1]

        logger.info(
            f"QoS {direction}",
            old_level=old_level.name,
            new_level=new_level.name,
            fps=round(fps, 1),
        )
