"""미러 UI 상태 전환 테스트.

BDD 시나리오(pipeline/tests/features/state_machine.feature)를
일반 pytest로 구현한다.

MirrorStateMachine의 상태 전환 로직, 유효하지 않은 전환 무시,
콜백 호출, TransitionManager의 진행률 계산을 검증한다.
"""

from __future__ import annotations

from display.state_machine import (
    _STATE_LABELS,
    _VALID_TRANSITIONS,
    MirrorState,
    MirrorStateMachine,
    TransitionManager,
)

# ---------------------------------------------------------------------------
# 헬퍼: 상태 머신을 특정 상태까지 진행
# ---------------------------------------------------------------------------


def _advance_to_calibrating() -> MirrorStateMachine:
    """CALIBRATING 상태까지 진행된 상태 머신을 반환한다."""
    sm = MirrorStateMachine()
    sm.on_person_detected()
    return sm


def _advance_to_fitting() -> MirrorStateMachine:
    """FITTING 상태까지 진행된 상태 머신을 반환한다."""
    sm = _advance_to_calibrating()
    sm.on_calibration_complete()
    return sm


def _advance_to_size_changing() -> MirrorStateMachine:
    """SIZE_CHANGING 상태까지 진행된 상태 머신을 반환한다."""
    sm = _advance_to_fitting()
    sm.on_size_change("L")
    return sm


def _advance_to_garment_changing() -> MirrorStateMachine:
    """GARMENT_CHANGING 상태까지 진행된 상태 머신을 반환한다."""
    sm = _advance_to_fitting()
    sm.on_garment_change("garment-001")
    return sm


# ---------------------------------------------------------------------------
# BDD: 초기 상태
# ---------------------------------------------------------------------------


class TestMirrorStateMachine초기상태:
    """상태 머신의 초기 상태를 검증한다."""

    def test_초기_상태는_IDLE이다(self) -> None:
        """Given 상태 머신이 생성되면 Then 현재 상태는 IDLE이어야 한다."""
        sm = MirrorStateMachine()
        assert sm.state == MirrorState.IDLE

    def test_초기_상태에서_피팅_불가(self) -> None:
        """Given 상태 머신이 생성되면 Then 피팅 가능 상태가 아니어야 한다."""
        sm = MirrorStateMachine()
        assert sm.is_fitting is False

    def test_초기_상태_라벨(self) -> None:
        """초기 상태의 한국어 라벨은 '대기'이어야 한다."""
        sm = MirrorStateMachine()
        assert sm.state_label == "대기"


# ---------------------------------------------------------------------------
# BDD: 정상 전환
# ---------------------------------------------------------------------------


