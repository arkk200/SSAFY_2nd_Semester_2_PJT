"""메인 파이프라인 프레임 루프 테스트 (DATA-025).

E2E 프레임 루프의 각 시나리오를 mock 기반으로 검증한다.
실제 카메라/GPU 없이 모든 모듈을 mock으로 대체하여 테스트한다.

BDD 시나리오:
    - 파이프라인 시작 및 중지
    - 단일 프레임 처리 (frame_step)
    - 카메라 캡처 실패 시 프레임 스킵
    - 비전 트래커 실패 시 빈 결과로 계속 진행
    - 인물 미검출 시 핏 계산 스킵
    - 물리 엔진 비활성화
    - 합성기 비활성화
    - FPS 측정
    - 메인 루프 실행 및 중지
    - 의존성 주입으로 모듈 교체
    - 이벤트 발행
"""

from __future__ import annotations

import threading
import time
from unittest.mock import MagicMock

import numpy as np

from core.pipeline import Pipeline
from core.types import FrameMetrics, PipelineConfig

# ---------------------------------------------------------------------------
# 테스트 헬퍼: Mock 팩토리
# ---------------------------------------------------------------------------


def _make_capture_output(frame_id: int = 0) -> MagicMock:
    """가짜 CaptureOutput을 생성한다."""
    capture = MagicMock()
    capture.frame_rgb = np.zeros((1080, 1920, 3), dtype=np.uint8)
    capture.frame_depth = np.zeros((1080, 1920, 1), dtype=np.float32)
    capture.timestamp_ns = time.monotonic_ns()
    capture.frame_id = frame_id
    return capture


def _make_vision_output(confidence: float = 0.9) -> MagicMock:
    """가짜 VisionOutput을 생성한다."""
    vision = MagicMock()
    vision.confidence = confidence
    vision.keypoints_2d = np.zeros((17, 3), dtype=np.float32)
    vision.bbox = np.array([0, 0, 100, 100], dtype=np.float32)
    vision.segmentation = np.zeros((1080, 1920), dtype=np.uint8)
    return vision


def _make_body_state(person_detected: bool = True) -> MagicMock:
    """가짜 BodyState를 생성한다."""
    body = MagicMock()
    body.person_detected = person_detected
    body.measurements = {
        "chest_cm": 95.0,
        "shoulder_cm": 43.0,
        "waist_cm": 82.0,
        "sleeve_cm": 58.0,
    }
    body.motion_amplitude = 0.1
    body.joint_positions = np.zeros((17, 3), dtype=np.float32)
    body.joint_velocities = np.zeros((17, 3), dtype=np.float32)
    return body


def _make_fit_result() -> MagicMock:
    """가짜 FitResult를 생성한다."""
    fit = MagicMock()
    fit.fit_scores = {"chest": 0.5, "shoulder": 0.5, "waist": 0.5, "sleeve": 0.5}
    fit.fit_classes = {
        "chest": "regular",
        "shoulder": "regular",
        "waist": "regular",
        "sleeve": "regular",
    }
    fit.overall_class = "regular"
    fit.confidence = 0.9
    fit.recommendation = "M"
    return fit


def _make_default_garment_measurements() -> dict[str, float]:
    """테스트용 의류 치수 컨텍스트를 생성한다."""
    return {
        "chest_cm": 100.0,
        "shoulder_cm": 45.0,
        "waist_cm": 86.0,
        "sleeve_cm": 60.0,
    }


def _make_default_material_properties() -> dict[str, float]:
    """테스트용 재질 파라미터 컨텍스트를 생성한다."""
    return {
        "stretch_warp": 0.04,
        "stretch_weft": 0.05,
        "bending_stiffness": 0.02,
        "shear_coeff": 0.03,
    }


# 센티널 객체: "기본 캡처 출력 사용"을 의미 (None과 구분)
_USE_DEFAULT_CAPTURE = object()


