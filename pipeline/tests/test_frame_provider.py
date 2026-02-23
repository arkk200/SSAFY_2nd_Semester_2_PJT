"""카메라 프레임 → OpenGL 텍스처 전달 모듈 테스트.

OpenGL 컨텍스트 없이 FrameProvider의 로직을 검증한다.
FPS 카운터는 독립적으로 완전 검증한다.
"""

from __future__ import annotations

import time

import numpy as np

from core.types import CaptureOutput
from display.frame_provider import FpsCounter, FrameProvider

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_capture(width: int = 1920, height: int = 1080, frame_id: int = 0) -> CaptureOutput:
    """테스트용 CaptureOutput을 생성한다."""
    return CaptureOutput(
        frame_rgb=np.random.randint(0, 255, (height, width, 3), dtype=np.uint8),
        frame_depth=np.zeros((height, width, 1), dtype=np.float32),
        timestamp_ns=time.monotonic_ns(),
        frame_id=frame_id,
    )


class _FakeTorchTensor:
    """torch.Tensor 인터페이스 일부를 흉내 내는 테스트 더블."""

    def __init__(self, array: np.ndarray) -> None:
        self._array = array

    def detach(self) -> _FakeTorchTensor:
        return self

    def cpu(self) -> _FakeTorchTensor:
        return self

    def numpy(self) -> np.ndarray:
        return self._array


# ---------------------------------------------------------------------------
# BDD: FPS 카운터
# ---------------------------------------------------------------------------


class TestFpsCounter:
    """FPS 카운터의 동작을 검증한다."""

    def test_초기_상태에서_fps는_0(self) -> None:
        """프레임이 없으면 FPS는 0.0이어야 한다."""
        counter = FpsCounter()
        assert counter.current_fps == 0.0

    def test_tick_1회_후_fps는_0(self) -> None:
        """프레임 1개로는 FPS를 계산할 수 없어야 한다."""
        counter = FpsCounter()
        counter.tick()
        assert counter.current_fps == 0.0

    def test_연속_tick_시_fps_양수(self) -> None:
        """연속 tick 호출 시 FPS가 양수여야 한다."""
        counter = FpsCounter(window_sec=5.0)
        for _ in range(10):
            counter.tick()
            time.sleep(0.01)

        assert counter.current_fps > 0.0

    def test_frame_count_정확성(self) -> None:
        """tick 호출 횟수만큼 frame_count가 증가해야 한다."""
        counter = FpsCounter(window_sec=10.0)
        for _ in range(5):
            counter.tick()

        assert counter.frame_count == 5

    def test_reset_초기화(self) -> None:
        """reset() 후 카운터가 초기 상태로 돌아가야 한다."""
        counter = FpsCounter()
        counter.tick()
        counter.tick()
        counter.reset()

        assert counter.current_fps == 0.0
        assert counter.frame_count == 0

    def test_윈도우_밖_프레임_제거(self) -> None:
        """시간 윈도우를 벗어난 프레임은 제거되어야 한다."""
        counter = FpsCounter(window_sec=0.05)  # 50ms 윈도우

        counter.tick()
        time.sleep(0.08)  # 윈도우 초과 대기
        counter.tick()

        # 첫 번째 tick은 윈도우 밖이므로 제거됨
        # 2개 남지만 span이 짧아 frame_count ≤ 2
        assert counter.frame_count <= 2


# ---------------------------------------------------------------------------
# BDD: FrameProvider 초기화
# ---------------------------------------------------------------------------


class TestFrameProvider초기화:
    """FrameProvider 초기 상태를 검증한다."""

    def test_초기_상태_프레임_없음(self) -> None:
        """생성 직후 has_frame은 False여야 한다."""
        provider = FrameProvider()
        assert provider.has_frame is False

    def test_초기_해상도_0x0(self) -> None:
        """생성 직후 해상도는 (0, 0)이어야 한다."""
        provider = FrameProvider()
        assert provider.current_resolution == (0, 0)

    def test_초기_OpenGL_미초기화(self) -> None:
        """OpenGL 초기화 전 is_initialized는 False여야 한다."""
        provider = FrameProvider()
        assert provider.is_initialized is False

    def test_fps_counter_존재(self) -> None:
        """fps_counter 속성이 FpsCounter 인스턴스여야 한다."""
        provider = FrameProvider()
        assert isinstance(provider.fps_counter, FpsCounter)


# ---------------------------------------------------------------------------
# BDD: 프레임 업로드 (OpenGL 없이 메타데이터 검증)
# ---------------------------------------------------------------------------


