"""QoS 컨트롤러 테스트 (DATA-028).

FPS 기반 5단계 품질 자동 강등/승격 + 히스테리시스를 검증한다.

BDD 시나리오:
    - 초기 상태 (ULTRA, FPS 0.0)
    - FPS 측정 (슬라이딩 윈도우)
    - 강등 로직 (FPS < 현재 레벨 기준 → 1단계 강등)
    - 승격 로직 (FPS >= 상위 레벨 기준 + 2fps → 1단계 승격)
    - 점진적 변경 (한 번에 1단계만)
    - 히스테리시스 (마지막 변경 후 3초 이내 재변경 금지)
    - 리셋 (ULTRA로 복귀)
    - QoS 파라미터 매핑
"""

from __future__ import annotations

from core.qos_controller import QOS_PARAMS, QoSController
from core.types import QoSLevel

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _record_frames_at_fps(
    controller: QoSController,
    fps: float,
    count: int,
    start_time: float = 0.0,
) -> float:
    """지정된 FPS로 프레임을 기록하고, 마지막 타임스탬프를 반환한다.

    Args:
        controller: QoSController 인스턴스
        fps: 시뮬레이션할 FPS
        count: 기록할 프레임 수
        start_time: 시작 시각 (초)

    Returns:
        마지막 프레임의 타임스탬프
    """
    interval = 1.0 / fps if fps > 0 else 1.0
    t = start_time
    for _ in range(count):
        controller.record_frame(t)
        t += interval
    return t


def _setup_controller_at_level(
    level: QoSLevel,
    fps: float,
    *,
    window_seconds: float = 2.0,
    hysteresis_seconds: float = 3.0,
) -> QoSController:
    """특정 레벨과 FPS로 설정된 컨트롤러를 생성한다.

    ULTRA에서 시작하여 원하는 레벨까지 순차 강등시킨다.
    강등 사이에 히스테리시스 시간을 충분히 경과시킨다.
    최종 FPS 설정 후 히스테리시스도 반드시 경과시킨다.

    Args:
        level: 도달할 QoS 레벨
        fps: 최종 FPS 설정
        window_seconds: FPS 윈도우 크기
        hysteresis_seconds: 히스테리시스 시간

    Returns:
        설정 완료된 QoSController
    """
    controller = QoSController(
        target_fps=30.0,
        window_seconds=window_seconds,
        hysteresis_seconds=hysteresis_seconds,
    )

    # ULTRA에서 목표 레벨까지 순차 강등
    current_time = 0.0
    for _target_value in range(1, level.value + 1):
        # 낮은 FPS로 기록하여 강등 유도
        current_time = _record_frames_at_fps(controller, 5.0, 30, start_time=current_time)
        controller.adjust()
        # 히스테리시스 경과를 위해 시간 점프
        current_time += hysteresis_seconds + 1.0

    # 히스테리시스 경과 보장 (마지막 강등 이후 충분한 시간 확보)
    current_time += hysteresis_seconds + 1.0

    # 최종 FPS 설정 (슬라이딩 윈도우를 원하는 FPS로 채움)
    # 윈도우 크기의 절반 이내에서 프레임을 기록하여 윈도우 내 FPS가 정확하도록 함
    frame_count = max(int(fps * window_seconds * 0.8), 10)
    _record_frames_at_fps(controller, fps, frame_count, start_time=current_time)

    return controller


# ---------------------------------------------------------------------------
# BDD: 초기 상태
# ---------------------------------------------------------------------------


class TestQoS초기상태:
    """QoSController 생성 직후 초기 상태를 검증한다."""

    def test_초기_레벨은_ULTRA(self) -> None:
        """생성 직후 current_level은 ULTRA이어야 한다."""
        controller = QoSController()

        assert controller.current_level == QoSLevel.ULTRA

    def test_초기_FPS는_0(self) -> None:
        """프레임 기록 전 current_fps는 0.0이어야 한다."""
        controller = QoSController()

        assert controller.current_fps == 0.0

    def test_기본_설정값(self) -> None:
        """기본 설정값이 올바르게 적용되어야 한다."""
        controller = QoSController()

        assert controller.current_level == QoSLevel.ULTRA
        assert controller.current_fps == 0.0

    def test_커스텀_설정값(self) -> None:
        """커스텀 설정값이 올바르게 적용되어야 한다."""
        controller = QoSController(
            target_fps=60.0,
            window_seconds=2.0,
            hysteresis_seconds=5.0,
        )

        assert controller.current_level == QoSLevel.ULTRA