def _make_mock_modules(
    capture_return: object = _USE_DEFAULT_CAPTURE,
    vision_confidence: float = 0.9,
    person_detected: bool = True,
) -> dict:
    """모든 파이프라인 모듈의 mock을 생성한다.

    Args:
        capture_return: camera.capture() 반환값.
            _USE_DEFAULT_CAPTURE이면 기본 CaptureOutput 사용.
            None을 전달하면 카메라 캡처 실패(None 반환)를 시뮬레이션.
        vision_confidence: VisionOutput confidence 값
        person_detected: BodyState person_detected 값

    Returns:
        생성자에 전달할 키워드 인자 딕셔너리
    """
    camera = MagicMock()
    if capture_return is _USE_DEFAULT_CAPTURE:
        camera.capture.return_value = _make_capture_output()
    else:
        camera.capture.return_value = capture_return

    tracker = MagicMock()
    tracker.infer.return_value = _make_vision_output(vision_confidence)

    body_estimator = MagicMock()
    body_estimator.update.return_value = _make_body_state(person_detected)

    fit_engine = MagicMock()
    fit_engine.compute.return_value = _make_fit_result()

    physics_engine = MagicMock()
    physics_engine.step.return_value = np.zeros((100, 3), dtype=np.float32)

    compositor = MagicMock()
    compositor.composite.return_value = np.zeros((1080, 1920, 3), dtype=np.uint8)

    display = MagicMock()

    event_publisher = MagicMock()

    return {
        "camera": camera,
        "tracker": tracker,
        "body_estimator": body_estimator,
        "fit_engine": fit_engine,
        "physics_engine": physics_engine,
        "compositor": compositor,
        "display": display,
        "event_publisher": event_publisher,
        "session_id": "session-test-001",
        "garment_id": "garment-test-001",
        "selected_size": "M",
        "garment_measurements": _make_default_garment_measurements(),
        "material_properties": _make_default_material_properties(),
    }


# ---------------------------------------------------------------------------
# BDD: 파이프라인 시작 및 중지
# ---------------------------------------------------------------------------


class TestPipeline시작중지:
    """파이프라인 시작/중지 생명주기를 검증한다."""

    def test_초기상태는_중지(self) -> None:
        """파이프라인 생성 직후 is_running은 False이어야 한다."""
        pipeline = Pipeline()

        assert pipeline.is_running is False

    def test_start_호출_시_running_True(self) -> None:
        """start() 호출 후 is_running이 True이어야 한다."""
        pipeline = Pipeline()

        pipeline.start()

        assert pipeline.is_running is True

    def test_stop_호출_시_running_False(self) -> None:
        """stop() 호출 후 is_running이 False이어야 한다."""
        pipeline = Pipeline()
        pipeline.start()

        pipeline.stop()

        assert pipeline.is_running is False

    def test_기본_config가_설정됨(self) -> None:
        """config 미지정 시 기본 PipelineConfig가 사용되어야 한다."""
        pipeline = Pipeline()

        assert pipeline.config.target_fps == 30.0
        assert pipeline.config.enable_physics is True
        assert pipeline.config.enable_compositor is True

    def test_커스텀_config_전달(self) -> None:
        """커스텀 PipelineConfig가 올바르게 설정되어야 한다."""
        config = PipelineConfig(target_fps=60.0, enable_physics=False)
        pipeline = Pipeline(config=config)

        assert pipeline.config.target_fps == 60.0
        assert pipeline.config.enable_physics is False


# ---------------------------------------------------------------------------
# BDD: 단일 프레임 처리 (frame_step)
# ---------------------------------------------------------------------------


