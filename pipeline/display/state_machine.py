"""미러 UI 상태 전환 관리.

미러 디스플레이의 상태(IDLE, CALIBRATING, FITTING, SIZE_CHANGING, GARMENT_CHANGING)를
이벤트 기반으로 전환하고, 전환 시 등록된 콜백을 호출한다.

상태 전환 다이어그램:
    IDLE -> (사람 감지) -> CALIBRATING
    CALIBRATING -> (완료) -> FITTING
    FITTING -> (사이즈 변경) -> SIZE_CHANGING -> (완료) -> FITTING
    FITTING -> (의류 변경) -> GARMENT_CHANGING -> (완료) -> FITTING
    FITTING -> (재캘리브레이션) -> CALIBRATING
    ANY -> (사람 이탈) -> IDLE

사용법:
    sm = MirrorStateMachine()
    sm.add_listener(lambda old, new: print(f"{old} -> {new}"))
    sm.on_person_detected()   # IDLE -> CALIBRATING
    sm.on_calibration_complete()  # CALIBRATING -> FITTING
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from enum import Enum, auto

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 미러 상태 열거형
# ---------------------------------------------------------------------------


class MirrorState(Enum):
    """미러 UI 상태."""

    IDLE = auto()  # 대기 (사람 없음)
    CALIBRATING = auto()  # T-pose 캘리브레이션 중
    FITTING = auto()  # 피팅 진행 중
    SIZE_CHANGING = auto()  # 사이즈 전환 중 (fade 애니메이션)
    GARMENT_CHANGING = auto()  # 의류 변경 중


# 유효한 상태 전환 맵: (현재 상태) -> {가능한 다음 상태들}
_VALID_TRANSITIONS: dict[MirrorState, set[MirrorState]] = {
    MirrorState.IDLE: {MirrorState.CALIBRATING},
    MirrorState.CALIBRATING: {MirrorState.FITTING, MirrorState.IDLE},
    MirrorState.FITTING: {
        MirrorState.SIZE_CHANGING,
        MirrorState.GARMENT_CHANGING,
        MirrorState.CALIBRATING,
        MirrorState.IDLE,
    },
    MirrorState.SIZE_CHANGING: {MirrorState.FITTING, MirrorState.IDLE},
    MirrorState.GARMENT_CHANGING: {MirrorState.FITTING, MirrorState.IDLE},
}

# 상태 한국어 라벨 (로깅용)
_STATE_LABELS: dict[MirrorState, str] = {
    MirrorState.IDLE: "대기",
    MirrorState.CALIBRATING: "캘리브레이션",
    MirrorState.FITTING: "피팅",
    MirrorState.SIZE_CHANGING: "사이즈 전환",
    MirrorState.GARMENT_CHANGING: "의류 변경",
}

# 콜백 타입 별칭
StateChangeCallback = Callable[[MirrorState, MirrorState], None]


# ---------------------------------------------------------------------------
# MirrorStateMachine
# ---------------------------------------------------------------------------


class MirrorStateMachine:
    """미러 UI 상태 전환 관리.

    이벤트 메서드 호출 시 유효한 전환이면 상태를 변경하고
    등록된 리스너에 (이전 상태, 새 상태)를 알린다.
    유효하지 않은 전환은 무시하고 경고 로그만 남긴다.
    """

    def __init__(self) -> None:
        """초기 상태 IDLE로 상태 머신을 생성한다."""
        self._state: MirrorState = MirrorState.IDLE
        self._listeners: list[StateChangeCallback] = []
        self._current_size: str = ""
        self._current_garment_id: str = ""
        logger.info("상태 머신 생성 — 초기 상태: %s", _STATE_LABELS[self._state])

    # -----------------------------------------------------------------------
    # 리스너 관리
    # -----------------------------------------------------------------------

    def add_listener(self, callback: StateChangeCallback) -> None:
        """상태 변경 콜백을 등록한다.

        Args:
            callback: (이전 상태, 새 상태)를 인자로 받는 콜백 함수
        """
        self._listeners.append(callback)

    def remove_listener(self, callback: StateChangeCallback) -> None:
        """상태 변경 콜백을 제거한다.

        Args:
            callback: 제거할 콜백 함수
        """
        try:
            self._listeners.remove(callback)
        except ValueError:
            logger.warning("제거하려는 콜백이 등록되어 있지 않음")

    # -----------------------------------------------------------------------
    # 내부: 상태 전환
    # -----------------------------------------------------------------------

    def _transition(self, target: MirrorState) -> MirrorState:
        """상태 전환을 시도한다.

        유효한 전환이면 상태를 변경하고 리스너를 호출한다.
        유효하지 않으면 현재 상태를 유지하고 경고 로그만 남긴다.

        Args:
            target: 전환 대상 상태

        Returns:
            전환 후 현재 상태
        """
        if target not in _VALID_TRANSITIONS.get(self._state, set()):
            logger.warning(
                "유효하지 않은 전환 무시: %s -> %s",
                _STATE_LABELS[self._state],
                _STATE_LABELS[target],
            )
            return self._state

        old = self._state
        self._state = target
        logger.info(
            "상태 전환: %s -> %s",
            _STATE_LABELS[old],
            _STATE_LABELS[target],
        )

        for listener in self._listeners:
            try:
                listener(old, target)
            except Exception:
                logger.exception("상태 변경 콜백 실행 중 예외 발생")

        return self._state

    # -----------------------------------------------------------------------
    # 이벤트 핸들러
    # -----------------------------------------------------------------------

    def on_person_detected(self) -> MirrorState:
        """사람 감지 이벤트를 처리한다.

        IDLE -> CALIBRATING 전환을 시도한다.
        IDLE 상태가 아니면 무시한다 (이미 사람이 감지된 상태).

        Returns:
            전환 후 상태
        """
        if self._state != MirrorState.IDLE:
            logger.debug("사람 감지 무시 — 이미 %s 상태", _STATE_LABELS[self._state])
            return self._state
        return self._transition(MirrorState.CALIBRATING)

    def on_person_lost(self) -> MirrorState:
        """사람 이탈 이벤트를 처리한다.

        어떤 상태에서든 IDLE로 전환한다.
        이미 IDLE이면 변경 없음.

        Returns:
            전환 후 상태 (항상 IDLE)
        """
        if self._state == MirrorState.IDLE:
            return self._state
        return self._transition(MirrorState.IDLE)

    def on_calibration_complete(self) -> MirrorState:
        """캘리브레이션 완료 이벤트를 처리한다.

        CALIBRATING -> FITTING 전환을 시도한다.

        Returns:
            전환 후 상태
        """
        return self._transition(MirrorState.FITTING)

    def on_size_change(self, new_size: str) -> MirrorState:
        """사이즈 변경 이벤트를 처리한다.

        FITTING -> SIZE_CHANGING 전환을 시도한다.

        Args:
            new_size: 새 사이즈 라벨 (예: "L", "XL")

        Returns:
            전환 후 상태
        """
        result = self._transition(MirrorState.SIZE_CHANGING)
        if result == MirrorState.SIZE_CHANGING:
            self._current_size = new_size
            logger.debug("사이즈 전환 대상: %s", new_size)
        return result

    def on_size_change_complete(self) -> MirrorState:
        """사이즈 변경 완료 이벤트를 처리한다.

        SIZE_CHANGING -> FITTING 전환을 시도한다.

        Returns:
            전환 후 상태
        """
        return self._transition(MirrorState.FITTING)

    def on_garment_change(self, garment_id: str) -> MirrorState:
        """의류 변경 이벤트를 처리한다.

        FITTING -> GARMENT_CHANGING 전환을 시도한다.

        Args:
            garment_id: 새 의류 ID

        Returns:
            전환 후 상태
        """
        result = self._transition(MirrorState.GARMENT_CHANGING)
        if result == MirrorState.GARMENT_CHANGING:
            self._current_garment_id = garment_id
            logger.debug("의류 전환 대상: %s", garment_id)
        return result

    def on_garment_change_complete(self) -> MirrorState:
        """의류 변경 완료 이벤트를 처리한다.

        GARMENT_CHANGING -> FITTING 전환을 시도한다.

        Returns:
            전환 후 상태
        """
        return self._transition(MirrorState.FITTING)

    def on_recalibrate(self) -> MirrorState:
        """재캘리브레이션 요청 이벤트를 처리한다.

        FITTING -> CALIBRATING 전환을 시도한다.
        FITTING 상태가 아니면 무시한다.

        Returns:
            전환 후 상태
        """
        if self._state != MirrorState.FITTING:
            logger.debug("재캘리브레이션 무시 — 현재 %s 상태", _STATE_LABELS[self._state])
            return self._state
        return self._transition(MirrorState.CALIBRATING)

    # -----------------------------------------------------------------------
    # 프로퍼티
    # -----------------------------------------------------------------------

    @property
    def state(self) -> MirrorState:
        """현재 상태를 반환한다."""
        return self._state

    @property
    def is_fitting(self) -> bool:
        """피팅 가능 상태(FITTING)인지 반환한다."""
        return self._state == MirrorState.FITTING

    @property
    def current_size(self) -> str:
        """현재 전환 중인 사이즈를 반환한다."""
        return self._current_size

    @property
    def current_garment_id(self) -> str:
        """현재 전환 중인 의류 ID를 반환한다."""
        return self._current_garment_id

    @property
    def state_label(self) -> str:
        """현재 상태의 한국어 라벨을 반환한다."""
        return _STATE_LABELS.get(self._state, "알 수 없음")


# ---------------------------------------------------------------------------
# TransitionManager
# ---------------------------------------------------------------------------


class TransitionManager:
    """사이즈/의류 전환 시 물리 초기화 + fade 애니메이션 관리.

    전환 시작 시 시작 시각을 기록하고,
    경과 시간에 따라 진행률(0.0~1.0)을 계산한다.
    fade_duration_ms 이후에는 전환 완료로 판정한다.

    사용법:
        manager = TransitionManager(fade_duration_ms=200.0)
        manager.start_size_transition("L")
        while not manager.is_complete:
            progress = manager.transition_progress
            # fade 애니메이션 적용
        manager.complete()
    """

    def __init__(self, fade_duration_ms: float = 200.0) -> None:
        """TransitionManager를 초기화한다.

        Args:
            fade_duration_ms: 전환 애니메이션 지속 시간 (밀리초)
        """
        if fade_duration_ms <= 0:
            logger.warning(
                "fade_duration_ms가 유효하지 않아 최소값으로 보정합니다: %.3f",
                fade_duration_ms,
            )
            fade_duration_ms = 1.0

        self._fade_duration_ms: float = fade_duration_ms
        self._is_transitioning: bool = False
        self._start_time: float = 0.0
        self._transition_type: str = ""  # "size" 또는 "garment"
        self._transition_target: str = ""
        self._time_provider: Callable[[], float] = time.monotonic
        logger.debug("TransitionManager 생성 — fade: %.0fms", fade_duration_ms)

    def start_size_transition(self, new_size: str) -> None:
        """사이즈 전환을 시작한다.

        새 메쉬 준비를 위한 전환을 시작하고 시작 시각을 기록한다.

        Args:
            new_size: 새 사이즈 라벨 (예: "L")
        """
        self._is_transitioning = True
        self._start_time = self._time_provider()
        self._transition_type = "size"
        self._transition_target = new_size
        logger.info("사이즈 전환 시작: %s", new_size)

    def start_garment_transition(self, garment_id: str) -> None:
        """의류 변경 전환을 시작한다.

        물리 초기화를 위한 전환을 시작하고 시작 시각을 기록한다.

        Args:
            garment_id: 새 의류 ID
        """
        self._is_transitioning = True
        self._start_time = self._time_provider()
        self._transition_type = "garment"
        self._transition_target = garment_id
        logger.info("의류 전환 시작: %s", garment_id)

    def complete(self) -> None:
        """전환을 완료 처리한다."""
        self._is_transitioning = False
        logger.info(
            "전환 완료: type=%s, target=%s",
            self._transition_type,
            self._transition_target,
        )

    @property
    def is_transitioning(self) -> bool:
        """전환 중 여부를 반환한다."""
        return self._is_transitioning

    @property
    def is_complete(self) -> bool:
        """전환이 완료 가능한 상태인지 반환한다.

        경과 시간이 fade_duration_ms를 초과하면 True.
        전환 중이 아니면 True.
        """
        if not self._is_transitioning:
            return True
        elapsed_ms = (self._time_provider() - self._start_time) * 1000.0
        return elapsed_ms >= self._fade_duration_ms

    @property
    def transition_progress(self) -> float:
        """전환 진행률(0.0~1.0)을 반환한다.

        전환 중이 아니면 0.0을 반환한다.
        경과 시간 / fade_duration_ms로 계산하며, 최대 1.0으로 클램핑한다.
        """
        if not self._is_transitioning:
            return 0.0
        elapsed_ms = (self._time_provider() - self._start_time) * 1000.0
        progress = elapsed_ms / self._fade_duration_ms
        return min(progress, 1.0)

    @property
    def transition_type(self) -> str:
        """현재 전환 유형을 반환한다.

        "size" 또는 "garment", 전환 중이 아니면 빈 문자열.
        """
        return self._transition_type if self._is_transitioning else ""

    @property
    def transition_target(self) -> str:
        """현재 전환 대상을 반환한다.

        사이즈 라벨 또는 의류 ID, 전환 중이 아니면 빈 문자열.
        """
        return self._transition_target if self._is_transitioning else ""

    @property
    def fade_duration_ms(self) -> float:
        """fade 애니메이션 지속 시간(밀리초)을 반환한다."""
        return self._fade_duration_ms

    def set_time_provider(self, provider: Callable[[], float]) -> None:
        """시간 제공자를 변경한다 (테스트용).

        Args:
            provider: 현재 시각(초)을 반환하는 callable
        """
        self._time_provider = provider
