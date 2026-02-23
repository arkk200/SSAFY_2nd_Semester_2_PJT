"""RealSense Depth 카메라 통합 모듈.

Intel RealSense D435i에서 RGB + Depth를 동시 캡처한다.
align_to_color로 depth를 RGB 좌표계에 정렬하여 CaptureOutput을 반환한다.

pyrealsense2 미설치 환경에서도 import 가능하도록 조건부 import를 사용한다.

사용법:
    camera = DepthCamera(width=1920, height=1080)
    output = camera.capture()
    if output is not None:
        process(output.frame_rgb, output.frame_depth)
    camera.release()

    # 컨텍스트 매니저:
    with DepthCamera() as camera:
        output = camera.capture()

    # Depth 시각화:
    colorized = DepthCamera.colorize_depth(output.frame_depth)
"""

from __future__ import annotations

import logging
import time

import numpy as np

from core.types import CaptureOutput

logger = logging.getLogger(__name__)

# RealSense SDK 조건부 import
try:
    import pyrealsense2 as rs

    _HAS_REALSENSE = True
except ImportError:
    _HAS_REALSENSE = False

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# Depth 스케일 기본값 (RealSense D435i: 0.001m = 1mm per unit)
DEFAULT_DEPTH_SCALE = 0.001

# Depth 시각화 최대 거리 (미터)
MAX_DEPTH_VISUALIZATION = 5.0

# 기본 해상도
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 30


# ---------------------------------------------------------------------------
# DepthCamera
# ---------------------------------------------------------------------------