class TestPipeline단일프레임:
    """frame_step()으로 단일 프레임을 처리하는 동작을 검증한다."""

    def test_정상_프레임_처리_시_FrameMetrics_반환(self) -> None:
        """모든 모듈이 정상이면 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert isinstance(result, FrameMetrics)

    def test_frame_id가_0_이상(self) -> None:
        """반환된 FrameMetrics의 frame_id가 0 이상이어야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.frame_id >= 0

    def test_total_ms가_0보다_큼(self) -> None:
        """반환된 FrameMetrics의 total_ms가 0보다 커야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.total_ms > 0

    def test_person_detected가_True(self) -> None:
        """인물 검출 시 person_detected가 True이어야 한다."""
        mocks = _make_mock_modules(vision_confidence=0.9)
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.person_detected is True

    def test_frame_id가_순차_증가(self) -> None:
        """frame_step() 호출마다 frame_id가 1씩 증가해야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        r1 = pipeline.frame_step()
        r2 = pipeline.frame_step()
        r3 = pipeline.frame_step()

        assert r1 is not None and r2 is not None and r3 is not None
        assert r1.frame_id == 0
        assert r2.frame_id == 1
        assert r3.frame_id == 2

    def test_frame_count_증가(self) -> None:
        """frame_step() 호출마다 frame_count가 증가해야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        assert pipeline.frame_count == 0
        pipeline.frame_step()
        assert pipeline.frame_count == 1
        pipeline.frame_step()
        assert pipeline.frame_count == 2

    def test_모든_모듈_호출_순서(self) -> None:
        """frame_step()이 전체 파이프라인 순서대로 호출해야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["camera"].capture.assert_called_once()
        mocks["tracker"].infer.assert_called_once()
        mocks["body_estimator"].update.assert_called_once()
        mocks["fit_engine"].compute.assert_called_once()
        mocks["physics_engine"].step.assert_called_once()
        mocks["compositor"].composite.assert_called_once()
        mocks["display"].update_frame.assert_called_once()
        mocks["event_publisher"].publish_sync.assert_called_once()

    def test_합성_성공_시_합성_프레임이_디스플레이에_전달(self) -> None:
        """합성 결과가 있으면 display.update_frame()에 해당 프레임이 전달되어야 한다."""
        mocks = _make_mock_modules()
        capture = _make_capture_output()
        raw_frame = np.full((1080, 1920, 3), 10, dtype=np.uint8)
        composited_frame = np.full((1080, 1920, 3), 240, dtype=np.uint8)
        capture.frame_rgb = raw_frame
        mocks["camera"].capture.return_value = capture
        mocks["compositor"].composite.return_value = composited_frame
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["display"].update_frame.assert_called_once()
        displayed_frame = mocks["display"].update_frame.call_args.args[0]
        assert displayed_frame is composited_frame

    def test_합성_실패_시_원본_프레임으로_디스플레이_폴백(self) -> None:
        """합성 결과가 None이면 원본 카메라 프레임을 표시해야 한다."""
        mocks = _make_mock_modules()
        capture = _make_capture_output()
        raw_frame = np.full((1080, 1920, 3), 30, dtype=np.uint8)
        capture.frame_rgb = raw_frame
        mocks["camera"].capture.return_value = capture
        mocks["compositor"].composite.return_value = None
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["display"].update_frame.assert_called_once()
        displayed_frame = mocks["display"].update_frame.call_args.args[0]
        assert displayed_frame is raw_frame

    def test_fit_engine_호출_시_핏_컨텍스트를_포함해야_한다(self) -> None:
        """핏 계산 호출에 body/garment/material/motion 인자가 정확히 전달되어야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        fit_call = mocks["fit_engine"].compute.call_args.kwargs
        assert fit_call["body"] == {
            "chest_cm": 95.0,
            "shoulder_cm": 43.0,
            "waist_cm": 82.0,
            "sleeve_cm": 58.0,
        }
        assert fit_call["garment"] == _make_default_garment_measurements()
        assert fit_call["material"] == _make_default_material_properties()
        assert fit_call["motion"] == 0.1

    def test_fit_컨텍스트_누락_시_핏_계산을_건너뛰어야_한다(self) -> None:
        """의류/재질 컨텍스트가 없으면 fit_engine.compute()를 호출하지 않아야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)
        pipeline.update_fit_context(
            garment_measurements={},
            material_properties={},
        )

        pipeline.frame_step()

        mocks["fit_engine"].compute.assert_not_called()

    def test_이벤트_컨텍스트_누락_시_이벤트_발행을_건너뛰어야_한다(self) -> None:
        """session_id 또는 garment_id가 비어 있으면 publish_sync를 호출하지 않아야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)
        pipeline.update_fit_context(session_id="", garment_id="")

        pipeline.frame_step()

        mocks["event_publisher"].publish_sync.assert_not_called()


# ---------------------------------------------------------------------------
# BDD: 카메라 캡처 실패 시 프레임 스킵
# ---------------------------------------------------------------------------


class TestPipeline카메라실패:
    """카메라 캡처 실패 시 프레임 스킵을 검증한다."""

    def test_capture_None_반환_시_None(self) -> None:
        """camera.capture()가 None이면 frame_step()도 None을 반환해야 한다."""
        mocks = _make_mock_modules(capture_return=None)
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is None

    def test_capture_None_시_트래커_미호출(self) -> None:
        """camera.capture()가 None이면 tracker.infer()가 호출되지 않아야 한다."""
        mocks = _make_mock_modules(capture_return=None)
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["tracker"].infer.assert_not_called()

    def test_capture_예외_시_None(self) -> None:
        """camera.capture()에서 예외 발생 시 None을 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["camera"].capture.side_effect = RuntimeError("카메라 에러")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is None

    def test_카메라_모듈_미설정_시_None(self) -> None:
        """카메라 모듈이 None이면 frame_step()은 None을 반환해야 한다."""
        pipeline = Pipeline()

        result = pipeline.frame_step()

        assert result is None


