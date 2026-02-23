"""카메라 프레임 → OpenGL 텍스처 전달 모듈.

Camera에서 획득한 RGB 프레임을 OpenGL 텍스처로 업로드하고,
풀스크린 쿼드로 렌더링하여 미러 디스플레이 배경을 구성한다.

더블 버퍼링으로 프레임 교체 시 깜빡임을 방지하고,
FPS 카운터로 실시간 성능을 모니터링한다.

DATA-027 (CUDA-GL Interop) 구현 시 CPU 경유 텍스처 업로드를
제로카피 방식으로 교체한다.

사용법:
    provider = FrameProvider()
    provider.upload_frame(capture_output)
    provider.render()  # GLWidget.paintGL() 내에서 호출
"""

from __future__ import annotations

import logging
import time
from collections import deque
from typing import TYPE_CHECKING

import numpy as np

try:
    from OpenGL import GL

    _HAS_OPENGL = True
except ImportError:
    _HAS_OPENGL = False

if TYPE_CHECKING:
    from core.types import CaptureOutput

logger = logging.getLogger(__name__)

# FPS 측정 윈도우 크기 (초)
_FPS_WINDOW_SEC = 1.0


class FpsCounter:
    """슬라이딩 윈도우 기반 FPS 카운터.

    최근 N초 동안의 프레임 수를 추적하여 실시간 FPS를 산출한다.

    Attributes:
        window_sec: FPS 측정 윈도우 크기 (초)
    """

    def __init__(self, window_sec: float = _FPS_WINDOW_SEC) -> None:
        """FPS 카운터를 초기화한다.

        Args:
            window_sec: FPS 계산에 사용할 시간 윈도우 (초)
        """
        self._window_sec = window_sec
        self._timestamps: deque[float] = deque()

    def tick(self) -> None:
        """프레임 타임스탬프를 기록한다."""
        now = time.monotonic()
        self._timestamps.append(now)
        # 윈도우 밖의 오래된 타임스탬프 제거
        cutoff = now - self._window_sec
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

    @property
    def current_fps(self) -> float:
        """현재 FPS를 반환한다.

        윈도우 내 프레임이 2개 미만이면 0.0을 반환한다.
        """
        if len(self._timestamps) < 2:
            return 0.0
        span = self._timestamps[-1] - self._timestamps[0]
        if span <= 0.0:
            return 0.0
        return (len(self._timestamps) - 1) / span

    @property
    def frame_count(self) -> int:
        """윈도우 내 프레임 수를 반환한다."""
        return len(self._timestamps)

    def reset(self) -> None:
        """카운터를 초기화한다."""
        self._timestamps.clear()


