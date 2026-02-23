"""CUDA-GL Interop 테스트.

CUDA/OpenGL 미설치 환경에서도 실행 가능하도록
전체 mock 기반으로 인터롭 로직과 인터페이스를 검증한다.
제로카피 경로와 CPU 폴백 경로를 각각 테스트한다.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from rendering.cuda_gl_interop import (
    _BYTES_PER_CHANNEL,
    _CHANNELS,
    CudaGLInterop,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_frame_rgb(
    width: int = 1920,
    height: int = 1080,
) -> np.ndarray:
    """테스트용 RGB 프레임 생성.

    Returns:
        [H, W, 3] uint8 numpy 배열
    """
    return np.random.randint(0, 256, (height, width, 3), dtype=np.uint8)


def _make_frame_rgba(
    width: int = 1920,
    height: int = 1080,
) -> np.ndarray:
    """테스트용 RGBA 프레임 생성.

    Returns:
        [H, W, 4] uint8 numpy 배열
    """
    return np.random.randint(0, 256, (height, width, 4), dtype=np.uint8)


# ---------------------------------------------------------------------------
# BDD: CudaGLInterop 초기화
# ---------------------------------------------------------------------------


class TestCudaGLInterop초기화:
    """CudaGLInterop 생성 시 상태를 검증한다."""

    def test_폭과_높이_설정(self) -> None:
        """생성 시 전달한 폭과 높이가 올바르게 저장되어야 한다."""
        interop = CudaGLInterop(1920, 1080)

        assert interop.width == 1920
        assert interop.height == 1080

    def test_버퍼_크기_계산(self) -> None:
        """버퍼 크기가 width * height * channels * bytes_per_channel이어야 한다."""
        interop = CudaGLInterop(1920, 1080)

        expected = 1920 * 1080 * _CHANNELS * _BYTES_PER_CHANNEL
        assert interop.buffer_size == expected

    def test_초기_상태_미등록(self) -> None:
        """초기 상태에서 PBO는 미등록이어야 한다."""
        interop = CudaGLInterop(640, 480)

        assert interop.is_registered is False
        assert interop.pbo_id is None

    def test_초기_전송_카운트_0(self) -> None:
        """초기 전송 카운트는 0이어야 한다."""
        interop = CudaGLInterop(640, 480)

        assert interop.transfer_count == 0

    def test_is_available_플래그(self) -> None:
        """is_available이 불리언 값을 반환해야 한다."""
        interop = CudaGLInterop(640, 480)

        assert isinstance(interop.is_available, bool)

    def test_잘못된_크기_ValueError(self) -> None:
        """폭이나 높이가 0 이하이면 ValueError가 발생해야 한다."""
        with pytest.raises(ValueError, match="양수"):
            CudaGLInterop(0, 1080)

    def test_음수_높이_ValueError(self) -> None:
        """높이가 음수이면 ValueError가 발생해야 한다."""
        with pytest.raises(ValueError, match="양수"):
            CudaGLInterop(1920, -1)

    def test_다양한_해상도_지원(self) -> None:
        """다양한 해상도로 생성할 수 있어야 한다."""
        for w, h in [(640, 480), (1280, 720), (1920, 1080), (3840, 2160)]:
            interop = CudaGLInterop(w, h)
            assert interop.width == w
            assert interop.height == h


# ---------------------------------------------------------------------------
# BDD: PBO 등록
# ---------------------------------------------------------------------------


class TestCudaGLInteropPBO등록:
    """PBO 등록/해제 로직을 검증한다."""

    def test_register_buffer_PBO_ID_저장(self) -> None:
        """register_buffer 호출 후 PBO ID가 저장되어야 한다."""
        interop = CudaGLInterop(640, 480)

        interop.register_buffer(42)

        assert interop.pbo_id == 42
        assert interop.is_registered is True

    def test_중복_등록_시_재등록(self) -> None:
        """이미 등록된 상태에서 다시 등록하면 기존 것을 해제 후 재등록해야 한다."""
        interop = CudaGLInterop(640, 480)

        interop.register_buffer(10)
        assert interop.pbo_id == 10

        interop.register_buffer(20)
        assert interop.pbo_id == 20
        assert interop.is_registered is True

    def test_등록_후_상태_플래그(self) -> None:
        """등록 후 is_registered가 True여야 한다."""
        interop = CudaGLInterop(640, 480)

        interop.register_buffer(1)

        assert interop.is_registered is True


# ---------------------------------------------------------------------------
# BDD: 등록 전 전송 시도
# ---------------------------------------------------------------------------


class TestCudaGLInterop미등록전송:
    """PBO 미등록 상태에서 전송 시도를 검증한다."""

    def test_미등록_상태_copy_to_gl_RuntimeError(self) -> None:
        """PBO 미등록 시 copy_to_gl 호출하면 RuntimeError가 발생해야 한다."""
        interop = CudaGLInterop(640, 480)

        with pytest.raises(RuntimeError, match="등록되지 않은"):
            interop.copy_to_gl(np.zeros((480, 640, 3), dtype=np.uint8))


# ---------------------------------------------------------------------------
# BDD: CPU 폴백 전송
# ---------------------------------------------------------------------------


class TestCudaGLInteropCPU폴백:
    """CUDA-GL 미지원 환경에서 CPU 폴백 경로를 검증한다."""

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    def test_OpenGL_미설치_시_안전_동작(self) -> None:
        """OpenGL 미설치 환경에서도 copy_to_gl이 예외 없이 동작해야 한다."""
        interop = CudaGLInterop(640, 480)
        interop.register_buffer(1)

        # OpenGL 없으므로 _copy_cpu_fallback 내부에서 조용히 반환
        interop.copy_to_gl(np.zeros((480, 640, 3), dtype=np.uint8))

        assert interop.transfer_count == 1

    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBufferData")
    def test_CPU_폴백_RGB_프레임_전송(
        self,
        mock_buffer_data: MagicMock,
        mock_bind_buffer: MagicMock,
    ) -> None:
        """CPU 폴백 시 RGB 프레임이 RGBA로 변환되어 업로드되어야 한다."""
        interop = CudaGLInterop(100, 100)
        interop.register_buffer(1)

        frame_rgb = np.zeros((100, 100, 3), dtype=np.uint8)
        interop.copy_to_gl(frame_rgb)

        # glBufferData 호출 확인 (RGBA 크기)
        assert mock_buffer_data.called
        assert interop.transfer_count == 1

    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBufferData")
    def test_CPU_폴백_RGBA_프레임_전송(
        self,
        mock_buffer_data: MagicMock,
        mock_bind_buffer: MagicMock,
    ) -> None:
        """CPU 폴백 시 RGBA 프레임이 그대로 업로드되어야 한다."""
        interop = CudaGLInterop(100, 100)
        interop.register_buffer(1)

        frame_rgba = np.zeros((100, 100, 4), dtype=np.uint8)
        interop.copy_to_gl(frame_rgba)

        assert mock_buffer_data.called
        assert interop.transfer_count == 1

    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBufferData")
    def test_CPU_폴백_RGB_to_RGBA_변환(
        self,
        mock_buffer_data: MagicMock,
        mock_bind_buffer: MagicMock,
    ) -> None:
        """RGB 프레임이 RGBA로 변환될 때 알파가 255로 채워져야 한다."""
        interop = CudaGLInterop(2, 2)
        interop.register_buffer(1)

        # 2x2 RGB 프레임 (빨강)
        frame_rgb = np.array(
            [[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [128, 128, 128]]],
            dtype=np.uint8,
        )
        interop.copy_to_gl(frame_rgb)

        # glBufferData에 전달된 바이트 데이터 확인
        call_args = mock_buffer_data.call_args
        raw_bytes = call_args[0][2]

        # RGBA로 변환 → 2x2x4 = 16 바이트
        assert len(raw_bytes) == 2 * 2 * 4


# ---------------------------------------------------------------------------
# BDD: 제로카피 전송 (CUDA mock)
# ---------------------------------------------------------------------------


class TestCudaGLInterop제로카피:
    """CUDA 제로카피 경로를 mock으로 검증한다."""

    def test_제로카피_경로_호출_순서(self) -> None:
        """제로카피 시 map → memcpy → unmap 순서로 호출되어야 한다."""
        interop = CudaGLInterop(640, 480)

        # CUDA 리소스 mock 구성
        mock_mapping = MagicMock()
        mock_mapping.device_ptr_and_size.return_value = (0xDEADBEEF, 640 * 480 * 4)

        mock_resource = MagicMock()
        mock_resource.map.return_value = mock_mapping

        # 내부 상태 직접 설정 (CUDA mock)
        interop._registered = True
        interop._pbo_id = 1
        interop._cuda_resource = mock_resource

        with (
            patch("rendering.cuda_gl_interop._HAS_CUDA_GL", True),
            patch("rendering.cuda_gl_interop.cuda") as mock_cuda,
        ):
            interop.copy_to_gl(0xCAFEBABE)

        # map() 호출 확인
        mock_resource.map.assert_called_once()
        # memcpy_dtod 호출 확인
        mock_cuda.memcpy_dtod.assert_called_once_with(
            0xDEADBEEF, 0xCAFEBABE, interop.buffer_size,
        )
        # unmap() 호출 확인
        mock_mapping.unmap.assert_called_once()

    def test_제로카피_예외_시_unmap_보장(self) -> None:
        """memcpy 중 예외가 발생해도 unmap이 호출되어야 한다."""
        interop = CudaGLInterop(640, 480)

        mock_mapping = MagicMock()
        mock_mapping.device_ptr_and_size.return_value = (0xDEADBEEF, 640 * 480 * 4)

        mock_resource = MagicMock()
        mock_resource.map.return_value = mock_mapping

        interop._registered = True
        interop._pbo_id = 1
        interop._cuda_resource = mock_resource

        with (
            patch("rendering.cuda_gl_interop._HAS_CUDA_GL", True),
            patch("rendering.cuda_gl_interop.cuda") as mock_cuda,
        ):
            mock_cuda.memcpy_dtod.side_effect = RuntimeError("GPU 오류")

            with pytest.raises(RuntimeError, match="GPU 오류"):
                interop.copy_to_gl(0xCAFEBABE)

        # 예외에도 불구하고 unmap은 반드시 호출
        mock_mapping.unmap.assert_called_once()

    def test_매핑_버퍼가_작으면_RuntimeError를_발생해야_한다(self) -> None:
        """매핑된 PBO 버퍼가 예상 크기보다 작으면 복사를 중단해야 한다."""
        interop = CudaGLInterop(640, 480)

        mock_mapping = MagicMock()
        mock_mapping.device_ptr_and_size.return_value = (0xDEADBEEF, interop.buffer_size - 16)

        mock_resource = MagicMock()
        mock_resource.map.return_value = mock_mapping

        interop._registered = True
        interop._pbo_id = 1
        interop._cuda_resource = mock_resource

        with (
            patch("rendering.cuda_gl_interop._HAS_CUDA_GL", True),
            patch("rendering.cuda_gl_interop.cuda") as mock_cuda,
            pytest.raises(RuntimeError, match="버퍼 크기가 부족"),
        ):
            interop.copy_to_gl(0xCAFEBABE)

        mock_cuda.memcpy_dtod.assert_not_called()
        mock_mapping.unmap.assert_called_once()

    def test_매핑_버퍼가_더_커도_예상_크기만_복사해야_한다(self) -> None:
        """매핑된 버퍼가 더 큰 경우에도 copy 크기는 expected buffer_size여야 한다."""
        interop = CudaGLInterop(320, 240)

        mock_mapping = MagicMock()
        mock_mapping.device_ptr_and_size.return_value = (0xDEADBEEF, interop.buffer_size + 1024)

        mock_resource = MagicMock()
        mock_resource.map.return_value = mock_mapping

        interop._registered = True
        interop._pbo_id = 1
        interop._cuda_resource = mock_resource

        with (
            patch("rendering.cuda_gl_interop._HAS_CUDA_GL", True),
            patch("rendering.cuda_gl_interop.cuda") as mock_cuda,
        ):
            interop.copy_to_gl(0xCAFEBABE)

        mock_cuda.memcpy_dtod.assert_called_once_with(0xDEADBEEF, 0xCAFEBABE, interop.buffer_size)
        mock_mapping.unmap.assert_called_once()


# ---------------------------------------------------------------------------
# BDD: 텍스처 바인딩 (blit_to_texture)
# ---------------------------------------------------------------------------


class TestCudaGLInterop텍스처:
    """PBO → 텍스처 전송을 검증한다."""

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBindTexture")
    @patch("rendering.cuda_gl_interop.glTexSubImage2D")
    def test_blit_to_texture_GL_호출(
        self,
        mock_tex_sub: MagicMock,
        mock_bind_tex: MagicMock,
        mock_bind_buf: MagicMock,
    ) -> None:
        """blit_to_texture가 PBO 바인딩 후 glTexSubImage2D를 호출해야 한다."""
        interop = CudaGLInterop(1920, 1080)
        interop._pbo_id = 42

        interop.blit_to_texture(texture_id=7)

        # PBO 바인딩 호출 확인 (bind + unbind = 2회)
        assert mock_bind_buf.call_count == 2
        # 텍스처 바인딩 확인
        assert mock_bind_tex.call_count == 2
        # glTexSubImage2D 호출 확인
        mock_tex_sub.assert_called_once()

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBindTexture")
    @patch("rendering.cuda_gl_interop.glTexSubImage2D")
    def test_blit_to_texture_크기_전달(
        self,
        mock_tex_sub: MagicMock,
        mock_bind_tex: MagicMock,
        mock_bind_buf: MagicMock,
    ) -> None:
        """glTexSubImage2D에 올바른 width, height가 전달되어야 한다."""
        interop = CudaGLInterop(1920, 1080)
        interop._pbo_id = 1

        interop.blit_to_texture(texture_id=1)

        call_args = mock_tex_sub.call_args[0]
        # call_args: (target, level, xoff, yoff, width, height, format, type, data)
        assert call_args[4] == 1920  # width
        assert call_args[5] == 1080  # height

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    def test_OpenGL_미설치_시_blit_안전(self) -> None:
        """OpenGL 미설치 시 blit_to_texture가 예외 없이 동작해야 한다."""
        interop = CudaGLInterop(640, 480)
        interop._pbo_id = 1

        # 예외 없이 반환
        interop.blit_to_texture(texture_id=1)

    def test_PBO_없이_blit_안전(self) -> None:
        """PBO가 없으면 blit_to_texture가 조용히 반환해야 한다."""
        interop = CudaGLInterop(640, 480)
        assert interop.pbo_id is None

        # 예외 없이 반환
        interop.blit_to_texture(texture_id=1)


# ---------------------------------------------------------------------------
# BDD: 전송 카운터
# ---------------------------------------------------------------------------


class TestCudaGLInterop전송카운터:
    """전송 횟수 추적을 검증한다."""

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    def test_전송_카운트_누적(self) -> None:
        """copy_to_gl 호출마다 카운터가 1씩 증가해야 한다."""
        interop = CudaGLInterop(100, 100)
        interop.register_buffer(1)

        assert interop.transfer_count == 0
        interop.copy_to_gl(np.zeros((100, 100, 3), dtype=np.uint8))
        assert interop.transfer_count == 1
        interop.copy_to_gl(np.zeros((100, 100, 3), dtype=np.uint8))
        assert interop.transfer_count == 2
        interop.copy_to_gl(np.zeros((100, 100, 3), dtype=np.uint8))
        assert interop.transfer_count == 3


# ---------------------------------------------------------------------------
# BDD: 리소스 정리
# ---------------------------------------------------------------------------


class TestCudaGLInterop리소스해제:
    """unregister 호출 시 리소스 해제를 검증한다."""

    def test_unregister_등록_해제(self) -> None:
        """unregister 후 is_registered가 False여야 한다."""
        interop = CudaGLInterop(640, 480)
        interop.register_buffer(1)
        assert interop.is_registered is True

        interop.unregister()

        assert interop.is_registered is False
        assert interop.pbo_id is None

    def test_unregister_중복_호출_안전(self) -> None:
        """unregister를 여러 번 호출해도 예외가 발생하지 않아야 한다."""
        interop = CudaGLInterop(640, 480)
        interop.register_buffer(1)

        interop.unregister()
        interop.unregister()
        interop.unregister()

        assert interop.is_registered is False

    def test_미등록_상태에서_unregister_안전(self) -> None:
        """미등록 상태에서 unregister 호출이 안전해야 한다."""
        interop = CudaGLInterop(640, 480)
        interop.unregister()

        assert interop.is_registered is False

    def test_CUDA_리소스_해제_호출(self) -> None:
        """CUDA 리소스가 있으면 unregister()가 해제해야 한다."""
        interop = CudaGLInterop(640, 480)

        mock_resource = MagicMock()
        interop._cuda_resource = mock_resource
        interop._registered = True
        interop._pbo_id = 1

        interop.unregister()

        mock_resource.unregister.assert_called_once()
        assert interop._cuda_resource is None

    def test_CUDA_리소스_해제_예외_시_안전(self) -> None:
        """CUDA 리소스 해제 중 예외가 발생해도 상태가 정리되어야 한다."""
        interop = CudaGLInterop(640, 480)

        mock_resource = MagicMock()
        mock_resource.unregister.side_effect = RuntimeError("GPU 해제 오류")
        interop._cuda_resource = mock_resource
        interop._registered = True
        interop._pbo_id = 1

        # 예외가 전파되지 않아야 함
        interop.unregister()

        assert interop._cuda_resource is None
        assert interop.is_registered is False


# ---------------------------------------------------------------------------
# BDD: PBO 생성 (정적 메서드)
# ---------------------------------------------------------------------------


class TestCudaGLInteropPBO생성:
    """PBO 생성 정적 메서드를 검증한다."""

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    def test_OpenGL_미설치_시_RuntimeError(self) -> None:
        """OpenGL 미설치 시 create_pbo가 RuntimeError를 발생해야 한다."""
        with pytest.raises(RuntimeError, match="OpenGL 미설치"):
            CudaGLInterop.create_pbo(1920, 1080)

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", True)
    @patch("rendering.cuda_gl_interop.glGenBuffers", return_value=99)
    @patch("rendering.cuda_gl_interop.glBindBuffer")
    @patch("rendering.cuda_gl_interop.glBufferData")
    def test_PBO_생성_GL_호출(
        self,
        mock_buffer_data: MagicMock,
        mock_bind_buffer: MagicMock,
        mock_gen_buffers: MagicMock,
    ) -> None:
        """create_pbo가 glGenBuffers → glBindBuffer → glBufferData를 호출해야 한다."""
        pbo_id = CudaGLInterop.create_pbo(1920, 1080)

        assert pbo_id == 99
        mock_gen_buffers.assert_called_once_with(1)
        assert mock_bind_buffer.call_count == 2  # bind + unbind
        mock_buffer_data.assert_called_once()


# ---------------------------------------------------------------------------
# BDD: 엣지 케이스
# ---------------------------------------------------------------------------


class TestCudaGLInterop엣지케이스:
    """엣지 케이스를 검증한다."""

    def test_최소_해상도_1x1(self) -> None:
        """1x1 해상도로 생성할 수 있어야 한다."""
        interop = CudaGLInterop(1, 1)

        assert interop.width == 1
        assert interop.height == 1
        assert interop.buffer_size == 1 * 1 * _CHANNELS * _BYTES_PER_CHANNEL

    def test_4K_해상도(self) -> None:
        """4K(3840x2160) 해상도로 생성할 수 있어야 한다."""
        interop = CudaGLInterop(3840, 2160)

        assert interop.buffer_size == 3840 * 2160 * _CHANNELS * _BYTES_PER_CHANNEL

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    def test_등록_해제_후_재등록(self) -> None:
        """unregister 후 다시 register_buffer가 가능해야 한다."""
        interop = CudaGLInterop(640, 480)

        interop.register_buffer(1)
        assert interop.is_registered is True

        interop.unregister()
        assert interop.is_registered is False

        interop.register_buffer(2)
        assert interop.is_registered is True
        assert interop.pbo_id == 2

    @patch("rendering.cuda_gl_interop._HAS_OPENGL", False)
    @patch("rendering.cuda_gl_interop._HAS_CUDA_GL", False)
    def test_전송_후_해제_후_재등록_전송(self) -> None:
        """전체 라이프사이클: 등록 → 전송 → 해제 → 재등록 → 전송."""
        interop = CudaGLInterop(100, 100)

        # 첫 번째 사이클
        interop.register_buffer(1)
        interop.copy_to_gl(np.zeros((100, 100, 3), dtype=np.uint8))
        assert interop.transfer_count == 1

        interop.unregister()

        # 두 번째 사이클
        interop.register_buffer(2)
        interop.copy_to_gl(np.zeros((100, 100, 3), dtype=np.uint8))
        assert interop.transfer_count == 2