# ---------------------------------------------------------------------------
# BDD: 비전 트래커 실패 시 빈 결과로 계속 진행
# ---------------------------------------------------------------------------


class TestPipeline비전실패:
    """비전 트래커 실패 시 빈 결과로 계속 진행하는 동작을 검증한다."""

    def test_트래커_예외_시_FrameMetrics_반환(self) -> None:
        """tracker.infer() 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["tracker"].infer.side_effect = RuntimeError("추론 실패")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert isinstance(result, FrameMetrics)

    def test_트래커_예외_시_person_detected_False(self) -> None:
        """tracker.infer() 예외 시 person_detected가 False이어야 한다."""
        mocks = _make_mock_modules()
        mocks["tracker"].infer.side_effect = RuntimeError("추론 실패")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.person_detected is False

    def test_트래커_None_시_비전_스킵(self) -> None:
        """tracker가 None이면 비전 스테이지를 스킵하고 계속 진행해야 한다."""
        mocks = _make_mock_modules()
        mocks["tracker"] = None
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.person_detected is False


# ---------------------------------------------------------------------------
# BDD: 인물 미검출 시 핏 계산 스킵
# ---------------------------------------------------------------------------


class TestPipeline인물미검출:
    """인물 미검출 시 핏 계산 스킵을 검증한다."""

    def test_confidence_0_시_person_detected_False(self) -> None:
        """VisionOutput confidence=0이면 person_detected가 False이어야 한다."""
        mocks = _make_mock_modules(vision_confidence=0.0)
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.person_detected is False

    def test_인물_미검출_시_이벤트_미발행(self) -> None:
        """인물 미검출 시 event_publisher.publish_sync가 호출되지 않아야 한다."""
        mocks = _make_mock_modules(vision_confidence=0.0, person_detected=False)
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["event_publisher"].publish_sync.assert_not_called()


# ---------------------------------------------------------------------------
# BDD: 물리 엔진 비활성화
# ---------------------------------------------------------------------------


class TestPipeline물리비활성화:
    """enable_physics=False 시 물리 엔진이 호출되지 않음을 검증한다."""

    def test_enable_physics_False_시_step_미호출(self) -> None:
        """enable_physics=False이면 physics_engine.step()이 호출되지 않아야 한다."""
        config = PipelineConfig(enable_physics=False)
        mocks = _make_mock_modules()
        pipeline = Pipeline(config=config, **mocks)

        pipeline.frame_step()

        mocks["physics_engine"].step.assert_not_called()

    def test_enable_physics_False_시_physics_ms_0(self) -> None:
        """enable_physics=False이면 physics_ms가 0.0이어야 한다."""
        config = PipelineConfig(enable_physics=False)
        mocks = _make_mock_modules()
        pipeline = Pipeline(config=config, **mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.physics_ms == 0.0


# ---------------------------------------------------------------------------
# BDD: 합성기 비활성화
# ---------------------------------------------------------------------------


class TestPipeline합성비활성화:
    """enable_compositor=False 시 합성기가 호출되지 않음을 검증한다."""

    def test_enable_compositor_False_시_composite_미호출(self) -> None:
        """enable_compositor=False이면 compositor.composite()가 호출되지 않아야 한다."""
        config = PipelineConfig(enable_compositor=False)
        mocks = _make_mock_modules()
        pipeline = Pipeline(config=config, **mocks)

        pipeline.frame_step()

        mocks["compositor"].composite.assert_not_called()

    def test_enable_compositor_False_시_render_ms_0(self) -> None:
        """enable_compositor=False이면 render_ms가 0.0이어야 한다."""
        config = PipelineConfig(enable_compositor=False)
        mocks = _make_mock_modules()
        pipeline = Pipeline(config=config, **mocks)

        result = pipeline.frame_step()

        assert result is not None
        assert result.render_ms == 0.0


# ---------------------------------------------------------------------------
# BDD: FPS 측정
# ---------------------------------------------------------------------------


class TestPipelineFPS:
    """FPS 측정 기능을 검증한다."""

    def test_초기_fps_0(self) -> None:
        """프레임 처리 전 fps는 0.0이어야 한다."""
        pipeline = Pipeline()

        assert pipeline.fps == 0.0

    def test_1프레임_후_fps_0(self) -> None:
        """1프레임만 처리하면 fps는 0.0이어야 한다 (2개 이상 필요)."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        assert pipeline.fps == 0.0

    def test_3프레임_후_fps_양수(self) -> None:
        """3프레임 이상 처리하면 fps가 양수여야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        for _ in range(3):
            pipeline.frame_step()

        assert pipeline.fps > 0.0

    def test_fps가_합리적_범위(self) -> None:
        """mock 환경에서 fps가 합리적인 범위(0 < fps < 100000) 이어야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        for _ in range(5):
            pipeline.frame_step()

        fps = pipeline.fps
        assert 0 < fps < 100000, f"비정상 FPS: {fps}"


