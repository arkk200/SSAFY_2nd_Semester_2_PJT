"""실시간 피팅 파이프라인 메인 루프 (DATA-025).

카메라 캡처부터 디스플레이까지 E2E 프레임 루프를 관리한다.

데이터 흐름:
    Camera -> CaptureOutput -> VisionTracker -> VisionOutput
    -> BodyEstimator -> BodyState -> FitEngine -> FitResult
    -> WarpClothEngine -> PhysicsOutput -> Compositor -> frame
    -> Display.update_frame()
    -> EventPublisher.publish_sync(FitResult)

설계 원칙:
    - 각 모듈은 생성자 주입 (DI) 으로 교체 가능
    - 개별 모듈 실패 시 해당 프레임만 스킵 (파이프라인 중단 없음)
    - frame_step() 은 단위 테스트 가능한 최소 단위
    - FPS 측정은 collections.deque 기반 슬라이딩 윈도우

참조:
    - DATA-008 (카메라), DATA-009 (트래커), DATA-014 (바디 추정)
    - DATA-015 (핏 엔진), DATA-010 (물리), DATA-021 (합성)
    - DATA-024 (이벤트 발행)
"""

from __future__ import annotations

import time
from collections import deque
from typing import TYPE_CHECKING, Any

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import FrameMetrics, PipelineConfig
except ModuleNotFoundError:
    from pipeline.core.types import FrameMetrics, PipelineConfig

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# FPS 슬라이딩 윈도우 크기 (최근 N 프레임의 시간을 기반으로 FPS 계산)
_FPS_WINDOW_SIZE = 60

# 핏 계산에 필요한 최소 키
_REQUIRED_BODY_KEYS = ("chest_cm", "shoulder_cm", "waist_cm", "sleeve_cm")
_REQUIRED_MATERIAL_KEYS = ("stretch_warp", "stretch_weft")

# 이벤트 발행 기본 사이즈
_DEFAULT_SELECTED_SIZE = "M"


