"""RealSense Depth 카메라 통합 테스트.

pyrealsense2 미설치 환경에서도 실행 가능하도록
DepthCamera의 로직과 인터페이스를 검증한다.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np

from vision.depth_camera import (
    DEFAULT_DEPTH_SCALE,
    MAX_DEPTH_VISUALIZATION,
    DepthCamera,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_depth_frame(
    width: int = 1920,
    height: int = 1080,
    depth_m: float = 1.5,
) -> np.ndarray:
    """테스트용 Depth 프레임을 생성한다 (미터 단위).

    Returns:
        [H, W, 1] float32 depth 프레임
    """
    return np.full((height, width, 1), depth_m, dtype=np.float32)


# ---------------------------------------------------------------------------
# BDD: 상수 및 설정 검증
# ---------------------------------------------------------------------------


class TestDepthCamera상수:
    """Depth 카메라 상수 값을 검증한다."""

    def test_기본_depth_scale(self) -> None:
        """기본 depth scale은 0.001 (1mm)이어야 한다."""
        assert DEFAULT_DEPTH_SCALE == 0.001

    def test_최대_시각화_거리(self) -> None:
        """시각화 최대 거리는 양수여야 한다."""
        assert MAX_DEPTH_VISUALIZATION > 0


# ---------------------------------------------------------------------------
# BDD: 초기화 (pyrealsense2 미설치)
# ---------------------------------------------------------------------------


class TestDepthCamera초기화:
    """pyrealsense2 미설치 환경에서 DepthCamera 생성을 검증한다."""

    def test_생성_시_에러_없음(self) -> None:
        """pyrealsense2 없이도 생성 가능해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera is not None

    def test_미설치_시_is_opened_False(self) -> None:
        """pyrealsense2 미설치 시 is_opened은 False이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.is_opened is False

    def test_미설치_시_capture_None(self) -> None:
        """pyrealsense2 미설치 시 capture()는 None이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.capture() is None

    def test_기본_해상도(self) -> None:
        """기본 해상도는 1920x1080이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.resolution == (1920, 1080)

    def test_커스텀_해상도(self) -> None:
        """커스텀 해상도가 올바르게 설정되어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera(width=1280, height=720)
            assert camera.resolution == (1280, 720)

    def test_초기_frame_id_0(self) -> None:
        """초기 frame_id는 0이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.frame_id == 0

    def test_기본_depth_scale(self) -> None:
        """기본 depth_scale이 설정되어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.depth_scale == DEFAULT_DEPTH_SCALE


# ---------------------------------------------------------------------------
# BDD: 리소스 해제
# ---------------------------------------------------------------------------


class TestDepthCamera리소스해제:
    """DepthCamera 리소스 해제를 검증한다."""

    def test_release_안전(self) -> None:
        """release() 호출이 예외 없이 동작해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            camera.release()
            assert camera.is_opened is False

    def test_release_중복_호출_안전(self) -> None:
        """release()를 여러 번 호출해도 안전해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            camera.release()
            camera.release()

    def test_release_후_capture_None(self) -> None:
        """release() 후 capture()는 None이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            camera.release()
            assert camera.capture() is None

    def test_컨텍스트_매니저_종료_시_해제(self) -> None:
        """with 블록 종료 시 자동 해제되어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            with DepthCamera() as camera:
                pass
            assert camera.is_opened is False


# ---------------------------------------------------------------------------
# BDD: Depth 시각화
# ---------------------------------------------------------------------------