class TestMirrorStateMachine정상전환:
    """유효한 상태 전환을 검증한다."""

    def test_사람_감지_시_IDLE에서_CALIBRATING(self) -> None:
        """Given IDLE 상태 When 사람 감지 Then CALIBRATING."""
        sm = MirrorStateMachine()
        result = sm.on_person_detected()
        assert result == MirrorState.CALIBRATING
        assert sm.state == MirrorState.CALIBRATING

    def test_캘리브레이션_완료_시_FITTING(self) -> None:
        """Given CALIBRATING 상태 When 캘리브레이션 완료 Then FITTING."""
        sm = _advance_to_calibrating()
        result = sm.on_calibration_complete()
        assert result == MirrorState.FITTING
        assert sm.state == MirrorState.FITTING

    def test_FITTING_상태에서_피팅_가능(self) -> None:
        """Given FITTING 상태 Then 피팅 가능 상태여야 한다."""
        sm = _advance_to_fitting()
        assert sm.is_fitting is True

    def test_사이즈_변경_시_SIZE_CHANGING(self) -> None:
        """Given FITTING 상태 When 사이즈 변경 Then SIZE_CHANGING."""
        sm = _advance_to_fitting()
        result = sm.on_size_change("L")
        assert result == MirrorState.SIZE_CHANGING
        assert sm.state == MirrorState.SIZE_CHANGING

    def test_사이즈_변경_시_피팅_불가(self) -> None:
        """Given SIZE_CHANGING 상태 Then 피팅 가능 상태가 아니어야 한다."""
        sm = _advance_to_size_changing()
        assert sm.is_fitting is False

    def test_사이즈_변경_완료_시_FITTING_복귀(self) -> None:
        """Given SIZE_CHANGING 상태 When 변경 완료 Then FITTING."""
        sm = _advance_to_size_changing()
        result = sm.on_size_change_complete()
        assert result == MirrorState.FITTING
        assert sm.state == MirrorState.FITTING

    def test_의류_변경_시_GARMENT_CHANGING(self) -> None:
        """Given FITTING 상태 When 의류 변경 Then GARMENT_CHANGING."""
        sm = _advance_to_fitting()
        result = sm.on_garment_change("garment-001")
        assert result == MirrorState.GARMENT_CHANGING
        assert sm.state == MirrorState.GARMENT_CHANGING

    def test_의류_변경_완료_시_FITTING_복귀(self) -> None:
        """Given GARMENT_CHANGING 상태 When 변경 완료 Then FITTING."""
        sm = _advance_to_garment_changing()
        result = sm.on_garment_change_complete()
        assert result == MirrorState.FITTING
        assert sm.state == MirrorState.FITTING

    def test_재캘리브레이션_전환(self) -> None:
        """Given FITTING 상태 When 재캘리브레이션 Then CALIBRATING."""
        sm = _advance_to_fitting()
        result = sm.on_recalibrate()
        assert result == MirrorState.CALIBRATING
        assert sm.state == MirrorState.CALIBRATING

    def test_사이즈_변경_시_current_size_저장(self) -> None:
        """사이즈 변경 시 current_size가 올바르게 저장되어야 한다."""
        sm = _advance_to_fitting()
        sm.on_size_change("XL")
        assert sm.current_size == "XL"

    def test_의류_변경_시_current_garment_id_저장(self) -> None:
        """의류 변경 시 current_garment_id가 올바르게 저장되어야 한다."""
        sm = _advance_to_fitting()
        sm.on_garment_change("garment-999")
        assert sm.current_garment_id == "garment-999"


# ---------------------------------------------------------------------------
# BDD: 사람 이탈 (ANY -> IDLE)
# ---------------------------------------------------------------------------


class TestMirrorStateMachine사람이탈:
    """사람 이탈 시 어떤 상태에서든 IDLE로 전환되는 것을 검증한다."""

    def test_FITTING에서_사람_이탈(self) -> None:
        """Given FITTING 상태 When 사람 이탈 Then IDLE."""
        sm = _advance_to_fitting()
        result = sm.on_person_lost()
        assert result == MirrorState.IDLE

    def test_CALIBRATING에서_사람_이탈(self) -> None:
        """Given CALIBRATING 상태 When 사람 이탈 Then IDLE."""
        sm = _advance_to_calibrating()
        result = sm.on_person_lost()
        assert result == MirrorState.IDLE

    def test_SIZE_CHANGING에서_사람_이탈(self) -> None:
        """Given SIZE_CHANGING 상태 When 사람 이탈 Then IDLE."""
        sm = _advance_to_size_changing()
        result = sm.on_person_lost()
        assert result == MirrorState.IDLE

    def test_GARMENT_CHANGING에서_사람_이탈(self) -> None:
        """Given GARMENT_CHANGING 상태 When 사람 이탈 Then IDLE."""
        sm = _advance_to_garment_changing()
        result = sm.on_person_lost()
        assert result == MirrorState.IDLE

    def test_IDLE에서_사람_이탈_변경없음(self) -> None:
        """Given IDLE 상태 When 사람 이탈 Then IDLE 유지."""
        sm = MirrorStateMachine()
        result = sm.on_person_lost()
        assert result == MirrorState.IDLE


# ---------------------------------------------------------------------------
# BDD: 유효하지 않은 전환 (무시)
# ---------------------------------------------------------------------------


