"""카메라 캡처 모듈 테스트.

BDD 시나리오 기반 + 단위 테스트로 Camera 모듈의 동작을 검증한다.
실제 카메라 하드웨어 없이 cv2.VideoCapture를 목(mock)하여 테스트한다.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from core.types import CaptureOutput
from vision.camera import Camera

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_fake_frame(width: int = 1920, height: int = 1080) -> np.ndarray:
    """테스트용 BGR 프레임을 생성한다."""
    return np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)


def _create_mock_cap(
    *,
    is_opened: bool = True,
    read_success: bool = True,
    width: int = 1920,
    height: int = 1080,
) -> MagicMock:
    """목 VideoCapture 객체를 생성한다."""
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = is_opened

    if read_success:
        fake_frame = _make_fake_frame(width, height)
        mock_cap.read.return_value = (True, fake_frame)
    else:
        mock_cap.read.return_value = (False, None)

    def _get_prop(prop_id: int) -> float:
        if prop_id == 3:  # CAP_PROP_FRAME_WIDTH
            return float(width)
        if prop_id == 4:  # CAP_PROP_FRAME_HEIGHT
            return float(height)
        return 0.0

    mock_cap.get.side_effect = _get_prop
    return mock_cap


# ---------------------------------------------------------------------------
# BDD: RGB 프레임 캡처 성공
# ---------------------------------------------------------------------------


class TestCamera프레임캡처:
    """카메라 RGB 프레임 캡처 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_캡처_성공_시_CaptureOutput_반환(self, mock_vc_cls: MagicMock) -> None:
        """Given 카메라가 초기화된 상태
        When capture()를 호출하면
        Then CaptureOutput이 반환되어야 한다.
        """
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        result = camera.capture()

        assert result is not None
        assert isinstance(result, CaptureOutput)
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_rgb_형태는_HW3이어야_한다(self, mock_vc_cls: MagicMock) -> None:
        """frame_rgb의 형태는 [H, W, 3]이어야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(width=1920, height=1080)

        camera = Camera(device_id=0, width=1920, height=1080)
        result = camera.capture()

        assert result is not None
        frame = result.frame_rgb
        assert isinstance(frame, np.ndarray)
        assert frame.shape == (1080, 1920, 3)
        assert frame.dtype == np.uint8
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_rgb는_RGB_순서여야_한다(self, mock_vc_cls: MagicMock) -> None:
        """OpenCV BGR을 RGB로 변환하여 반환해야 한다."""
        # 순수 빨간색 BGR 프레임: (0, 0, 255)
        bgr_frame = np.zeros((100, 100, 3), dtype=np.uint8)
        bgr_frame[:, :, 2] = 255  # BGR에서 R 채널

        mock_cap = _create_mock_cap(width=100, height=100)
        mock_cap.read.return_value = (True, bgr_frame)
        mock_vc_cls.return_value = mock_cap

        camera = Camera(device_id=0, width=100, height=100)
        result = camera.capture()

        assert result is not None
        # RGB에서 R은 첫 번째 채널
        assert result.frame_rgb[0, 0, 0] == 255  # R
        assert result.frame_rgb[0, 0, 1] == 0  # G
        assert result.frame_rgb[0, 0, 2] == 0  # B
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_depth는_HW1_float32이어야_한다(self, mock_vc_cls: MagicMock) -> None:
        """frame_depth의 형태는 [H, W, 1] float32이어야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(width=640, height=480)

        camera = Camera(device_id=0, width=640, height=480)
        result = camera.capture()

        assert result is not None
        depth = result.frame_depth
        assert isinstance(depth, np.ndarray)
        assert depth.shape == (480, 640, 1)
        assert depth.dtype == np.float32
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_timestamp_ns는_양의_정수여야_한다(self, mock_vc_cls: MagicMock) -> None:
        """timestamp_ns는 양의 정수여야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        result = camera.capture()

        assert result is not None
        assert isinstance(result.timestamp_ns, int)
        assert result.timestamp_ns > 0
        camera.release()


# ---------------------------------------------------------------------------
# BDD: 프레임 ID 자동 증가
# ---------------------------------------------------------------------------


class TestCamera프레임ID:
    """프레임 ID 자동 증가 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_id는_0부터_시작한다(self, mock_vc_cls: MagicMock) -> None:
        """첫 번째 캡처의 frame_id는 0이어야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        result = camera.capture()

        assert result is not None
        assert result.frame_id == 0
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_id는_순차_증가한다(self, mock_vc_cls: MagicMock) -> None:
        """3회 연속 캡처 시 frame_id는 0, 1, 2로 증가해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        ids = []
        for _ in range(3):
            result = camera.capture()
            assert result is not None
            ids.append(result.frame_id)

        assert ids == [0, 1, 2]
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_캡처_실패_시_frame_id는_증가하지_않는다(self, mock_vc_cls: MagicMock) -> None:
        """캡처 실패 시에는 frame_id가 증가하지 않아야 한다."""
        mock_cap = _create_mock_cap()
        # 첫 번째: 성공, 두 번째: 실패, 세 번째: 성공
        success_frame = _make_fake_frame()
        mock_cap.read.side_effect = [
            (True, success_frame),
            (False, None),
            (True, success_frame),
        ]
        mock_vc_cls.return_value = mock_cap

        camera = Camera(device_id=0)

        first = camera.capture()
        assert first is not None
        assert first.frame_id == 0

        second = camera.capture()
        assert second is None

        third = camera.capture()
        assert third is not None
        assert third.frame_id == 1  # 실패 건너뛰고 1
        camera.release()