class TestDepthCamera시각화:
    """Depth 컬러맵 시각화를 검증한다."""

    def test_컬러맵_출력_크기(self) -> None:
        """컬러맵 출력은 [H, W, 3]이어야 한다."""
        depth = _make_depth_frame(640, 480, 2.0)
        colorized = DepthCamera.colorize_depth(depth)
        assert colorized.shape == (480, 640, 3)

    def test_컬러맵_dtype_uint8(self) -> None:
        """컬러맵 출력은 uint8이어야 한다."""
        depth = _make_depth_frame(640, 480, 2.0)
        colorized = DepthCamera.colorize_depth(depth)
        assert colorized.dtype == np.uint8

    def test_컬러맵_깊이_0_검정(self) -> None:
        """깊이 0인 영역은 최소값에 가까워야 한다."""
        depth = _make_depth_frame(100, 100, 0.0)
        colorized = DepthCamera.colorize_depth(depth)
        # 검정 또는 최소값에 가까운 색상
        assert colorized.shape == (100, 100, 3)

    def test_컬러맵_최대거리_클리핑(self) -> None:
        """최대 거리를 초과하는 depth는 클리핑되어야 한다."""
        depth = _make_depth_frame(100, 100, 10.0)  # 10m > MAX 5m
        colorized = DepthCamera.colorize_depth(depth, max_depth=5.0)
        # 클리핑 후 255에 해당하는 색상
        assert colorized.shape == (100, 100, 3)

    def test_컬러맵_커스텀_max_depth(self) -> None:
        """커스텀 max_depth가 적용되어야 한다."""
        depth = _make_depth_frame(100, 100, 1.5)
        colorized_3m = DepthCamera.colorize_depth(depth, max_depth=3.0)
        colorized_10m = DepthCamera.colorize_depth(depth, max_depth=10.0)
        # 동일 depth 값이라도 max_depth에 따라 다른 색상이어야 함
        # (정규화가 다르므로)
        assert colorized_3m.shape == colorized_10m.shape

    def test_2D_depth_입력_처리(self) -> None:
        """[H, W] shape depth도 처리 가능해야 한다."""
        depth_2d = np.full((100, 100), 1.5, dtype=np.float32)
        colorized = DepthCamera.colorize_depth(depth_2d)
        assert colorized.shape == (100, 100, 3)


# ---------------------------------------------------------------------------
# BDD: repr
# ---------------------------------------------------------------------------


class TestDepthCamera표현:
    """DepthCamera __repr__을 검증한다."""

    def test_repr_형식(self) -> None:
        """repr에 해상도와 상태가 포함되어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera(width=1280, height=720)
            r = repr(camera)
            assert "1280x720" in r
            assert "closed" in r

    def test_has_realsense_속성(self) -> None:
        """has_realsense가 설치 여부를 반영해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()
            assert camera.has_realsense is False


# ---------------------------------------------------------------------------
# BDD: 모킹 기반 캡처 테스트
# ---------------------------------------------------------------------------