class TestMirrorStateMachine유효하지않은전환:
    """유효하지 않은 전환이 무시되는 것을 검증한다."""

    def test_IDLE에서_캘리브레이션_완료_무시(self) -> None:
        """Given IDLE 상태 When 캘리브레이션 완료 Then IDLE 유지."""
        sm = MirrorStateMachine()
        result = sm.on_calibration_complete()
        assert result == MirrorState.IDLE
        assert sm.state == MirrorState.IDLE

    def test_CALIBRATING에서_사이즈_변경_무시(self) -> None:
        """Given CALIBRATING 상태 When 사이즈 변경 Then CALIBRATING 유지."""
        sm = _advance_to_calibrating()
        result = sm.on_size_change("L")
        assert result == MirrorState.CALIBRATING
        assert sm.state == MirrorState.CALIBRATING

    def test_IDLE에서_의류_변경_무시(self) -> None:
        """Given IDLE 상태 When 의류 변경 Then IDLE 유지."""
        sm = MirrorStateMachine()
        result = sm.on_garment_change("garment-001")
        assert result == MirrorState.IDLE
        assert sm.state == MirrorState.IDLE

    def test_IDLE에서_사이즈_변경_무시(self) -> None:
        """Given IDLE 상태 When 사이즈 변경 Then IDLE 유지."""
        sm = MirrorStateMachine()
        result = sm.on_size_change("L")
        assert result == MirrorState.IDLE

    def test_IDLE에서_재캘리브레이션_무시(self) -> None:
        """Given IDLE 상태 When 재캘리브레이션 Then IDLE 유지."""
        sm = MirrorStateMachine()
        result = sm.on_recalibrate()
        assert result == MirrorState.IDLE

    def test_CALIBRATING에서_의류_변경_무시(self) -> None:
        """Given CALIBRATING 상태 When 의류 변경 Then CALIBRATING 유지."""
        sm = _advance_to_calibrating()
        result = sm.on_garment_change("garment-001")
        assert result == MirrorState.CALIBRATING

    def test_CALIBRATING에서_재캘리브레이션_무시(self) -> None:
        """Given CALIBRATING 상태 When 재캘리브레이션 Then CALIBRATING 유지."""
        sm = _advance_to_calibrating()
        result = sm.on_recalibrate()
        assert result == MirrorState.CALIBRATING

    def test_SIZE_CHANGING에서_사이즈_변경_무시(self) -> None:
        """Given SIZE_CHANGING 상태 When 사이즈 변경 Then SIZE_CHANGING 유지."""
        sm = _advance_to_size_changing()
        result = sm.on_size_change("XL")
        assert result == MirrorState.SIZE_CHANGING

    def test_GARMENT_CHANGING에서_의류_변경_무시(self) -> None:
        """Given GARMENT_CHANGING 상태 When 의류 변경 Then GARMENT_CHANGING 유지."""
        sm = _advance_to_garment_changing()
        result = sm.on_garment_change("garment-002")
        assert result == MirrorState.GARMENT_CHANGING

    def test_FITTING에서_사람_감지_무시(self) -> None:
        """Given FITTING 상태 When 사람 감지 Then FITTING 유지 (이미 감지됨)."""
        sm = _advance_to_fitting()
        result = sm.on_person_detected()
        assert result == MirrorState.FITTING


# ---------------------------------------------------------------------------
# BDD: 콜백 (옵저버)
# ---------------------------------------------------------------------------