# ---------------------------------------------------------------------------
# BDD: 메인 루프 실행 및 중지
# ---------------------------------------------------------------------------


class TestPipeline메인루프:
    """run() 메인 루프의 실행과 중지를 검증한다."""

    def test_start_없이_run_호출_시_즉시_종료(self) -> None:
        """start() 없이 run()을 호출하면 즉시 종료되어야 한다."""
        mocks = _make_mock_modules()
        pipeline = Pipeline(**mocks)

        # run()은 _running=False이므로 즉시 반환되어야 함
        pipeline.run()

        assert pipeline.frame_count == 0

    def test_별도_스레드에서_루프_실행_후_중지(self) -> None:
        """별도 스레드에서 run()을 실행하고 stop()으로 중지할 수 있어야 한다."""
        mocks = _make_mock_modules()
        config = PipelineConfig(target_fps=1000.0)  # 빠른 루프
        pipeline = Pipeline(config=config, **mocks)

        pipeline.start()

        # 별도 스레드에서 메인 루프 실행
        thread = threading.Thread(target=pipeline.run, daemon=True)
        thread.start()

        # 약간 대기 후 중지
        time.sleep(0.05)
        pipeline.stop()
        thread.join(timeout=2.0)

        assert pipeline.is_running is False
        assert pipeline.frame_count >= 1, "최소 1프레임은 처리되어야 한다"