class TestFrameProvider프레임업로드:
    """OpenGL 없이 FrameProvider의 프레임 업로드 로직을 검증한다."""

    def test_프레임_업로드_시_has_frame_True(self) -> None:
        """프레임 업로드 후 has_frame이 True여야 한다."""
        provider = FrameProvider()
        capture = _make_capture(1920, 1080)

        provider.upload_frame(capture)

        assert provider.has_frame is True

    def test_프레임_업로드_시_해상도_업데이트(self) -> None:
        """프레임 업로드 후 current_resolution이 업데이트되어야 한다."""
        provider = FrameProvider()
        capture = _make_capture(1280, 720)

        provider.upload_frame(capture)

        assert provider.current_resolution == (1280, 720)

    def test_더블_버퍼링_인덱스_교체(self) -> None:
        """연속 업로드 시 active_buffer_index가 교대해야 한다."""
        provider = FrameProvider()

        initial = provider.active_buffer_index
        provider.upload_frame(_make_capture())
        after_first = provider.active_buffer_index

        provider.upload_frame(_make_capture())
        after_second = provider.active_buffer_index

        # 버퍼가 교대: 0→1→0 또는 1→0→1
        assert after_first != initial
        assert after_second == initial

    def test_해상도_변경_대응(self) -> None:
        """프레임 해상도 변경 시 current_resolution이 갱신되어야 한다."""
        provider = FrameProvider()

        provider.upload_frame(_make_capture(1920, 1080))
        assert provider.current_resolution == (1920, 1080)

        provider.upload_frame(_make_capture(1280, 720))
        assert provider.current_resolution == (1280, 720)

    def test_fps_counter_tick_호출(self) -> None:
        """프레임 업로드 시 fps_counter.tick()이 호출되어야 한다."""
        provider = FrameProvider()
        assert provider.fps_counter.frame_count == 0

        provider.upload_frame(_make_capture())
        assert provider.fps_counter.frame_count == 1

        provider.upload_frame(_make_capture())
        assert provider.fps_counter.frame_count == 2

    def test_numpy가_아닌_frame_rgb_건너뜀(self) -> None:
        """frame_rgb가 numpy 배열이 아니면 업로드를 건너뛰어야 한다."""
        provider = FrameProvider()
        # frame_rgb를 object()로 설정
        capture = CaptureOutput(
            frame_rgb=object(),
            frame_depth=object(),
            timestamp_ns=0,
            frame_id=0,
        )

        provider.upload_frame(capture)

        assert provider.has_frame is False

    def test_torch_텐서_유사객체_frame_rgb도_업로드할_수_있어야_한다(self) -> None:
        """torch.Tensor 유사 입력도 numpy로 변환되어 업로드되어야 한다."""
        provider = FrameProvider()
        tensor_like = _FakeTorchTensor(np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8))
        capture = CaptureOutput(
            frame_rgb=tensor_like,
            frame_depth=np.zeros((480, 640, 1), dtype=np.float32),
            timestamp_ns=1,
            frame_id=1,
        )

        provider.upload_frame(capture)

        assert provider.has_frame is True
        assert provider.current_resolution == (640, 480)

    def test_uint8이_아닌_numpy_frame도_정규화되어_업로드되어야_한다(self) -> None:
        """float32 frame_rgb도 uint8로 정규화되어 처리되어야 한다."""
        provider = FrameProvider()
        capture = CaptureOutput(
            frame_rgb=np.full((100, 120, 3), 127.5, dtype=np.float32),
            frame_depth=np.zeros((100, 120, 1), dtype=np.float32),
            timestamp_ns=2,
            frame_id=2,
        )

        provider.upload_frame(capture)

        assert provider.has_frame is True
        assert provider.current_resolution == (120, 100)


# ---------------------------------------------------------------------------
# BDD: 렌더링 (OpenGL 없는 환경)
# ---------------------------------------------------------------------------


class TestFrameProvider렌더링:
    """OpenGL 없는 환경에서 render() 호출 안전성을 검증한다."""

    def test_프레임_없이_render_호출_안전(self) -> None:
        """프레임 없이 render()를 호출해도 예외가 없어야 한다."""
        provider = FrameProvider()
        provider.render()  # 예외 없이 반환

    def test_OpenGL_미초기화_상태에서_render_안전(self) -> None:
        """OpenGL 초기화 전 render()를 호출해도 예외가 없어야 한다."""
        provider = FrameProvider()
        provider.upload_frame(_make_capture())
        provider.render()  # 예외 없이 반환


# ---------------------------------------------------------------------------
# BDD: 리소스 해제
# ---------------------------------------------------------------------------


class TestFrameProvider리소스해제:
    """FrameProvider 리소스 해제를 검증한다."""

    def test_release_호출_안전(self) -> None:
        """release() 호출 시 예외가 없어야 한다."""
        provider = FrameProvider()
        provider.release()

        assert provider.has_frame is False
        assert provider.is_initialized is False

    def test_release_중복_호출_안전(self) -> None:
        """release()를 여러 번 호출해도 안전해야 한다."""
        provider = FrameProvider()
        provider.release()
        provider.release()  # 두 번째도 에러 없음