class TestMirrorStateMachine콜백:
    """상태 변경 콜백 동작을 검증한다."""

    def test_전환_시_콜백_호출(self) -> None:
        """Given 콜백 등록 When 사람 감지 Then 콜백이 (IDLE, CALIBRATING)으로 호출."""
        sm = MirrorStateMachine()
        history: list[tuple[MirrorState, MirrorState]] = []
        sm.add_listener(lambda old, new: history.append((old, new)))

        sm.on_person_detected()

        assert len(history) == 1
        assert history[0] == (MirrorState.IDLE, MirrorState.CALIBRATING)

    def test_유효하지_않은_전환_시_콜백_미호출(self) -> None:
        """Given IDLE에서 콜백 등록 When 캘리브레이션 완료 Then 콜백 미호출."""
        sm = MirrorStateMachine()
        history: list[tuple[MirrorState, MirrorState]] = []
        sm.add_listener(lambda old, new: history.append((old, new)))

        sm.on_calibration_complete()

        assert len(history) == 0

    def test_연속_전환_시_콜백_다중_호출(self) -> None:
        """여러 전환에 대해 콜백이 순서대로 호출되어야 한다."""
        sm = MirrorStateMachine()
        history: list[tuple[MirrorState, MirrorState]] = []
        sm.add_listener(lambda old, new: history.append((old, new)))

        sm.on_person_detected()  # IDLE -> CALIBRATING
        sm.on_calibration_complete()  # CALIBRATING -> FITTING
        sm.on_size_change("L")  # FITTING -> SIZE_CHANGING

        assert len(history) == 3
        assert history[0] == (MirrorState.IDLE, MirrorState.CALIBRATING)
        assert history[1] == (MirrorState.CALIBRATING, MirrorState.FITTING)
        assert history[2] == (MirrorState.FITTING, MirrorState.SIZE_CHANGING)

    def test_콜백_제거(self) -> None:
        """콜백 제거 후 더 이상 호출되지 않아야 한다."""
        sm = MirrorStateMachine()
        history: list[tuple[MirrorState, MirrorState]] = []
        callback = lambda old, new: history.append((old, new))  # noqa: E731
        sm.add_listener(callback)
        sm.on_person_detected()
        assert len(history) == 1

        sm.remove_listener(callback)
        sm.on_calibration_complete()
        assert len(history) == 1  # 추가 호출 없음

    def test_존재하지_않는_콜백_제거_안전(self) -> None:
        """등록되지 않은 콜백 제거는 예외 없이 무시되어야 한다."""
        sm = MirrorStateMachine()
        dummy = lambda old, new: None  # noqa: E731
        sm.remove_listener(dummy)  # 예외 없이 동작

    def test_콜백_예외_시_상태_전환_유지(self) -> None:
        """콜백에서 예외가 발생해도 상태 전환은 완료되어야 한다."""
        sm = MirrorStateMachine()

        def failing_callback(old: MirrorState, new: MirrorState) -> None:
            raise ValueError("테스트 예외")

        sm.add_listener(failing_callback)
        sm.on_person_detected()

        # 콜백 예외에도 불구하고 상태 전환 완료
        assert sm.state == MirrorState.CALIBRATING

    def test_여러_콜백_등록(self) -> None:
        """여러 콜백이 모두 호출되어야 한다."""
        sm = MirrorStateMachine()
        history_a: list[MirrorState] = []
        history_b: list[MirrorState] = []
        sm.add_listener(lambda old, new: history_a.append(new))
        sm.add_listener(lambda old, new: history_b.append(new))

        sm.on_person_detected()

        assert history_a == [MirrorState.CALIBRATING]
        assert history_b == [MirrorState.CALIBRATING]

    def test_IDLE에서_사람_이탈_콜백_미호출(self) -> None:
        """이미 IDLE 상태에서 사람 이탈 시 콜백이 호출되지 않아야 한다."""
        sm = MirrorStateMachine()
        history: list[tuple[MirrorState, MirrorState]] = []
        sm.add_listener(lambda old, new: history.append((old, new)))

        sm.on_person_lost()

        assert len(history) == 0


# ---------------------------------------------------------------------------
# BDD: 전체 워크플로우
# ---------------------------------------------------------------------------


class TestMirrorStateMachine워크플로우:
    """전체 상태 전환 워크플로우를 검증한다."""

    def test_전체_피팅_워크플로우(self) -> None:
        """IDLE -> CALIBRATING -> FITTING -> SIZE_CHANGING -> FITTING."""
        sm = MirrorStateMachine()
        assert sm.state == MirrorState.IDLE

        sm.on_person_detected()
        assert sm.state == MirrorState.CALIBRATING

        sm.on_calibration_complete()
        assert sm.state == MirrorState.FITTING
        assert sm.is_fitting is True

        sm.on_size_change("L")
        assert sm.state == MirrorState.SIZE_CHANGING
        assert sm.is_fitting is False

        sm.on_size_change_complete()
        assert sm.state == MirrorState.FITTING
        assert sm.is_fitting is True

    def test_의류_변경_워크플로우(self) -> None:
        """FITTING -> GARMENT_CHANGING -> FITTING."""
        sm = _advance_to_fitting()

        sm.on_garment_change("garment-001")
        assert sm.state == MirrorState.GARMENT_CHANGING

        sm.on_garment_change_complete()
        assert sm.state == MirrorState.FITTING

    def test_재캘리브레이션_후_다시_피팅(self) -> None:
        """FITTING -> CALIBRATING -> FITTING."""
        sm = _advance_to_fitting()

        sm.on_recalibrate()
        assert sm.state == MirrorState.CALIBRATING

        sm.on_calibration_complete()
        assert sm.state == MirrorState.FITTING