# ---------------------------------------------------------------------------
# BDD: 의존성 주입 (DI)
# ---------------------------------------------------------------------------


class TestPipelineDI:
    """의존성 주입으로 모듈을 교체할 수 있음을 검증한다."""

    def test_커스텀_카메라_주입(self) -> None:
        """주입된 커스텀 카메라의 capture()가 호출되어야 한다."""
        custom_camera = MagicMock()
        custom_camera.capture.return_value = _make_capture_output()

        pipeline = Pipeline(camera=custom_camera)
        pipeline.frame_step()

        custom_camera.capture.assert_called_once()

    def test_커스텀_트래커_주입(self) -> None:
        """주입된 커스텀 트래커의 infer()가 호출되어야 한다."""
        custom_tracker = MagicMock()
        custom_tracker.infer.return_value = _make_vision_output()

        mocks = _make_mock_modules()
        mocks["tracker"] = custom_tracker
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        custom_tracker.infer.assert_called_once()

    def test_모듈_부분_주입(self) -> None:
        """일부 모듈만 주입해도 정상 동작해야 한다."""
        camera = MagicMock()
        camera.capture.return_value = _make_capture_output()

        pipeline = Pipeline(camera=camera)

        result = pipeline.frame_step()

        # 트래커 없으므로 person_detected=False
        assert result is not None
        assert result.person_detected is False


# ---------------------------------------------------------------------------
# BDD: 이벤트 발행
# ---------------------------------------------------------------------------


class TestPipeline이벤트발행:
    """핏 결과 이벤트 발행을 검증한다."""

    def test_인물_검출_시_publish_sync_호출(self) -> None:
        """인물 검출 시 event_publisher.publish_sync가 호출되어야 한다."""
        mocks = _make_mock_modules(vision_confidence=0.9, person_detected=True)
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["event_publisher"].publish_sync.assert_called_once()
        publish_call = mocks["event_publisher"].publish_sync.call_args.kwargs
        assert publish_call["session_id"] == "session-test-001"
        assert publish_call["garment_id"] == "garment-test-001"
        assert publish_call["selected_size"] == "M"

    def test_인물_미검출_시_publish_sync_미호출(self) -> None:
        """인물 미검출 시 event_publisher.publish_sync가 호출되지 않아야 한다."""
        mocks = _make_mock_modules(vision_confidence=0.0, person_detected=False)
        pipeline = Pipeline(**mocks)

        pipeline.frame_step()

        mocks["event_publisher"].publish_sync.assert_not_called()

    def test_event_publisher_None이어도_에러_없음(self) -> None:
        """event_publisher가 None이어도 에러 없이 동작해야 한다."""
        mocks = _make_mock_modules()
        mocks["event_publisher"] = None
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_publish_sync_예외_시_파이프라인_계속(self) -> None:
        """publish_sync() 예외 시에도 파이프라인이 계속되어야 한다."""
        mocks = _make_mock_modules()
        mocks["event_publisher"].publish_sync.side_effect = RuntimeError("Redis 에러")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        # 예외가 발생해도 FrameMetrics는 반환됨
        assert result is not None


# ---------------------------------------------------------------------------
# BDD: 에러 격리 (개별 모듈 실패가 파이프라인을 중단시키지 않음)
# ---------------------------------------------------------------------------