# ---------------------------------------------------------------------------
# BDD: FPS 측정 (슬라이딩 윈도우)
# ---------------------------------------------------------------------------


class TestQoSFPS측정:
    """슬라이딩 윈도우 기반 FPS 계산을 검증한다."""

    def test_30fps_프레임_기록(self) -> None:
        """30fps로 프레임 기록 시 FPS가 약 30이어야 한다."""
        controller = QoSController(window_seconds=2.0)

        _record_frames_at_fps(controller, 30.0, 60)

        assert abs(controller.current_fps - 30.0) < 2.0

    def test_60fps_프레임_기록(self) -> None:
        """60fps로 프레임 기록 시 FPS가 약 60이어야 한다."""
        controller = QoSController(window_seconds=2.0)

        _record_frames_at_fps(controller, 60.0, 120)

        assert abs(controller.current_fps - 60.0) < 3.0

    def test_10fps_프레임_기록(self) -> None:
        """10fps로 프레임 기록 시 FPS가 약 10이어야 한다."""
        controller = QoSController(window_seconds=2.0)

        _record_frames_at_fps(controller, 10.0, 20)

        assert abs(controller.current_fps - 10.0) < 2.0

    def test_슬라이딩_윈도우_오래된_프레임_제거(self) -> None:
        """윈도우 밖의 오래된 프레임은 FPS 계산에서 제외되어야 한다."""
        controller = QoSController(window_seconds=1.0)

        # 처음: 10fps로 기록
        last_time = _record_frames_at_fps(controller, 10.0, 30)
        # 이후: 60fps로 기록 (이전 10fps 프레임은 윈도우 밖으로 밀려남)
        _record_frames_at_fps(controller, 60.0, 60, start_time=last_time)

        # 최근 윈도우 내에는 60fps 프레임만 존재
        assert controller.current_fps > 40.0

    def test_프레임_1개이면_FPS_0(self) -> None:
        """프레임이 1개뿐이면 FPS는 0.0이어야 한다."""
        controller = QoSController()

        controller.record_frame(0.0)

        assert controller.current_fps == 0.0

    def test_동일_시각_프레임이면_FPS_0(self) -> None:
        """모든 프레임이 동일 시각이면 FPS는 0.0이어야 한다."""
        controller = QoSController()

        for _ in range(10):
            controller.record_frame(1.0)

        assert controller.current_fps == 0.0


# ---------------------------------------------------------------------------
# BDD: 강등 로직
# ---------------------------------------------------------------------------


class TestQoS강등:
    """FPS 미달 시 1단계 강등을 검증한다."""

    def test_ULTRA에서_HIGH로_강등(self) -> None:
        """FPS가 ULTRA 기준(28) 미달이면 HIGH로 강등되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=25.0)

        result = controller.adjust()

        assert result == QoSLevel.HIGH
        assert controller.current_level == QoSLevel.HIGH

    def test_HIGH에서_MEDIUM으로_강등(self) -> None:
        """FPS가 HIGH 기준(24) 미달이면 MEDIUM으로 강등되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.HIGH, fps=20.0)

        result = controller.adjust()

        assert result == QoSLevel.MEDIUM
        assert controller.current_level == QoSLevel.MEDIUM

    def test_MEDIUM에서_LOW로_강등(self) -> None:
        """FPS가 MEDIUM 기준(18) 미달이면 LOW로 강등되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.MEDIUM, fps=15.0)

        result = controller.adjust()

        assert result == QoSLevel.LOW
        assert controller.current_level == QoSLevel.LOW

    def test_LOW에서_MINIMAL로_강등(self) -> None:
        """FPS가 LOW 기준(12) 미달이면 MINIMAL로 강등되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.LOW, fps=10.0)

        result = controller.adjust()

        assert result == QoSLevel.MINIMAL
        assert controller.current_level == QoSLevel.MINIMAL

    def test_MINIMAL에서_더_이상_강등_불가(self) -> None:
        """MINIMAL 레벨에서는 FPS가 낮아도 더 이상 강등되지 않아야 한다."""
        controller = _setup_controller_at_level(QoSLevel.MINIMAL, fps=5.0)

        result = controller.adjust()

        assert result == QoSLevel.MINIMAL
        assert controller.current_level == QoSLevel.MINIMAL

    def test_FPS가_정확히_기준이면_강등_안됨(self) -> None:
        """FPS가 정확히 현재 레벨 기준과 같으면 강등되지 않아야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=28.0)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA

    def test_FPS가_기준보다_살짝_높으면_강등_안됨(self) -> None:
        """FPS가 현재 레벨 기준보다 조금 높으면 강등되지 않아야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=29.0)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA


# ---------------------------------------------------------------------------
# BDD: 승격 로직
# ---------------------------------------------------------------------------


class TestQoS승격:
    """FPS 충분 시 1단계 승격을 검증한다."""

    def test_HIGH에서_ULTRA로_승격(self) -> None:
        """FPS >= ULTRA 기준(28) + 여유(2) = 30이면 ULTRA로 승격되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.HIGH, fps=30.0)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA
        assert controller.current_level == QoSLevel.ULTRA

    def test_MEDIUM에서_HIGH로_승격(self) -> None:
        """FPS >= HIGH 기준(24) + 여유(2) = 26이면 HIGH로 승격되어야 한다."""
        # 부동소수점 오차 보정을 위해 기준보다 약간 높은 FPS 사용
        controller = _setup_controller_at_level(QoSLevel.MEDIUM, fps=27.0)

        result = controller.adjust()

        assert result == QoSLevel.HIGH
        assert controller.current_level == QoSLevel.HIGH

    def test_LOW에서_MEDIUM으로_승격(self) -> None:
        """FPS >= MEDIUM 기준(18) + 여유(2) = 20이면 MEDIUM으로 승격되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.LOW, fps=20.0)

        result = controller.adjust()

        assert result == QoSLevel.MEDIUM
        assert controller.current_level == QoSLevel.MEDIUM

    def test_MINIMAL에서_LOW로_승격(self) -> None:
        """FPS >= LOW 기준(12) + 여유(2) = 14이면 LOW로 승격되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.MINIMAL, fps=14.0)

        result = controller.adjust()

        assert result == QoSLevel.LOW
        assert controller.current_level == QoSLevel.LOW

    def test_ULTRA에서_더_이상_승격_불가(self) -> None:
        """ULTRA 레벨에서는 FPS가 높아도 더 이상 승격되지 않아야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=60.0)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA

    def test_승격_기준_미달이면_승격_안됨(self) -> None:
        """FPS가 승격 기준(상위 기준 + 2)에 미달하면 승격되지 않아야 한다."""
        # HIGH에서 ULTRA 승격 기준: 28 + 2 = 30
        controller = _setup_controller_at_level(QoSLevel.HIGH, fps=29.0)

        result = controller.adjust()

        assert result == QoSLevel.HIGH

    def test_승격_기준_충족하면_승격(self) -> None:
        """FPS가 승격 기준을 충족하면 승격되어야 한다."""
        # MEDIUM에서 HIGH 승격 기준: 24 + 2 = 26, 여유를 두고 27로 설정
        controller = _setup_controller_at_level(
            QoSLevel.MEDIUM, fps=27.0, hysteresis_seconds=0.0,
        )

        result = controller.adjust()

        assert result == QoSLevel.HIGH


# ---------------------------------------------------------------------------
# BDD: 점진적 변경 (한 번에 1단계)
# ---------------------------------------------------------------------------