# ---------------------------------------------------------------------------
# BDD: 상수 및 메타데이터
# ---------------------------------------------------------------------------


class TestMirrorState상수:
    """MirrorState 열거형과 관련 상수를 검증한다."""

    def test_MirrorState_5개_값(self) -> None:
        """MirrorState에 5개 값이 정의되어야 한다."""
        assert len(MirrorState) == 5

    def test_모든_상태에_한국어_라벨(self) -> None:
        """모든 MirrorState에 한국어 라벨이 정의되어야 한다."""
        for state in MirrorState:
            assert state in _STATE_LABELS

    def test_모든_상태에_전환_맵_정의(self) -> None:
        """모든 MirrorState에 유효 전환 맵이 정의되어야 한다."""
        for state in MirrorState:
            assert state in _VALID_TRANSITIONS


# ---------------------------------------------------------------------------
# BDD: TransitionManager 초기 상태
# ---------------------------------------------------------------------------


class TestTransitionManager초기상태:
    """TransitionManager 초기 상태를 검증한다."""

    def test_초기_전환_중_아님(self) -> None:
        """Given TransitionManager 생성 Then 전환 중이 아니어야 한다."""
        manager = TransitionManager()
        assert manager.is_transitioning is False

    def test_초기_진행률_0(self) -> None:
        """Given TransitionManager 생성 Then 진행률은 0.0이어야 한다."""
        manager = TransitionManager()
        assert manager.transition_progress == 0.0

    def test_초기_전환_유형_빈문자열(self) -> None:
        """전환 중이 아니면 전환 유형은 빈 문자열이어야 한다."""
        manager = TransitionManager()
        assert manager.transition_type == ""

    def test_초기_전환_대상_빈문자열(self) -> None:
        """전환 중이 아니면 전환 대상은 빈 문자열이어야 한다."""
        manager = TransitionManager()
        assert manager.transition_target == ""

    def test_기본_fade_duration(self) -> None:
        """기본 fade_duration_ms는 200.0이어야 한다."""
        manager = TransitionManager()
        assert manager.fade_duration_ms == 200.0

    def test_커스텀_fade_duration(self) -> None:
        """커스텀 fade_duration_ms가 설정되어야 한다."""
        manager = TransitionManager(fade_duration_ms=500.0)
        assert manager.fade_duration_ms == 500.0

    def test_fade_duration_0_입력_시_최소값으로_보정되어야_한다(self) -> None:
        """fade_duration_ms=0은 1ms로 보정되어야 한다."""
        manager = TransitionManager(fade_duration_ms=0.0)
        assert manager.fade_duration_ms == 1.0

    def test_fade_duration_음수_입력_시_최소값으로_보정되어야_한다(self) -> None:
        """fade_duration_ms<0은 1ms로 보정되어야 한다."""
        manager = TransitionManager(fade_duration_ms=-100.0)
        assert manager.fade_duration_ms == 1.0

    def test_초기_is_complete_True(self) -> None:
        """전환 중이 아니면 is_complete는 True이어야 한다."""
        manager = TransitionManager()
        assert manager.is_complete is True


# ---------------------------------------------------------------------------
# BDD: TransitionManager 사이즈 전환
# ---------------------------------------------------------------------------


class TestTransitionManager사이즈전환:
    """TransitionManager 사이즈 전환을 검증한다."""

    def test_사이즈_전환_시작(self) -> None:
        """Given 생성된 상태 When 사이즈 전환 시작 Then 전환 중이어야 한다."""
        manager = TransitionManager()
        manager.start_size_transition("L")
        assert manager.is_transitioning is True

    def test_사이즈_전환_유형(self) -> None:
        """사이즈 전환 유형은 'size'이어야 한다."""
        manager = TransitionManager()
        manager.start_size_transition("L")
        assert manager.transition_type == "size"

    def test_사이즈_전환_대상(self) -> None:
        """사이즈 전환 대상이 올바르게 설정되어야 한다."""
        manager = TransitionManager()
        manager.start_size_transition("L")
        assert manager.transition_target == "L"


# ---------------------------------------------------------------------------
# BDD: TransitionManager 의류 전환
# ---------------------------------------------------------------------------


