"""CUDA-GL Interop — 제로카피 텍스처 전송.

CUDA에서 생성된 프레임 데이터를 CPU 경유 없이 OpenGL 텍스처로 직접 전송한다.
PBO(Pixel Buffer Object)를 CUDA 그래픽스 리소스로 등록하고,
매핑/복사/언매핑 사이클을 통해 GPU 메모리 내에서 직접 데이터를 전달한다.

CUDA-GL Interop 미지원 환경에서는 CPU 폴백(numpy → glTexSubImage2D)을 사용한다.

데이터 플로우 (제로카피):
    CUDA 배열 → cudaGraphicsMapResources → PBO 매핑 →
    cudaMemcpy(device-to-device) → cudaGraphicsUnmapResources →
    glBindBuffer(PBO) → glTexSubImage2D → OpenGL 텍스처

데이터 플로우 (CPU 폴백):
    numpy 배열 → glTexSubImage2D → OpenGL 텍스처

사용법:
    interop = CudaGLInterop(1920, 1080)
    interop.register_buffer(pbo_id)
    interop.copy_to_gl(cuda_array)
    interop.blit_to_texture(texture_id)
    interop.unregister()
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

# ---------------------------------------------------------------------------
# 조건부 임포트: CUDA 그래픽스 인터롭
# ---------------------------------------------------------------------------
try:
    import pycuda.driver as cuda
    import pycuda.gl as cuda_gl

    _HAS_CUDA_GL = True
except ImportError:
    cuda = None  # type: ignore[assignment]
    cuda_gl = None  # type: ignore[assignment]
    _HAS_CUDA_GL = False

# ---------------------------------------------------------------------------
# 조건부 임포트: OpenGL
# ---------------------------------------------------------------------------
try:
    from OpenGL import GL  # noqa: F401
    from OpenGL.GL import (
        GL_PIXEL_UNPACK_BUFFER,
        GL_RGBA,
        GL_STREAM_DRAW,
        GL_TEXTURE_2D,
        GL_UNSIGNED_BYTE,
        GL_WRITE_ONLY,
        glBindBuffer,
        glBindTexture,
        glBufferData,
        glDeleteBuffers,
        glGenBuffers,
        glTexSubImage2D,
        glUnmapBuffer,
    )

    _HAS_OPENGL = True
except ImportError:
    # OpenGL 미설치 환경에서 모듈 레벨 이름을 스텁으로 정의
    # (테스트에서 patch 가능하도록)
    GL_PIXEL_UNPACK_BUFFER = 0x88EC  # type: ignore[assignment]
    GL_RGBA = 0x1908  # type: ignore[assignment]
    GL_STREAM_DRAW = 0x88E0  # type: ignore[assignment]
    GL_TEXTURE_2D = 0x0DE1  # type: ignore[assignment]
    GL_UNSIGNED_BYTE = 0x1401  # type: ignore[assignment]
    GL_WRITE_ONLY = 0x88B9  # type: ignore[assignment]
    glBindBuffer = None  # type: ignore[assignment]  # noqa: N816
    glBindTexture = None  # type: ignore[assignment]  # noqa: N816
    glBufferData = None  # type: ignore[assignment]  # noqa: N816
    glDeleteBuffers = None  # type: ignore[assignment]  # noqa: N816
    glGenBuffers = None  # type: ignore[assignment]  # noqa: N816
    glTexSubImage2D = None  # type: ignore[assignment]  # noqa: N816
    glUnmapBuffer = None  # type: ignore[assignment]  # noqa: N816
    _HAS_OPENGL = False

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# PBO 당 채널 수 (RGBA)
_CHANNELS = 4

# 바이트 당 채널 크기 (uint8)
_BYTES_PER_CHANNEL = 1


class CudaGLInterop:
    """CUDA-GL Interop을 통한 제로카피 프레임 전송.

    CUDA에서 렌더링하거나 처리한 프레임 데이터를 CPU 메모리를 거치지 않고
    OpenGL PBO → 텍스처로 직접 전송한다.

    CUDA-GL 미지원 환경에서는 자동으로 CPU 폴백 경로를 사용한다.

    Attributes:
        width: 프레임 너비 (픽셀)
        height: 프레임 높이 (픽셀)
    """

    def __init__(self, width: int, height: int) -> None:
        """CudaGLInterop을 초기화한다.

        Args:
            width: 프레임 너비 (픽셀)
            height: 프레임 높이 (픽셀)

        Raises:
            ValueError: 너비 또는 높이가 0 이하인 경우
        """
        if width <= 0 or height <= 0:
            msg = f"프레임 크기는 양수여야 한다: {width}x{height}"
            raise ValueError(msg)

        self._width = width
        self._height = height
        self._buffer_size = width * height * _CHANNELS * _BYTES_PER_CHANNEL

        # OpenGL PBO ID
        self._pbo_id: int | None = None
        # CUDA 그래픽스 리소스 핸들
        self._cuda_resource: object | None = None
        # PBO 등록 여부
        self._registered = False
        # 전송 카운터
        self._transfer_count = 0

        logger.info(
            "CudaGLInterop 생성: %dx%d, CUDA-GL=%s",
            width,
            height,
            _HAS_CUDA_GL,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register_buffer(self, gl_buffer_id: int) -> None:
        """OpenGL PBO를 CUDA 그래픽스 리소스로 등록한다.

        이미 등록된 리소스가 있으면 먼저 해제한 후 재등록한다.

        Args:
            gl_buffer_id: OpenGL PBO(Pixel Buffer Object) ID
        """
        # 기존 등록이 있으면 해제
        if self._registered:
            logger.info("기존 CUDA 리소스 해제 후 재등록")
            self._unregister_resource()

        self._pbo_id = gl_buffer_id

        if _HAS_CUDA_GL:
            self._cuda_resource = cuda_gl.RegisteredBuffer(
                int(gl_buffer_id),
            )
            self._registered = True
            logger.info("PBO %d → CUDA 리소스 등록 완료", gl_buffer_id)
        else:
            # CPU 폴백 모드에서는 PBO ID만 저장
            self._registered = True
            logger.info("PBO %d 등록 (CPU 폴백 모드)", gl_buffer_id)

    def copy_to_gl(self, cuda_array: object) -> None:
        """CUDA 배열을 PBO로 복사한다 (제로카피 또는 CPU 폴백).

        제로카피 모드:
            cudaGraphicsMapResources → cudaMemcpy → cudaGraphicsUnmapResources

        CPU 폴백 모드:
            numpy 배열을 PBO에 직접 기록

        Args:
            cuda_array: CUDA 디바이스 배열 또는 numpy 배열

        Raises:
            RuntimeError: PBO가 등록되지 않은 상태에서 호출한 경우
        """
        if not self._registered:
            msg = "PBO가 등록되지 않은 상태에서 copy_to_gl 호출 불가"
            raise RuntimeError(msg)

        if _HAS_CUDA_GL and self._cuda_resource is not None:
            self._copy_zero_copy(cuda_array)
        else:
            self._copy_cpu_fallback(cuda_array)

        self._transfer_count += 1

    def blit_to_texture(self, texture_id: int) -> None:
        """PBO 데이터를 OpenGL 텍스처로 전송한다.

        glBindBuffer(PBO) → glTexSubImage2D로 PBO 내용을 텍스처에 복사한다.

        Args:
            texture_id: 대상 OpenGL 텍스처 ID
        """
        if not _HAS_OPENGL:
            logger.debug("OpenGL 미설치 — blit_to_texture 건너뜀")
            return

        if self._pbo_id is None:
            logger.warning("PBO가 없어 텍스처 업데이트 불가")
            return

        # PBO 바인딩 → 텍스처 업데이트
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, self._pbo_id)
        glBindTexture(GL_TEXTURE_2D, texture_id)

        # PBO에서 텍스처로 DMA 전송 (offset=None → PBO 시작점)
        glTexSubImage2D(
            GL_TEXTURE_2D,
            0,  # mipmap 레벨
            0,  # x 오프셋
            0,  # y 오프셋
            self._width,
            self._height,
            GL_RGBA,
            GL_UNSIGNED_BYTE,
            None,  # PBO 바인딩 시 None = PBO 오프셋 0
        )

        # PBO 언바인딩
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, 0)
        glBindTexture(GL_TEXTURE_2D, 0)

    def unregister(self) -> None:
        """CUDA 그래픽스 리소스 등록을 해제하고 PBO를 삭제한다.

        여러 번 호출해도 안전하다 (멱등성).
        """
        self._unregister_resource()

        # PBO 삭제
        if _HAS_OPENGL and self._pbo_id is not None:
            try:
                glDeleteBuffers(1, [self._pbo_id])
                logger.info("PBO %d 삭제 완료", self._pbo_id)
            except Exception:
                logger.debug("PBO 삭제 실패 (이미 삭제됨)", exc_info=True)

        self._pbo_id = None
        self._registered = False

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_available(self) -> bool:
        """CUDA-GL Interop 사용 가능 여부.

        pycuda.gl 모듈이 임포트 가능하면 True.
        """
        return _HAS_CUDA_GL

    @property
    def width(self) -> int:
        """프레임 너비 (픽셀)."""
        return self._width

    @property
    def height(self) -> int:
        """프레임 높이 (픽셀)."""
        return self._height

    @property
    def buffer_size(self) -> int:
        """PBO 버퍼 크기 (바이트)."""
        return self._buffer_size

    @property
    def is_registered(self) -> bool:
        """PBO CUDA 등록 여부."""
        return self._registered

    @property
    def pbo_id(self) -> int | None:
        """현재 등록된 PBO ID (없으면 None)."""
        return self._pbo_id

    @property
    def transfer_count(self) -> int:
        """copy_to_gl 호출 횟수."""
        return self._transfer_count

    # ------------------------------------------------------------------
    # 클래스 메서드
    # ------------------------------------------------------------------

    @staticmethod
    def create_pbo(width: int, height: int) -> int:
        """OpenGL PBO를 생성한다.

        Args:
            width: 프레임 너비
            height: 프레임 높이

        Returns:
            생성된 PBO의 OpenGL ID

        Raises:
            RuntimeError: OpenGL이 사용 불가능한 경우
        """
        if not _HAS_OPENGL:
            msg = "OpenGL 미설치 — PBO 생성 불가"
            raise RuntimeError(msg)

        buffer_size = width * height * _CHANNELS * _BYTES_PER_CHANNEL
        pbo_id = glGenBuffers(1)
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, pbo_id)
        glBufferData(GL_PIXEL_UNPACK_BUFFER, buffer_size, None, GL_STREAM_DRAW)
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, 0)

        logger.info("PBO 생성 완료: ID=%d, 크기=%d 바이트", pbo_id, buffer_size)
        return int(pbo_id)

    # ------------------------------------------------------------------
    # Private: 제로카피 경로
    # ------------------------------------------------------------------

    def _copy_zero_copy(self, cuda_array: object) -> None:
        """CUDA 제로카피 경로로 PBO에 복사한다.

        1. cudaGraphicsMapResources: PBO를 CUDA에 매핑
        2. cudaMemcpy: CUDA 배열 → 매핑된 PBO (device-to-device)
        3. cudaGraphicsUnmapResources: PBO 매핑 해제 → OpenGL 사용 가능
        """
        mapping = self._cuda_resource.map()
        try:
            # 매핑된 디바이스 포인터 획득
            dev_ptr, buf_size = mapping.device_ptr_and_size()
            mapped_size = int(buf_size)

            if mapped_size < self._buffer_size:
                msg = (
                    "매핑된 PBO 버퍼 크기가 부족합니다: "
                    f"mapped={mapped_size}, expected={self._buffer_size}"
                )
                raise RuntimeError(msg)

            copy_size = min(mapped_size, self._buffer_size)

            # CUDA 배열 → PBO 디바이스 메모리 복사
            cuda.memcpy_dtod(dev_ptr, int(cuda_array), copy_size)
        finally:
            # 반드시 언매핑 (OpenGL에서 접근하려면 언매핑 필수)
            mapping.unmap()

        logger.debug("제로카피 전송 완료: %d 바이트", copy_size)

    # ------------------------------------------------------------------
    # Private: CPU 폴백 경로
    # ------------------------------------------------------------------

    def _copy_cpu_fallback(self, cuda_array: object) -> None:
        """CPU 경유 폴백으로 PBO/텍스처에 데이터를 기록한다.

        CUDA-GL Interop 미지원 시 numpy 배열을 glBufferData로 업로드한다.

        Args:
            cuda_array: numpy 배열 [H, W, 3] 또는 [H, W, 4] uint8
        """
        if not _HAS_OPENGL:
            logger.debug("OpenGL 미설치 — CPU 폴백도 불가")
            return

        if self._pbo_id is None:
            return

        # numpy 배열로 변환 (torch 텐서 등은 np.asarray로 변환)
        frame = cuda_array if isinstance(cuda_array, np.ndarray) else np.asarray(cuda_array)

        # RGB → RGBA 변환 (3채널 → 4채널)
        if frame.ndim == 3 and frame.shape[2] == 3:
            alpha = np.full(
                (frame.shape[0], frame.shape[1], 1),
                255,
                dtype=np.uint8,
            )
            frame = np.concatenate([frame, alpha], axis=2)

        # PBO에 데이터 업로드
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, self._pbo_id)
        glBufferData(
            GL_PIXEL_UNPACK_BUFFER,
            frame.nbytes,
            frame.tobytes(),
            GL_STREAM_DRAW,
        )
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, 0)

        logger.debug("CPU 폴백 전송 완료: %d 바이트", frame.nbytes)

    # ------------------------------------------------------------------
    # Private: 리소스 관리
    # ------------------------------------------------------------------

    def _unregister_resource(self) -> None:
        """CUDA 그래픽스 리소스를 해제한다 (내부용)."""
        if self._cuda_resource is not None:
            try:
                self._cuda_resource.unregister()
                logger.info("CUDA 그래픽스 리소스 해제 완료")
            except Exception:
                logger.debug("CUDA 리소스 해제 실패", exc_info=True)
            self._cuda_resource = None