class TestQoS점진적변경:
    """한 번에 1단계만 변경됨을 검증한다."""

    def test_강등은_한_번에_1단계(self) -> None:
        """FPS가 아무리 낮아도 한 번의 adjust()로 1단계만 강등되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=5.0)

        result = controller.adjust()

        # ULTRA → HIGH (MEDIUM이나 LOW로 바로 가지 않음)
        assert result == QoSLevel.HIGH

    def test_승격은_한_번에_1단계(self) -> None:
        """FPS가 아무리 높아도 한 번의 adjust()로 1단계만 승격되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.LOW, fps=60.0)

        result = controller.adjust()

        # LOW → MEDIUM (HIGH나 ULTRA로 바로 가지 않음)
        assert result == QoSLevel.MEDIUM

    def test_연속_강등으로_MINIMAL_도달(self) -> None:
        """히스테리시스를 경과시키며 연속 강등하면 MINIMAL에 도달해야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        current_time = 0.0
        for _ in range(4):  # ULTRA → HIGH → MEDIUM → LOW → MINIMAL
            current_time = _record_frames_at_fps(controller, 5.0, 30, start_time=current_time)
            controller.adjust()
            current_time += 4.0  # 히스테리시스 경과

        assert controller.current_level == QoSLevel.MINIMAL


# ---------------------------------------------------------------------------
# BDD: 히스테리시스
# ---------------------------------------------------------------------------


class TestQoS히스테리시스:
    """히스테리시스로 빠른 레벨 진동을 방지함을 검증한다."""

    def test_히스테리시스_시간_내_재변경_금지(self) -> None:
        """마지막 레벨 변경 후 3초 이내에는 재변경되지 않아야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        # 1단계 강등 (ULTRA → HIGH)
        t = _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()
        assert controller.current_level == QoSLevel.HIGH

        # 히스테리시스 시간 내에 다시 FPS 낮추고 adjust
        t = _record_frames_at_fps(controller, 15.0, 30, start_time=t)
        controller.adjust()

        # 히스테리시스 때문에 여전히 HIGH
        assert controller.current_level == QoSLevel.HIGH

    def test_히스테리시스_경과_후_변경_가능(self) -> None:
        """히스테리시스 시간이 경과하면 다시 변경 가능해야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        # 1단계 강등 (ULTRA → HIGH)
        t = _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()
        assert controller.current_level == QoSLevel.HIGH

        # 3초 이상 경과 후 FPS 낮추고 adjust
        t += 4.0  # 히스테리시스 경과
        t = _record_frames_at_fps(controller, 15.0, 30, start_time=t)
        controller.adjust()

        # 이제 MEDIUM으로 강등 가능
        assert controller.current_level == QoSLevel.MEDIUM

    def test_히스테리시스_승격에도_적용(self) -> None:
        """히스테리시스는 승격에도 동일하게 적용되어야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        # ULTRA → HIGH 강등
        t = _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()
        assert controller.current_level == QoSLevel.HIGH

        # 히스테리시스 시간 내에 FPS 높여서 승격 시도
        t = _record_frames_at_fps(controller, 35.0, 30, start_time=t)
        controller.adjust()

        # 히스테리시스 때문에 여전히 HIGH
        assert controller.current_level == QoSLevel.HIGH

    def test_히스테리시스_경과_후_승격(self) -> None:
        """히스테리시스 경과 후에는 승격이 가능해야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        # ULTRA → HIGH 강등
        t = _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()
        assert controller.current_level == QoSLevel.HIGH

        # 3초 이상 경과 후 FPS 높이기
        t += 4.0
        t = _record_frames_at_fps(controller, 35.0, 60, start_time=t)
        controller.adjust()

        # 이제 ULTRA로 승격 가능
        assert controller.current_level == QoSLevel.ULTRA

    def test_최초_강등에는_히스테리시스_미적용(self) -> None:
        """아직 레벨 변경이 없었으면 즉시 강등 가능해야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()

        # 히스테리시스 없이 즉시 강등
        assert controller.current_level == QoSLevel.HIGH

    def test_진동_방지_시나리오(self) -> None:
        """FPS가 경계값 근처에서 진동해도 레벨이 안정적이어야 한다."""
        controller = QoSController(
            target_fps=30.0,
            window_seconds=1.0,
            hysteresis_seconds=3.0,
        )

        # ULTRA → HIGH 강등
        t = _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()
        assert controller.current_level == QoSLevel.HIGH

        # 경계값 근처 진동 (27~31 반복) — 히스테리시스 내
        for fps in [31.0, 27.0, 32.0, 26.0]:
            t = _record_frames_at_fps(controller, fps, 15, start_time=t)
            controller.adjust()

        # 히스테리시스 때문에 계속 HIGH 유지
        assert controller.current_level == QoSLevel.HIGH


# ---------------------------------------------------------------------------
# BDD: 리셋
# ---------------------------------------------------------------------------