# ---------------------------------------------------------------------------
# BDD: 타임스탬프 단조 증가
# ---------------------------------------------------------------------------


class TestCamera타임스탬프:
    """타임스탬프 단조 증가 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_두_번째_타임스탬프는_첫_번째보다_크거나_같다(self, mock_vc_cls: MagicMock) -> None:
        """2회 연속 캡처 시 타임스탬프가 단조 증가해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        first = camera.capture()
        second = camera.capture()

        assert first is not None
        assert second is not None
        assert second.timestamp_ns >= first.timestamp_ns
        camera.release()


# ---------------------------------------------------------------------------
# BDD: 카메라 연결 실패
# ---------------------------------------------------------------------------


class TestCamera연결실패:
    """카메라 연결 실패 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_카메라_미연결_시_None_반환(self, mock_vc_cls: MagicMock) -> None:
        """카메라가 연결되지 않으면 capture()는 None을 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(is_opened=False)

        camera = Camera(device_id=99)
        result = camera.capture()

        assert result is None

    @patch("vision.camera.cv2.VideoCapture")
    def test_카메라_미연결_시_예외_없음(self, mock_vc_cls: MagicMock) -> None:
        """카메라가 연결되지 않아도 예외가 발생하지 않아야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(is_opened=False)

        # 예외 없이 정상 생성
        camera = Camera(device_id=99)
        assert camera.capture() is None

    @patch("vision.camera.cv2.VideoCapture")
    def test_프레임_읽기_실패_시_None_반환(self, mock_vc_cls: MagicMock) -> None:
        """프레임 읽기가 실패하면 None을 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(read_success=False)

        camera = Camera(device_id=0)
        result = camera.capture()

        assert result is None
        camera.release()


# ---------------------------------------------------------------------------
# BDD: 해상도 설정
# ---------------------------------------------------------------------------


class TestCamera해상도:
    """해상도 설정 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_지정_해상도로_캡처된다(self, mock_vc_cls: MagicMock) -> None:
        """1280x720으로 초기화하면 해당 해상도로 캡처해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap(width=1280, height=720)

        camera = Camera(device_id=0, width=1280, height=720)
        result = camera.capture()

        assert result is not None
        assert result.frame_rgb.shape == (720, 1280, 3)
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_해상도_설정이_VideoCapture에_전달된다(self, mock_vc_cls: MagicMock) -> None:
        """카메라 초기화 시 해상도 설정이 VideoCapture.set()으로 전달되어야 한다."""
        mock_cap = _create_mock_cap(width=1280, height=720)
        mock_vc_cls.return_value = mock_cap

        Camera(device_id=0, width=1280, height=720)

        # CAP_PROP_FRAME_WIDTH = 3, CAP_PROP_FRAME_HEIGHT = 4
        mock_cap.set.assert_any_call(3, 1280)
        mock_cap.set.assert_any_call(4, 720)