class FrameProvider:
    """카메라 프레임을 OpenGL 텍스처로 전달하는 모듈.

    CaptureOutput의 frame_rgb를 OpenGL 텍스처로 업로드하고,
    풀스크린 쿼드로 렌더링한다.

    더블 버퍼링으로 프레임 전환 시 아티팩트를 방지한다.

    Attributes:
        fps_counter: FPS 측정기
    """

    def __init__(self) -> None:
        """FrameProvider를 초기화한다."""
        self._texture_ids: list[int] = []  # 더블 버퍼링용 텍스처 2개
        self._active_buffer: int = 0  # 현재 활성 버퍼 인덱스 (0 또는 1)
        self._current_width: int = 0
        self._current_height: int = 0
        self._has_frame: bool = False
        self._initialized: bool = False
        self.fps_counter = FpsCounter()

        logger.info("FrameProvider 생성 완료")

    def initialize_gl(self) -> None:
        """OpenGL 텍스처를 초기화한다.

        GLWidget.initializeGL() 내에서 호출해야 한다.
        OpenGL 컨텍스트가 필요하다.
        """
        if not _HAS_OPENGL:
            logger.warning("OpenGL 미설치 — 텍스처 초기화 건너뜀")
            return

        # 더블 버퍼링용 텍스처 2개 생성
        self._texture_ids = [
            int(GL.glGenTextures(1)),
            int(GL.glGenTextures(1)),
        ]

        for tex_id in self._texture_ids:
            GL.glBindTexture(GL.GL_TEXTURE_2D, tex_id)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)

        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        self._initialized = True
        logger.info("FrameProvider OpenGL 텍스처 초기화 완료 (더블 버퍼링)")

    def upload_frame(self, capture: CaptureOutput) -> None:
        """CaptureOutput의 RGB 프레임을 OpenGL 텍스처로 업로드한다.

        백 버퍼에 업로드 후 프론트/백을 교체한다.

        Args:
            capture: Camera에서 획득한 캡처 결과
        """
        frame_rgb = self._to_numpy_frame(capture.frame_rgb)
        if frame_rgb is None:
            logger.debug("frame_rgb를 numpy 배열로 변환할 수 없어 업로드를 건너뜁니다")
            return

        h, w = frame_rgb.shape[:2]

        if not _HAS_OPENGL or not self._initialized:
            # OpenGL 없이도 메타데이터는 업데이트
            self._current_width = w
            self._current_height = h
            self._has_frame = True
            self._active_buffer = 1 - self._active_buffer
            self.fps_counter.tick()
            return

        # 백 버퍼 인덱스
        back = 1 - self._active_buffer
        tex_id = self._texture_ids[back]

        GL.glBindTexture(GL.GL_TEXTURE_2D, tex_id)

        if w != self._current_width or h != self._current_height:
            # 해상도 변경 시 텍스처 재생성
            GL.glTexImage2D(
                GL.GL_TEXTURE_2D,
                0,
                GL.GL_RGB8,
                w,
                h,
                0,
                GL.GL_RGB,
                GL.GL_UNSIGNED_BYTE,
                frame_rgb,
            )
            self._current_width = w
            self._current_height = h
            logger.debug("텍스처 재생성: %dx%d", w, h)
        else:
            # 동일 해상도 → 서브이미지 업데이트 (더 빠름)
            GL.glTexSubImage2D(
                GL.GL_TEXTURE_2D,
                0,
                0,
                0,
                w,
                h,
                GL.GL_RGB,
                GL.GL_UNSIGNED_BYTE,
                frame_rgb,
            )

        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

        # 프론트/백 교체
        self._active_buffer = back
        self._has_frame = True
        self.fps_counter.tick()

    @staticmethod
    def _to_numpy_frame(frame_rgb: object) -> np.ndarray | None:
        """입력 프레임을 OpenGL 업로드 가능한 numpy 배열로 정규화한다.

        지원 입력:
            - numpy.ndarray
            - torch.Tensor 유사 객체(detach/cpu/numpy 메서드 보유)
        """
        frame_array: np.ndarray

        if isinstance(frame_rgb, np.ndarray):
            frame_array = frame_rgb
        elif (
            hasattr(frame_rgb, "detach")
            and hasattr(frame_rgb, "cpu")
            and hasattr(frame_rgb, "numpy")
        ):
            try:
                tensor = frame_rgb.detach().cpu()
                frame_array = np.asarray(tensor.numpy())
            except Exception:
                logger.debug("텐서 프레임을 numpy로 변환하지 못했습니다", exc_info=True)
                return None
        else:
            return None

        if frame_array.ndim != 3 or frame_array.shape[2] != 3:
            logger.debug("frame_rgb shape이 [H, W, 3]이 아닙니다: %s", frame_array.shape)
            return None

        if frame_array.dtype != np.uint8:
            frame_array = np.clip(frame_array, 0, 255).astype(np.uint8)

        if not frame_array.flags.c_contiguous:
            frame_array = np.ascontiguousarray(frame_array)

        return frame_array

    def render(self) -> None:
        """현재 프론트 버퍼의 텍스처를 풀스크린 쿼드로 렌더링한다.

        프레임이 없으면 검은 화면을 유지한다.
        """
        if not _HAS_OPENGL or not self._initialized:
            return

        if not self._has_frame:
            return

        tex_id = self._texture_ids[self._active_buffer]

        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex_id)

        # 풀스크린 쿼드 (NDC 좌표계)
        GL.glBegin(GL.GL_QUADS)
        GL.glTexCoord2f(0.0, 1.0)
        GL.glVertex2f(-1.0, -1.0)
        GL.glTexCoord2f(1.0, 1.0)
        GL.glVertex2f(1.0, -1.0)
        GL.glTexCoord2f(1.0, 0.0)
        GL.glVertex2f(1.0, 1.0)
        GL.glTexCoord2f(0.0, 0.0)
        GL.glVertex2f(-1.0, 1.0)
        GL.glEnd()

        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        GL.glDisable(GL.GL_TEXTURE_2D)

    def release(self) -> None:
        """OpenGL 텍스처 리소스를 해제한다."""
        if _HAS_OPENGL and self._texture_ids:
            for tex_id in self._texture_ids:
                GL.glDeleteTextures(1, [tex_id])
            logger.info("FrameProvider 텍스처 리소스 해제")
        self._texture_ids.clear()
        self._has_frame = False
        self._initialized = False

    @property
    def has_frame(self) -> bool:
        """프레임이 업로드되었는지 확인한다."""
        return self._has_frame

    @property
    def current_resolution(self) -> tuple[int, int]:
        """현재 텍스처 해상도 (width, height)를 반환한다."""
        return (self._current_width, self._current_height)

    @property
    def active_buffer_index(self) -> int:
        """현재 활성 버퍼 인덱스를 반환한다."""
        return self._active_buffer

    @property
    def is_initialized(self) -> bool:
        """OpenGL 초기화 완료 여부를 반환한다."""
        return self._initialized