class TestQoS리셋:
    """reset() 호출 시 초기 상태로 복귀를 검증한다."""

    def test_리셋_시_ULTRA로_복귀(self) -> None:
        """reset() 호출 시 레벨이 ULTRA로 복귀해야 한다."""
        controller = _setup_controller_at_level(QoSLevel.MINIMAL, fps=5.0)
        assert controller.current_level == QoSLevel.MINIMAL

        controller.reset()

        assert controller.current_level == QoSLevel.ULTRA

    def test_리셋_시_FPS_0으로_초기화(self) -> None:
        """reset() 호출 시 FPS가 0.0으로 초기화되어야 한다."""
        controller = QoSController()
        _record_frames_at_fps(controller, 30.0, 60)
        assert controller.current_fps > 0.0

        controller.reset()

        assert controller.current_fps == 0.0

    def test_리셋_후_히스테리시스_초기화(self) -> None:
        """reset() 후 히스테리시스 없이 즉시 변경 가능해야 한다."""
        controller = _setup_controller_at_level(QoSLevel.HIGH, fps=20.0)

        controller.reset()
        assert controller.current_level == QoSLevel.ULTRA

        # 즉시 프레임 기록 후 강등 시도
        _record_frames_at_fps(controller, 20.0, 30, start_time=0.0)
        controller.adjust()

        # 히스테리시스 없이 즉시 강등
        assert controller.current_level == QoSLevel.HIGH

    def test_리셋_후_다시_정상_동작(self) -> None:
        """reset() 후 전체 QoS 로직이 정상 동작해야 한다."""
        controller = _setup_controller_at_level(QoSLevel.MINIMAL, fps=5.0)

        controller.reset()

        # 높은 FPS → ULTRA 유지
        _record_frames_at_fps(controller, 35.0, 60)
        controller.adjust()
        assert controller.current_level == QoSLevel.ULTRA


# ---------------------------------------------------------------------------
# BDD: QoS 파라미터 매핑
# ---------------------------------------------------------------------------


class TestQoS파라미터매핑:
    """각 QoS 레벨에 대한 파이프라인 파라미터 매핑을 검증한다."""

    def test_ULTRA_파라미터(self) -> None:
        """ULTRA 레벨의 파라미터가 올바르게 매핑되어야 한다."""
        params = QOS_PARAMS[QoSLevel.ULTRA]

        assert params["vision_skip"] == 1
        assert params["physics_substeps"] == 4
        assert params["render_scale"] == 1.0

    def test_HIGH_파라미터(self) -> None:
        """HIGH 레벨의 파라미터가 올바르게 매핑되어야 한다."""
        params = QOS_PARAMS[QoSLevel.HIGH]

        assert params["vision_skip"] == 1
        assert params["physics_substeps"] == 2
        assert params["render_scale"] == 0.75

    def test_MEDIUM_파라미터(self) -> None:
        """MEDIUM 레벨의 파라미터가 올바르게 매핑되어야 한다."""
        params = QOS_PARAMS[QoSLevel.MEDIUM]

        assert params["vision_skip"] == 2
        assert params["physics_substeps"] == 1
        assert params["render_scale"] == 0.5

    def test_LOW_파라미터(self) -> None:
        """LOW 레벨의 파라미터가 올바르게 매핑되어야 한다."""
        params = QOS_PARAMS[QoSLevel.LOW]

        assert params["vision_skip"] == 3
        assert params["physics_substeps"] == 0
        assert params["render_scale"] == 0.35

    def test_MINIMAL_파라미터(self) -> None:
        """MINIMAL 레벨의 파라미터가 올바르게 매핑되어야 한다."""
        params = QOS_PARAMS[QoSLevel.MINIMAL]

        assert params["vision_skip"] == 4
        assert params["physics_substeps"] == 0
        assert params["render_scale"] == 0.25

    def test_모든_레벨에_파라미터_존재(self) -> None:
        """모든 QoSLevel에 대해 파라미터가 정의되어야 한다."""
        for level in QoSLevel:
            assert level in QOS_PARAMS
            assert "vision_skip" in QOS_PARAMS[level]
            assert "physics_substeps" in QOS_PARAMS[level]
            assert "render_scale" in QOS_PARAMS[level]

    def test_컨트롤러_params_속성(self) -> None:
        """controller.params가 현재 레벨의 파라미터를 반환해야 한다."""
        controller = QoSController()

        assert controller.params == QOS_PARAMS[QoSLevel.ULTRA]

    def test_레벨_변경_후_params_갱신(self) -> None:
        """레벨 변경 후 params가 새 레벨의 파라미터를 반환해야 한다."""
        controller = QoSController(window_seconds=1.0)
        _record_frames_at_fps(controller, 20.0, 30)
        controller.adjust()

        assert controller.current_level == QoSLevel.HIGH
        assert controller.params == QOS_PARAMS[QoSLevel.HIGH]