# ---------------------------------------------------------------------------
# BDD: 리소스 해제
# ---------------------------------------------------------------------------


class TestCamera리소스해제:
    """리소스 해제 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_release_호출_시_VideoCapture_해제(self, mock_vc_cls: MagicMock) -> None:
        """release() 호출 시 VideoCapture.release()가 호출되어야 한다."""
        mock_cap = _create_mock_cap()
        mock_vc_cls.return_value = mock_cap

        camera = Camera(device_id=0)
        camera.release()

        mock_cap.release.assert_called_once()

    @patch("vision.camera.cv2.VideoCapture")
    def test_release_후_capture는_None_반환(self, mock_vc_cls: MagicMock) -> None:
        """release() 후 capture()는 항상 None을 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        camera.release()
        result = camera.capture()

        assert result is None

    @patch("vision.camera.cv2.VideoCapture")
    def test_release_중복_호출_안전(self, mock_vc_cls: MagicMock) -> None:
        """release()를 여러 번 호출해도 안전해야 한다."""
        mock_cap = _create_mock_cap()
        mock_vc_cls.return_value = mock_cap

        camera = Camera(device_id=0)
        camera.release()
        camera.release()  # 두 번째 호출은 에러 없이 무시

        # release()는 한 번만 호출 (두 번째는 _cap이 None이므로 스킵)
        mock_cap.release.assert_called_once()


# ---------------------------------------------------------------------------
# BDD: 컨텍스트 매니저
# ---------------------------------------------------------------------------


class TestCamera컨텍스트매니저:
    """컨텍스트 매니저 시나리오를 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_with_블록_종료_시_자동_해제(self, mock_vc_cls: MagicMock) -> None:
        """with 블록 종료 시 리소스가 자동 해제되어야 한다."""
        mock_cap = _create_mock_cap()
        mock_vc_cls.return_value = mock_cap

        with Camera(device_id=0) as camera:
            result = camera.capture()
            assert result is not None

        mock_cap.release.assert_called_once()

    @patch("vision.camera.cv2.VideoCapture")
    def test_with_블록_내_예외_시에도_해제(self, mock_vc_cls: MagicMock) -> None:
        """with 블록 내에서 예외가 발생해도 리소스가 해제되어야 한다."""
        mock_cap = _create_mock_cap()
        mock_vc_cls.return_value = mock_cap

        with pytest.raises(ValueError, match="테스트"), Camera(device_id=0):
            raise ValueError("테스트 예외")

        mock_cap.release.assert_called_once()


# ---------------------------------------------------------------------------
# 추가 단위 테스트: 속성 및 표현
# ---------------------------------------------------------------------------


class TestCamera속성:
    """Camera 객체의 속성 접근을 검증한다."""

    @patch("vision.camera.cv2.VideoCapture")
    def test_is_opened_정상_카메라(self, mock_vc_cls: MagicMock) -> None:
        """정상 카메라는 is_opened가 True여야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        assert camera.is_opened is True
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_is_opened_해제_후(self, mock_vc_cls: MagicMock) -> None:
        """해제 후 is_opened는 False여야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        camera.release()
        assert camera.is_opened is False

    @patch("vision.camera.cv2.VideoCapture")
    def test_device_id_반환(self, mock_vc_cls: MagicMock) -> None:
        """device_id 속성이 초기화 값을 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=2)
        assert camera.device_id == 2
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_frame_id_속성은_다음_발급_ID를_반환(self, mock_vc_cls: MagicMock) -> None:
        """frame_id 속성은 다음에 발급될 ID를 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0)
        assert camera.frame_id == 0

        camera.capture()
        assert camera.frame_id == 1

        camera.capture()
        assert camera.frame_id == 2
        camera.release()

    @patch("vision.camera.cv2.VideoCapture")
    def test_repr_형식(self, mock_vc_cls: MagicMock) -> None:
        """__repr__이 유의미한 문자열을 반환해야 한다."""
        mock_vc_cls.return_value = _create_mock_cap()

        camera = Camera(device_id=0, width=1920, height=1080)
        repr_str = repr(camera)

        assert "Camera" in repr_str
        assert "device_id=0" in repr_str
        assert "1920x1080" in repr_str
        assert "opened" in repr_str

        camera.release()
        assert "closed" in repr(camera)