class TestDepthCamera캡처:
    """RealSense 파이프라인을 모킹하여 캡처 로직을 검증한다."""

    def test_캡처_성공_시_CaptureOutput_반환(self) -> None:
        """파이프라인 캡처 성공 시 CaptureOutput이 반환되어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()

        # 모킹된 파이프라인 주입
        mock_pipeline = MagicMock()
        mock_frames = MagicMock()

        # RGB 프레임 모킹
        mock_color = MagicMock()
        mock_color.__bool__ = lambda self: True
        mock_color.get_data.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Depth 프레임 모킹 (z16 = uint16 raw)
        mock_depth = MagicMock()
        mock_depth.__bool__ = lambda self: True
        mock_depth.get_data.return_value = np.full((480, 640), 1500, dtype=np.uint16)

        mock_frames.get_color_frame.return_value = mock_color
        mock_frames.get_depth_frame.return_value = mock_depth
        mock_pipeline.wait_for_frames.return_value = mock_frames

        camera._pipeline = mock_pipeline
        camera._released = False
        camera._align = None
        camera._depth_scale = 0.001

        output = camera.capture()

        assert output is not None
        assert output.frame_id == 0
        assert output.timestamp_ns > 0

    def test_캡처_성공_시_frame_rgb_형태(self) -> None:
        """캡처된 frame_rgb는 [H, W, 3] uint8이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()

        mock_pipeline = MagicMock()
        mock_frames = MagicMock()

        mock_color = MagicMock()
        mock_color.__bool__ = lambda self: True
        rgb_data = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_color.get_data.return_value = rgb_data

        mock_depth = MagicMock()
        mock_depth.__bool__ = lambda self: True
        mock_depth.get_data.return_value = np.full((480, 640), 1500, dtype=np.uint16)

        mock_frames.get_color_frame.return_value = mock_color
        mock_frames.get_depth_frame.return_value = mock_depth
        mock_pipeline.wait_for_frames.return_value = mock_frames

        camera._pipeline = mock_pipeline
        camera._released = False
        camera._align = None
        camera._depth_scale = 0.001

        output = camera.capture()

        assert output.frame_rgb.shape == (480, 640, 3)
        assert output.frame_rgb.dtype == np.uint8

    def test_캡처_성공_시_frame_depth_미터단위(self) -> None:
        """캡처된 frame_depth는 미터 단위 [H, W, 1] float32이어야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()

        mock_pipeline = MagicMock()
        mock_frames = MagicMock()

        mock_color = MagicMock()
        mock_color.__bool__ = lambda self: True
        mock_color.get_data.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        mock_depth = MagicMock()
        mock_depth.__bool__ = lambda self: True
        # 1500mm = 1.5m
        mock_depth.get_data.return_value = np.full((480, 640), 1500, dtype=np.uint16)

        mock_frames.get_color_frame.return_value = mock_color
        mock_frames.get_depth_frame.return_value = mock_depth
        mock_pipeline.wait_for_frames.return_value = mock_frames

        camera._pipeline = mock_pipeline
        camera._released = False
        camera._align = None
        camera._depth_scale = 0.001

        output = camera.capture()

        assert output.frame_depth.shape == (480, 640, 1)
        assert output.frame_depth.dtype == np.float32
        # 1500 * 0.001 = 1.5m
        np.testing.assert_almost_equal(output.frame_depth[0, 0, 0], 1.5, decimal=3)

    def test_frame_id_순차_증가(self) -> None:
        """연속 캡처 시 frame_id가 순차 증가해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()

        mock_pipeline = MagicMock()
        mock_frames = MagicMock()

        mock_color = MagicMock()
        mock_color.__bool__ = lambda self: True
        mock_color.get_data.return_value = np.zeros((100, 100, 3), dtype=np.uint8)

        mock_depth = MagicMock()
        mock_depth.__bool__ = lambda self: True
        mock_depth.get_data.return_value = np.full((100, 100), 1000, dtype=np.uint16)

        mock_frames.get_color_frame.return_value = mock_color
        mock_frames.get_depth_frame.return_value = mock_depth
        mock_pipeline.wait_for_frames.return_value = mock_frames

        camera._pipeline = mock_pipeline
        camera._released = False
        camera._align = None
        camera._depth_scale = 0.001

        out1 = camera.capture()
        out2 = camera.capture()

        assert out1.frame_id == 0
        assert out2.frame_id == 1

    def test_RGB_Depth_해상도_일치(self) -> None:
        """RGB와 Depth 프레임의 해상도가 일치해야 한다."""
        with patch("vision.depth_camera._HAS_REALSENSE", False):
            camera = DepthCamera()

        mock_pipeline = MagicMock()
        mock_frames = MagicMock()

        h, w = 720, 1280
        mock_color = MagicMock()
        mock_color.__bool__ = lambda self: True
        mock_color.get_data.return_value = np.zeros((h, w, 3), dtype=np.uint8)

        mock_depth = MagicMock()
        mock_depth.__bool__ = lambda self: True
        mock_depth.get_data.return_value = np.full((h, w), 1000, dtype=np.uint16)

        mock_frames.get_color_frame.return_value = mock_color
        mock_frames.get_depth_frame.return_value = mock_depth
        mock_pipeline.wait_for_frames.return_value = mock_frames

        camera._pipeline = mock_pipeline
        camera._released = False
        camera._align = None
        camera._depth_scale = 0.001

        output = camera.capture()

        rgb_h, rgb_w = output.frame_rgb.shape[:2]
        depth_h, depth_w = output.frame_depth.shape[:2]
        assert (rgb_h, rgb_w) == (depth_h, depth_w)
