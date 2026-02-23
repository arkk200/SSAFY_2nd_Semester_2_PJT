"""카메라 캡처 모듈.

USB 카메라(또는 Intel RealSense D435i)에서 RGB 프레임을 획득하고
CaptureOutput 타입 계약에 맞는 데이터를 반환한다.

Depth 카메라 통합은 DATA-012에서 RealSense SDK로 확장한다.
현재는 RGB 프레임만 캡처하며, depth는 빈 텐서로 채운다.

사용법:
    camera = Camera(device_id=0, width=1920, height=1080)
    output = camera.capture()
    if output is not None:
        process(output.frame_rgb)
    camera.release()

    # 또는 컨텍스트 매니저:
    with Camera(device_id=0) as camera:
        output = camera.capture()
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import cv2
import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import CaptureOutput
except ModuleNotFoundError:
    from pipeline.core.types import CaptureOutput

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


class Camera:
    """OpenCV 기반 카메라 캡처 모듈.

    USB 카메라로부터 RGB 프레임을 획득하여 CaptureOutput 타입으로 반환한다.
    캡처 실패 시 예외를 발생시키지 않고 None을 반환하여 파이프라인 안정성을 보장한다.

    Attributes:
        device_id: 카메라 장치 ID (기본값: 0)
        width: 캡처 해상도 너비 (기본값: 1920)
        height: 캡처 해상도 높이 (기본값: 1080)
    """

    def __init__(
        self,
        device_id: int = 0,
        width: int = 1920,
        height: int = 1080,
    ) -> None:
        """카메라를 초기화한다.

        Args:
            device_id: OpenCV 카메라 장치 인덱스
            width: 프레임 너비 (픽셀)
            height: 프레임 높이 (픽셀)
        """
        self._device_id = device_id
        self._width = width
        self._height = height
        self._frame_id: int = 0
        self._cap: cv2.VideoCapture | None = None
        self._released: bool = False

        self._open()

    def _open(self) -> None:
        """카메라 장치를 열고 해상도를 설정한다."""
        self._cap = cv2.VideoCapture(self._device_id)

        if not self._cap.isOpened():
            logger.warning(
                "카메라 장치를 열 수 없습니다",
                device_id=self._device_id,
            )
            self._cap = None
            return

        # 해상도 설정 요청 (카메라가 지원하지 않으면 무시됨)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)

        # 실제 설정된 해상도 확인
        actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        logger.info(
            "카메라 초기화 완료",
            device_id=self._device_id,
            requested=f"{self._width}x{self._height}",
            actual=f"{actual_w}x{actual_h}",
        )

    def capture(self) -> CaptureOutput | None:
        """한 프레임을 캡처하여 CaptureOutput으로 반환한다.

        캡처 실패 시 None을 반환한다 (예외 발생 없음).
        frame_id는 성공할 때마다 자동 증가한다.

        Returns:
            CaptureOutput: 캡처 성공 시 프레임 데이터
            None: 캡처 실패 시
        """
        if self._released or self._cap is None:
            return None

        ret, frame_bgr = self._cap.read()
        if not ret or frame_bgr is None:
            logger.debug("프레임 읽기 실패", device_id=self._device_id)
            return None

        # BGR → RGB 변환
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        # Depth 플레이스홀더 (DATA-012에서 RealSense 통합 시 실제 데이터로 교체)
        h, w = frame_rgb.shape[:2]
        frame_depth = np.zeros((h, w, 1), dtype=np.float32)

        # monotonic clock 기반 타임스탬프 (나노초)
        timestamp_ns = time.monotonic_ns()

        current_id = self._frame_id
        self._frame_id += 1

        return CaptureOutput(
            frame_rgb=frame_rgb,
            frame_depth=frame_depth,
            timestamp_ns=timestamp_ns,
            frame_id=current_id,
        )

    def release(self) -> None:
        """카메라 리소스를 해제한다.

        해제 후 capture()는 항상 None을 반환한다.
        """
        if self._cap is not None:
            self._cap.release()
            logger.info("카메라 리소스 해제 완료", device_id=self._device_id)
        self._cap = None
        self._released = True

    @property
    def is_opened(self) -> bool:
        """카메라가 열려 있는지 확인한다."""
        return self._cap is not None and self._cap.isOpened() and not self._released

    @property
    def frame_id(self) -> int:
        """다음에 발급될 프레임 ID를 반환한다."""
        return self._frame_id

    @property
    def device_id(self) -> int:
        """카메라 장치 ID를 반환한다."""
        return self._device_id

    def __enter__(self) -> Camera:
        """컨텍스트 매니저 진입."""
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """컨텍스트 매니저 종료 시 리소스를 해제한다."""
        self.release()

    def __repr__(self) -> str:
        status = "opened" if self.is_opened else "closed"
        return f"Camera(device_id={self._device_id}, {self._width}x{self._height}, {status})"