class DepthCamera:
    """RealSense D435i RGB+Depth 동시 캡처 모듈.

    RealSense SDK를 사용하여 RGB와 Depth 프레임을 동시에 획득하고,
    align_to_color로 좌표계를 통일한다.

    pyrealsense2 미설치 시에도 생성은 가능하나 capture()는 None을 반환한다.
    """

    def __init__(
        self,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        fps: int = DEFAULT_FPS,
        enable_align: bool = True,
    ) -> None:
        """DepthCamera를 초기화한다.

        Args:
            width: 캡처 해상도 너비
            height: 캡처 해상도 높이
            fps: 프레임 레이트
            enable_align: RGB-Depth 정렬 활성화 여부
        """
        self._width = width
        self._height = height
        self._fps = fps
        self._enable_align = enable_align
        self._frame_id: int = 0
        self._released: bool = False
        self._depth_scale: float = DEFAULT_DEPTH_SCALE

        # RealSense 객체 (조건부)
        self._pipeline: object | None = None
        self._align: object | None = None
        self._profile: object | None = None

        self._open()

    def _open(self) -> None:
        """RealSense 파이프라인을 초기화한다."""
        if not _HAS_REALSENSE:
            logger.warning("pyrealsense2 미설치 — Depth 캡처 비활성화")
            return

        try:
            pipeline = rs.pipeline()
            config = rs.config()

            # RGB 스트림
            config.enable_stream(
                rs.stream.color,
                self._width,
                self._height,
                rs.format.rgb8,
                self._fps,
            )

            # Depth 스트림
            config.enable_stream(
                rs.stream.depth,
                self._width,
                self._height,
                rs.format.z16,
                self._fps,
            )

            # 파이프라인 시작
            profile = pipeline.start(config)

            # Depth 스케일 취득
            depth_sensor = profile.get_device().first_depth_sensor()
            self._depth_scale = depth_sensor.get_depth_scale()

            # RGB-Depth 정렬기
            if self._enable_align:
                self._align = rs.align(rs.stream.color)

            self._pipeline = pipeline
            self._profile = profile

            logger.info(
                "RealSense 초기화 완료: %dx%d @ %dfps, depth_scale=%.6f",
                self._width,
                self._height,
                self._fps,
                self._depth_scale,
            )

        except Exception as e:
            logger.error("RealSense 초기화 실패: %s", e)
            self._pipeline = None

    def capture(self) -> CaptureOutput | None:
        """RGB + Depth 프레임을 동시 캡처한다.

        RealSense 미연결 시 None을 반환한다 (예외 발생 없음).
        Depth는 미터 단위 float32로 변환한다.

        Returns:
            CaptureOutput: 캡처 성공 시 RGB+Depth 프레임 데이터
            None: 캡처 실패 시
        """
        if self._released or self._pipeline is None:
            return None

        try:
            frames = self._pipeline.wait_for_frames(timeout_ms=5000)

            # RGB-Depth 정렬
            if self._align is not None:
                frames = self._align.process(frames)

            color_frame = frames.get_color_frame()
            depth_frame = frames.get_depth_frame()

            if not color_frame or not depth_frame:
                logger.debug(
                    "프레임 획득 실패 (color=%s, depth=%s)",
                    bool(color_frame),
                    bool(depth_frame),
                )
                return None

            # RGB 프레임 (이미 RGB8 포맷)
            frame_rgb = np.asanyarray(color_frame.get_data())

            # Depth 프레임 (z16 → float32 미터)
            depth_raw = np.asanyarray(depth_frame.get_data())
            frame_depth = (depth_raw.astype(np.float32) * self._depth_scale)[:, :, np.newaxis]

            timestamp_ns = time.monotonic_ns()
            current_id = self._frame_id
            self._frame_id += 1

            return CaptureOutput(
                frame_rgb=frame_rgb,
                frame_depth=frame_depth,
                timestamp_ns=timestamp_ns,
                frame_id=current_id,
            )

        except Exception as e:
            logger.error("RealSense 캡처 오류: %s", e)
            return None

    def release(self) -> None:
        """RealSense 파이프라인을 정리한다."""
        if self._pipeline is not None:
            try:
                self._pipeline.stop()
                logger.info("RealSense 파이프라인 정리 완료")
            except Exception as e:
                logger.warning("RealSense 정리 중 오류: %s", e)
        self._pipeline = None
        self._align = None
        self._profile = None
        self._released = True

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def is_opened(self) -> bool:
        """RealSense가 열려 있는지 확인한다."""
        return self._pipeline is not None and not self._released

    @property
    def frame_id(self) -> int:
        """다음에 발급될 프레임 ID."""
        return self._frame_id

    @property
    def depth_scale(self) -> float:
        """Depth 스케일 (미터/단위)."""
        return self._depth_scale

    @property
    def has_realsense(self) -> bool:
        """pyrealsense2 설치 여부."""
        return _HAS_REALSENSE

    @property
    def resolution(self) -> tuple[int, int]:
        """설정된 해상도 (width, height)."""
        return (self._width, self._height)

    # ------------------------------------------------------------------
    # 유틸리티
    # ------------------------------------------------------------------

    @staticmethod
    def colorize_depth(
        frame_depth: np.ndarray,
        max_depth: float = MAX_DEPTH_VISUALIZATION,
    ) -> np.ndarray:
        """Depth 프레임을 시각화 가능한 컬러맵으로 변환한다.

        Args:
            frame_depth: [H, W, 1] float32 미터 단위 depth
            max_depth: 시각화 최대 거리 (미터)

        Returns:
            [H, W, 3] uint8 컬러맵 이미지
        """
        # [H, W, 1] → [H, W]
        if frame_depth.ndim == 3 and frame_depth.shape[2] == 1:
            depth_2d = frame_depth[:, :, 0]
        else:
            depth_2d = frame_depth

        # 0~max_depth → 0~255 정규화
        normalized = np.clip(depth_2d / max_depth, 0.0, 1.0)
        depth_uint8 = (normalized * 255).astype(np.uint8)

        # OpenCV 컬러맵 적용 시도
        try:
            import cv2

            colorized = cv2.applyColorMap(depth_uint8, cv2.COLORMAP_TURBO)
            # BGR → RGB
            colorized = cv2.cvtColor(colorized, cv2.COLOR_BGR2RGB)
            return colorized
        except ImportError:
            # cv2 미설치 시 그레이스케일 3채널로 반환
            return np.stack([depth_uint8, depth_uint8, depth_uint8], axis=2)

    # ------------------------------------------------------------------
    # 컨텍스트 매니저
    # ------------------------------------------------------------------

    def __enter__(self) -> DepthCamera:
        """컨텍스트 매니저 진입."""
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """컨텍스트 매니저 종료 시 리소스를 해제한다."""
        self.release()

    def __repr__(self) -> str:
        status = "opened" if self.is_opened else "closed"
        rs_status = "installed" if _HAS_REALSENSE else "not installed"
        return (
            f"DepthCamera({self._width}x{self._height}, "
            f"{status}, realsense={rs_status})"
        )