class TestPipeline에러격리:
    """개별 모듈 실패 시 파이프라인이 계속 동작하는지 검증한다."""

    def test_body_estimator_예외_시_계속(self) -> None:
        """body_estimator 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["body_estimator"].update.side_effect = RuntimeError("추정 실패")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_fit_engine_예외_시_계속(self) -> None:
        """fit_engine.compute() 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["fit_engine"].compute.side_effect = RuntimeError("핏 계산 실패")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_physics_engine_예외_시_계속(self) -> None:
        """physics_engine.step() 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["physics_engine"].step.side_effect = RuntimeError("물리 에러")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_compositor_예외_시_계속(self) -> None:
        """compositor.composite() 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["compositor"].composite.side_effect = RuntimeError("합성 에러")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_display_예외_시_계속(self) -> None:
        """display.update_frame() 예외 시에도 FrameMetrics를 반환해야 한다."""
        mocks = _make_mock_modules()
        mocks["display"].update_frame.side_effect = RuntimeError("디스플레이 에러")
        pipeline = Pipeline(**mocks)

        result = pipeline.frame_step()

        assert result is not None

    def test_연속_프레임에서_에러_복구(self) -> None:
        """한 프레임 에러 후 다음 프레임이 정상 처리되어야 한다."""
        mocks = _make_mock_modules()
        # 첫 번째 프레임만 트래커 에러
        mocks["tracker"].infer.side_effect = [
            RuntimeError("일시적 에러"),
            _make_vision_output(0.9),
        ]
        pipeline = Pipeline(**mocks)

        r1 = pipeline.frame_step()
        r2 = pipeline.frame_step()

        assert r1 is not None
        assert r1.person_detected is False  # 첫 프레임: 비전 실패
        assert r2 is not None
        assert r2.person_detected is True  # 두 번째 프레임: 정상


# ---------------------------------------------------------------------------
# BDD: PipelineConfig 설정 검증
# ---------------------------------------------------------------------------


class TestPipelineConfig:
    """PipelineConfig 설정을 검증한다."""

    def test_기본값(self) -> None:
        """PipelineConfig 기본값이 올바르게 설정되어야 한다."""
        config = PipelineConfig()

        assert config.camera_id == 0
        assert config.det_model_path == ""
        assert config.pose_model_path == ""
        assert config.target_fps == 30.0
        assert config.enable_physics is True
        assert config.enable_compositor is True

    def test_커스텀_설정(self) -> None:
        """PipelineConfig 커스텀 값이 올바르게 설정되어야 한다."""
        config = PipelineConfig(
            camera_id=1,
            det_model_path="/models/det.engine",
            pose_model_path="/models/pose.engine",
            target_fps=60.0,
            enable_physics=False,
            enable_compositor=False,
        )

        assert config.camera_id == 1
        assert config.det_model_path == "/models/det.engine"
        assert config.pose_model_path == "/models/pose.engine"
        assert config.target_fps == 60.0
        assert config.enable_physics is False
        assert config.enable_compositor is False

    def test_frozen(self) -> None:
        """PipelineConfig는 frozen이므로 수정 불가해야 한다."""
        config = PipelineConfig()

        try:
            config.target_fps = 60.0  # type: ignore[misc]
            raise AssertionError("frozen dataclass 수정 시 에러 발생해야 한다")
        except AttributeError:
            pass


# ---------------------------------------------------------------------------
# BDD: FrameMetrics 검증
# ---------------------------------------------------------------------------


class TestFrameMetrics:
    """FrameMetrics 데이터클래스를 검증한다."""

    def test_생성(self) -> None:
        """FrameMetrics를 정상적으로 생성할 수 있어야 한다."""
        metrics = FrameMetrics(
            frame_id=0,
            total_ms=33.3,
            vision_ms=10.0,
            physics_ms=5.0,
            render_ms=8.0,
            person_detected=True,
        )

        assert metrics.frame_id == 0
        assert metrics.total_ms == 33.3
        assert metrics.vision_ms == 10.0
        assert metrics.physics_ms == 5.0
        assert metrics.render_ms == 8.0
        assert metrics.person_detected is True

    def test_frozen(self) -> None:
        """FrameMetrics는 frozen이므로 수정 불가해야 한다."""
        metrics = FrameMetrics(
            frame_id=0,
            total_ms=33.3,
            vision_ms=10.0,
            physics_ms=5.0,
            render_ms=8.0,
            person_detected=True,
        )

        try:
            metrics.frame_id = 1  # type: ignore[misc]
            raise AssertionError("frozen dataclass 수정 시 에러 발생해야 한다")
        except AttributeError:
            pass