class Pipeline:
    """실시간 피팅 파이프라인 메인 루프.

    카메라에서 캡처한 프레임을 비전, 물리, 렌더링 파이프라인을 거쳐
    디스플레이에 표시하는 E2E 프레임 루프를 관리한다.

    모든 모듈은 생성자를 통해 주입되며, None인 모듈은 해당 스테이지를 건너뛴다.
    이를 통해 테스트 환경에서 mock 객체를 쉽게 주입할 수 있다.

    Attributes:
        config: 파이프라인 설정
    """

    def __init__(
        self,
        config: PipelineConfig | None = None,
        *,
        camera: Any = None,
        tracker: Any = None,
        body_estimator: Any = None,
        fit_engine: Any = None,
        physics_engine: Any = None,
        compositor: Any = None,
        display: Any = None,
        event_publisher: Any = None,
        session_id: str = "",
        garment_id: str = "",
        selected_size: str = _DEFAULT_SELECTED_SIZE,
        garment_measurements: dict[str, float] | None = None,
        material_properties: dict[str, float] | None = None,
    ) -> None:
        """파이프라인을 초기화한다.

        Args:
            config: 파이프라인 설정. None이면 기본값 사용
            camera: 카메라 모듈 (capture() 메서드 필요)
            tracker: 비전 트래커 (infer(capture) 메서드 필요)
            body_estimator: 바디 추정기 (update(vision, depth) 메서드 필요)
            fit_engine: 핏 엔진 (compute() 정적 메서드 필요)
            physics_engine: 물리 엔진 (step() 메서드 필요)
            compositor: 합성기 (composite() 메서드 필요)
            display: 디스플레이 (update_frame() 메서드 필요)
            event_publisher: 이벤트 발행자 (publish_sync() 메서드 필요)
            session_id: 현재 피팅 세션 ID
            garment_id: 현재 선택 의류 ID
            selected_size: 현재 선택 사이즈 라벨
            garment_measurements: 현재 의류 치수 컨텍스트
            material_properties: 현재 재질 파라미터 컨텍스트
        """
        self._config = config or PipelineConfig()
        self._camera = camera
        self._tracker = tracker
        self._body_estimator = body_estimator
        self._fit_engine = fit_engine
        self._physics_engine = physics_engine
        self._compositor = compositor
        self._display = display
        self._event_publisher = event_publisher

        # 런타임 핏/이벤트 컨텍스트
        self._session_id = session_id
        self._garment_id = garment_id
        self._selected_size = selected_size or _DEFAULT_SELECTED_SIZE
        self._garment_measurements = self._coerce_numeric_map(garment_measurements)
        self._material_properties = self._coerce_numeric_map(material_properties)

        # 실행 상태
        self._running = False
        self._frame_counter = 0

        # FPS 측정용 슬라이딩 윈도우 (프레임 타임스탬프 기록)
        self._frame_times: deque[float] = deque(maxlen=_FPS_WINDOW_SIZE)

        logger.info(
            "파이프라인 초기화 완료",
            target_fps=self._config.target_fps,
            enable_physics=self._config.enable_physics,
            enable_compositor=self._config.enable_compositor,
        )

    def start(self) -> None:
        """파이프라인을 시작한다.

        running 플래그를 True로 설정하여 run() 메인 루프가 동작하도록 한다.
        """
        self._running = True
        logger.info("파이프라인 시작")

    def stop(self) -> None:
        """파이프라인을 중지한다.

        running 플래그를 False로 설정하여 run() 메인 루프를 종료시킨다.
        """
        self._running = False
        logger.info("파이프라인 중지")

    def frame_step(self) -> FrameMetrics | None:
        """단일 프레임을 처리한다.

        E2E 프레임 루프의 핵심 메서드로, 테스트 가능한 최소 단위이다.
        각 스테이지를 순차적으로 실행하며, 개별 모듈 실패 시
        해당 프레임을 스킵하거나 빈 결과로 계속 진행한다.

        Returns:
            FrameMetrics: 프레임 처리 메트릭. 카메라 캡처 실패 시 None
        """
        frame_start = time.perf_counter()
        frame_id = self._frame_counter

        # ------------------------------------------------------------------
        # 1. 카메라 캡처
        # ------------------------------------------------------------------
        capture = self._safe_capture()
        if capture is None:
            return None

        # ------------------------------------------------------------------
        # 2. 비전 추정 (tracker + body_estimator)
        # ------------------------------------------------------------------
        vision_start = time.perf_counter()
        vision_output, person_detected = self._safe_vision(capture)
        vision_ms = (time.perf_counter() - vision_start) * 1000.0

        # ------------------------------------------------------------------
        # 3. 바디 추정
        # ------------------------------------------------------------------
        body_state = self._safe_body_estimation(vision_output, capture)

        # ------------------------------------------------------------------
        # 4. 핏 계산
        # ------------------------------------------------------------------
        fit_result = self._safe_fit_compute(body_state)

        # ------------------------------------------------------------------
        # 5. 물리 시뮬레이션
        # ------------------------------------------------------------------
        physics_start = time.perf_counter()
        if self._config.enable_physics and self._physics_engine is not None:
            self._safe_physics_step()
        physics_ms = (
            (time.perf_counter() - physics_start) * 1000.0
            if self._config.enable_physics
            else 0.0
        )

        # ------------------------------------------------------------------
        # 6. 합성
        # ------------------------------------------------------------------
        render_start = time.perf_counter()
        display_frame = getattr(capture, "frame_rgb", None)
        if self._config.enable_compositor and self._compositor is not None:
            composited_frame = self._safe_composite(capture, vision_output)
            if composited_frame is not None:
                display_frame = composited_frame
        render_ms = (
            (time.perf_counter() - render_start) * 1000.0
            if self._config.enable_compositor
            else 0.0
        )

        # ------------------------------------------------------------------
        # 7. 디스플레이 업데이트
        # ------------------------------------------------------------------
        self._safe_display_update(display_frame)

        # ------------------------------------------------------------------
        # 8. 이벤트 발행
        # ------------------------------------------------------------------
        if fit_result is not None and person_detected:
            self._safe_event_publish(fit_result)

        # ------------------------------------------------------------------
        # 메트릭 기록
        # ------------------------------------------------------------------
        total_ms = (time.perf_counter() - frame_start) * 1000.0
        self._frame_counter += 1

        # FPS 슬라이딩 윈도우에 타임스탬프 기록
        self._frame_times.append(time.perf_counter())

        metrics = FrameMetrics(
            frame_id=frame_id,
            total_ms=total_ms,
            vision_ms=vision_ms,
            physics_ms=physics_ms,
            render_ms=render_ms,
            person_detected=person_detected,
        )

        logger.debug(
            "프레임 처리 완료",
            frame_id=frame_id,
            total_ms=round(total_ms, 2),
            person_detected=person_detected,
        )

        return metrics

    def run(self) -> None:
        """메인 루프를 실행한다.

        start()로 시작된 파이프라인에서 running 플래그가 False가 될 때까지
        frame_step()을 반복 호출한다. target_fps에 맞춰 프레임 간격을 조절한다.
        """
        if not self._running:
            logger.warning("파이프라인이 시작되지 않았습니다. start()를 먼저 호출하세요.")
            return

        target_interval = 1.0 / self._config.target_fps if self._config.target_fps > 0 else 0.0

        logger.info("메인 루프 시작", target_fps=self._config.target_fps)

        while self._running:
            loop_start = time.perf_counter()

            self.frame_step()

            # 프레임 간격 조절 (target_fps 유지)
            elapsed = time.perf_counter() - loop_start
            sleep_time = target_interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        logger.info("메인 루프 종료", total_frames=self._frame_counter)

    @property
    def fps(self) -> float:
        """최근 FPS를 반환한다.

        슬라이딩 윈도우 내 프레임 수와 시간 차이를 기반으로 계산한다.
        프레임이 2개 미만이면 0.0을 반환한다.

        Returns:
            최근 FPS (초당 프레임 수)
        """
        if len(self._frame_times) < 2:
            return 0.0

        time_span = self._frame_times[-1] - self._frame_times[0]
        if time_span <= 0:
            return 0.0

        return (len(self._frame_times) - 1) / time_span

    @property
    def is_running(self) -> bool:
        """파이프라인 실행 중 여부를 반환한다."""
        return self._running

    @property
    def frame_count(self) -> int:
        """처리된 총 프레임 수를 반환한다."""
        return self._frame_counter

    @property
    def config(self) -> PipelineConfig:
        """파이프라인 설정을 반환한다."""
        return self._config

    def update_fit_context(
        self,
        *,
        session_id: str | None = None,
        garment_id: str | None = None,
        selected_size: str | None = None,
        garment_measurements: dict[str, float] | None = None,
        material_properties: dict[str, float] | None = None,
    ) -> None:
        """핏 계산 및 이벤트 발행에 사용할 런타임 컨텍스트를 갱신한다.

        Args:
            session_id: 세션 ID (None이면 기존값 유지)
            garment_id: 의류 ID (None이면 기존값 유지)
            selected_size: 선택 사이즈 (None이면 기존값 유지)
            garment_measurements: 의류 치수 컨텍스트
            material_properties: 재질 파라미터 컨텍스트
        """
        if session_id is not None:
            self._session_id = session_id
        if garment_id is not None:
            self._garment_id = garment_id
        if selected_size is not None:
            self._selected_size = selected_size or _DEFAULT_SELECTED_SIZE
        if garment_measurements is not None:
            self._garment_measurements = self._coerce_numeric_map(garment_measurements)
        if material_properties is not None:
            self._material_properties = self._coerce_numeric_map(material_properties)

    # ------------------------------------------------------------------
    # 안전한 모듈 호출 메서드 (개별 실패 시 파이프라인 계속)
    # ------------------------------------------------------------------

    def _safe_capture(self) -> Any:
        """카메라 캡처를 안전하게 수행한다.

        캡처 실패 시 None을 반환하고 로그를 남긴다.

        Returns:
            CaptureOutput 또는 None
        """
        if self._camera is None:
            logger.debug("카메라 모듈 미설정 — 프레임 스킵")
            return None

        try:
            capture = self._camera.capture()
            if capture is None:
                logger.debug("카메라 캡처 실패 — 프레임 스킵")
            return capture
        except Exception:
            logger.exception("카메라 캡처 중 예외 발생")
            return None

    def _safe_vision(self, capture: Any) -> tuple[Any, bool]:
        """비전 추정을 안전하게 수행한다.

        추적 실패 시 None과 person_detected=False를 반환한다.

        Args:
            capture: CaptureOutput

        Returns:
            (VisionOutput 또는 None, person_detected)
        """
        if self._tracker is None:
            return None, False

        try:
            vision_output = self._tracker.infer(capture)
            # confidence > 0 이면 인물 검출로 판정
            person_detected = (
                hasattr(vision_output, "confidence") and vision_output.confidence > 0.0
            )
            return vision_output, person_detected
        except Exception:
            logger.exception("비전 추정 중 예외 발생")
            return None, False

    def _safe_body_estimation(self, vision_output: Any, capture: Any) -> Any:
        """바디 추정을 안전하게 수행한다.

        Args:
            vision_output: VisionOutput 또는 None
            capture: CaptureOutput

        Returns:
            BodyState 또는 None
        """
        if self._body_estimator is None or vision_output is None:
            return None

        try:
            # depth 정보는 capture에서 추출
            depth = getattr(capture, "frame_depth", None)
            return self._body_estimator.update(vision_output, depth)
        except Exception:
            logger.exception("바디 추정 중 예외 발생")
            return None

    def _safe_fit_compute(self, body_state: Any) -> Any:
        """핏 계산을 안전하게 수행한다.

        Args:
            body_state: BodyState 또는 None

        Returns:
            FitResult 또는 None
        """
        if self._fit_engine is None or body_state is None:
            return None

        try:
            # 인물 미검출 시 핏 계산 스킵
            if hasattr(body_state, "person_detected") and not body_state.person_detected:
                return None

            # 신체 치수/의류 치수/재질 컨텍스트를 구성한다.
            measurements = self._coerce_numeric_map(getattr(body_state, "measurements", {}))
            garment_measurements = self._coerce_numeric_map(
                getattr(body_state, "garment_measurements", {})
            )
            material_properties = self._coerce_numeric_map(
                getattr(body_state, "material_properties", {})
            )

            if not self._has_required_keys(measurements, _REQUIRED_BODY_KEYS):
                logger.debug("신체 치수 컨텍스트 누락으로 핏 계산을 건너뜁니다.")
                return None

            if not self._has_required_keys(garment_measurements, _REQUIRED_BODY_KEYS):
                garment_measurements = self._garment_measurements
            if not self._has_required_keys(garment_measurements, _REQUIRED_BODY_KEYS):
                logger.debug("의류 치수 컨텍스트 누락으로 핏 계산을 건너뜁니다.")
                return None

            if not self._has_required_keys(material_properties, _REQUIRED_MATERIAL_KEYS):
                material_properties = self._material_properties
            if not self._has_required_keys(material_properties, _REQUIRED_MATERIAL_KEYS):
                logger.debug("재질 컨텍스트 누락으로 핏 계산을 건너뜁니다.")
                return None

            motion = getattr(body_state, "motion_amplitude", 0.0)

            return self._fit_engine.compute(
                body=measurements,
                garment=garment_measurements,
                material=material_properties,
                motion=motion,
            )
        except Exception:
            logger.exception("핏 계산 중 예외 발생")
            return None

    def _safe_physics_step(self) -> None:
        """물리 시뮬레이션 스텝을 안전하게 수행한다."""
        try:
            self._physics_engine.step()
        except Exception:
            logger.exception("물리 시뮬레이션 중 예외 발생")

    def _safe_composite(self, capture: Any, vision_output: Any) -> Any:
        """합성을 안전하게 수행한다.

        Args:
            capture: CaptureOutput (배경 프레임)
            vision_output: VisionOutput (키포인트)

        Returns:
            합성 결과 프레임 또는 None
        """
        try:
            background = getattr(capture, "frame_rgb", None)
            if background is None:
                return None

            keypoints = None
            if vision_output is not None:
                keypoints = getattr(vision_output, "keypoints_2d", None)

            return self._compositor.composite(
                background=background,
                keypoints=keypoints,
            )
        except Exception:
            logger.exception("합성 중 예외 발생")
            return None

    def _safe_display_update(self, frame_or_capture: Any) -> None:
        """디스플레이를 안전하게 업데이트한다.

        Args:
            frame_or_capture: 표시할 프레임 또는 CaptureOutput
        """
        if self._display is None:
            return

        try:
            # 기존 CaptureOutput 입력과 신규 직접 프레임 입력을 모두 지원한다.
            frame = getattr(frame_or_capture, "frame_rgb", frame_or_capture)
            if frame is not None and hasattr(self._display, "update_frame"):
                self._display.update_frame(frame)
        except Exception:
            logger.exception("디스플레이 업데이트 중 예외 발생")

    def _safe_event_publish(self, fit_result: Any) -> None:
        """이벤트를 안전하게 발행한다.

        Args:
            fit_result: FitResult
        """
        if self._event_publisher is None:
            return

        try:
            if not self._session_id or not self._garment_id:
                logger.debug("이벤트 컨텍스트 누락으로 발행을 건너뜁니다.")
                return

            self._event_publisher.publish_sync(
                fit_result=fit_result,
                session_id=self._session_id,
                garment_id=self._garment_id,
                selected_size=self._selected_size,
            )
        except Exception:
            logger.exception("이벤트 발행 중 예외 발생")

    @staticmethod
    def _coerce_numeric_map(values: Any) -> dict[str, float]:
        """dict 입력을 float 맵으로 정규화한다."""
        if not isinstance(values, dict):
            return {}

        numeric_map: dict[str, float] = {}
        for key, value in values.items():
            if (
                isinstance(key, str)
                and isinstance(value, (int, float))
                and not isinstance(value, bool)
            ):
                numeric_map[key] = float(value)
        return numeric_map

    @staticmethod
    def _has_required_keys(values: dict[str, float], required_keys: tuple[str, ...]) -> bool:
        """필수 키가 모두 존재하는지 확인한다."""
        return all(key in values for key in required_keys)