class TestTransitionManager의류전환:
    """TransitionManager 의류 전환을 검증한다."""

    def test_의류_전환_시작(self) -> None:
        """Given 생성된 상태 When 의류 전환 시작 Then 전환 중이어야 한다."""
        manager = TransitionManager()
        manager.start_garment_transition("garment-002")
        assert manager.is_transitioning is True

    def test_의류_전환_유형(self) -> None:
        """의류 전환 유형은 'garment'이어야 한다."""
        manager = TransitionManager()
        manager.start_garment_transition("garment-002")
        assert manager.transition_type == "garment"

    def test_의류_전환_대상(self) -> None:
        """의류 전환 대상이 올바르게 설정되어야 한다."""
        manager = TransitionManager()
        manager.start_garment_transition("garment-002")
        assert manager.transition_target == "garment-002"


# ---------------------------------------------------------------------------
# BDD: TransitionManager 진행률
# ---------------------------------------------------------------------------


class TestTransitionManager진행률:
    """TransitionManager 진행률 계산을 검증한다."""

    def test_경과_절반_시_진행률_약_0_5(self) -> None:
        """Given 전환 중 When 절반 경과 Then 진행률 약 0.5."""
        manager = TransitionManager(fade_duration_ms=200.0)
        current_time = 100.0  # 초 단위 시작 시각

        # 시간 제공자 모킹: 시작 시 100.0초
        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        # 0.1초(100ms) 경과 -> 200ms의 절반
        current_time = 100.1
        progress = manager.transition_progress
        assert abs(progress - 0.5) < 0.01

    def test_경과_초과_시_진행률_1_0(self) -> None:
        """Given 전환 중 When duration 초과 Then 진행률 1.0."""
        manager = TransitionManager(fade_duration_ms=200.0)
        current_time = 100.0

        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        # 0.3초(300ms) 경과 -> 200ms 초과
        current_time = 100.3
        progress = manager.transition_progress
        assert progress == 1.0

    def test_전환_완료_시_is_complete(self) -> None:
        """경과 시간이 fade_duration을 초과하면 is_complete이 True."""
        manager = TransitionManager(fade_duration_ms=200.0)
        current_time = 100.0

        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        current_time = 100.3  # 300ms 경과
        assert manager.is_complete is True

    def test_전환_미완료_시_is_complete_False(self) -> None:
        """경과 시간이 fade_duration 미만이면 is_complete이 False."""
        manager = TransitionManager(fade_duration_ms=200.0)
        current_time = 100.0

        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        current_time = 100.05  # 50ms 경과
        assert manager.is_complete is False

    def test_진행률_0에서_시작(self) -> None:
        """전환 직후 진행률은 0.0이어야 한다."""
        manager = TransitionManager(fade_duration_ms=200.0)
        current_time = 100.0

        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        # 시작 시각과 동일
        progress = manager.transition_progress
        assert progress == 0.0

    def test_complete_호출_후_전환_중지(self) -> None:
        """complete() 호출 후 전환 중이 아니어야 한다."""
        manager = TransitionManager()
        manager.start_size_transition("L")
        assert manager.is_transitioning is True

        manager.complete()
        assert manager.is_transitioning is False
        assert manager.transition_progress == 0.0

    def test_complete_후_전환_유형_빈문자열(self) -> None:
        """complete() 후 전환 유형은 빈 문자열이어야 한다."""
        manager = TransitionManager()
        manager.start_size_transition("L")
        manager.complete()
        assert manager.transition_type == ""

    def test_complete_후_전환_대상_빈문자열(self) -> None:
        """complete() 후 전환 대상은 빈 문자열이어야 한다."""
        manager = TransitionManager()
        manager.start_garment_transition("garment-001")
        manager.complete()
        assert manager.transition_target == ""

    def test_보정된_fade_duration에서도_진행률_계산이_가능해야_한다(self) -> None:
        """fade_duration=0 입력 보정 후에도 transition_progress 계산이 안전해야 한다."""
        manager = TransitionManager(fade_duration_ms=0.0)
        current_time = 10.0

        manager.set_time_provider(lambda: current_time)
        manager.start_size_transition("L")

        current_time = 10.001
        progress = manager.transition_progress
        assert 0.0 <= progress <= 1.0