# ---------------------------------------------------------------------------
# BDD: 레벨 유지
# ---------------------------------------------------------------------------


class TestQoS레벨유지:
    """FPS가 기준 충족 시 레벨이 유지됨을 검증한다."""

    def test_ULTRA_기준_충족_시_유지(self) -> None:
        """FPS >= 28이면 ULTRA가 유지되어야 한다."""
        controller = _setup_controller_at_level(QoSLevel.ULTRA, fps=30.0)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA

    def test_HIGH_기준_충족_승격_미달_시_유지(self) -> None:
        """FPS가 HIGH 기준 이상이지만 승격 기준 미달이면 HIGH 유지되어야 한다."""
        # HIGH 기준: 24, 승격 기준(ULTRA): 28 + 2 = 30
        controller = _setup_controller_at_level(QoSLevel.HIGH, fps=25.0)

        result = controller.adjust()

        assert result == QoSLevel.HIGH

    def test_프레임_없을_때_adjust_호출_안전(self) -> None:
        """프레임 기록 없이 adjust()를 호출해도 에러가 없어야 한다."""
        controller = QoSController()

        result = controller.adjust()

        # FPS 0.0 < ULTRA 기준(28) → 강등
        assert result == QoSLevel.HIGH

    def test_adjust_반환값과_current_level_일치(self) -> None:
        """adjust() 반환값과 current_level이 항상 일치해야 한다."""
        controller = QoSController(window_seconds=1.0)
        _record_frames_at_fps(controller, 25.0, 30)

        result = controller.adjust()

        assert result == controller.current_level


# ---------------------------------------------------------------------------
# BDD: 엣지 케이스
# ---------------------------------------------------------------------------


class TestQoS엣지케이스:
    """엣지 케이스와 경계값을 검증한다."""

    def test_매우_높은_FPS(self) -> None:
        """매우 높은 FPS에서도 정상 동작해야 한다."""
        controller = QoSController(window_seconds=1.0)
        _record_frames_at_fps(controller, 1000.0, 1000)

        result = controller.adjust()

        assert result == QoSLevel.ULTRA

    def test_매우_낮은_FPS(self) -> None:
        """매우 낮은 FPS에서도 정상 동작해야 한다."""
        controller = QoSController(window_seconds=2.0)
        _record_frames_at_fps(controller, 1.0, 5)

        result = controller.adjust()

        # ULTRA → HIGH 강등 (한 단계만)
        assert result == QoSLevel.HIGH

    def test_record_frame_단조증가_아닐_때(self) -> None:
        """타임스탬프가 단조증가하지 않아도 에러가 없어야 한다."""
        controller = QoSController()

        controller.record_frame(10.0)
        controller.record_frame(5.0)  # 시간 역행
        controller.record_frame(15.0)

        # 에러 없이 동작
        controller.adjust()

    def test_window_seconds_0이면_프레임_즉시_제거(self) -> None:
        """window_seconds가 매우 작으면 오래된 프레임이 즉시 제거되어야 한다."""
        controller = QoSController(window_seconds=0.001)

        _record_frames_at_fps(controller, 30.0, 60)

        # 윈도우가 매우 작으므로 최근 프레임만 남음
        # FPS 계산은 남은 프레임 기반
        controller.adjust()  # 에러 없이 동작해야 함

    def test_연속_adjust_호출(self) -> None:
        """adjust()를 연속 호출해도 안정적이어야 한다."""
        controller = QoSController(window_seconds=1.0)
        _record_frames_at_fps(controller, 25.0, 30)

        results = [controller.adjust() for _ in range(10)]

        # 첫 번째만 강등, 나머지는 히스테리시스로 유지
        assert results[0] == QoSLevel.HIGH
        for r in results[1:]:
            assert r == QoSLevel.HIGH
