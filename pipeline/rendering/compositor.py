"""합성기 — 카메라 배경 + 의류 전경 블렌딩.

카메라 RGB 프레임(배경) 위에 의류 메쉬 렌더링 결과(전경)를
alpha blending 으로 합성한다.
얼굴/손 보호 마스크를 키포인트 기반으로 생성하여
신체 위에 의류만 자연스럽게 표시한다.

기능:
    - Alpha blending (배경 + 전경)
    - 얼굴/손 보호 마스크 (COCO 17 keypoints 기반)
    - Edge-aware 가우시안 블렌딩 (부드러운 경계)

사용법:
    compositor = Compositor()
    result = compositor.composite(background, foreground, alpha, keypoints)
"""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# COCO 17 키포인트 인덱스 정의
# ---------------------------------------------------------------------------

# COCO 17 관절 순서:
# 0:코, 1:왼눈, 2:오른눈, 3:왼귀, 4:오른귀,
# 5:왼어깨, 6:오른어깨, 7:왼팔꿈치, 8:오른팔꿈치,
# 9:왼손목, 10:오른손목, 11:왼엉덩이, 12:오른엉덩이,
# 13:왼무릎, 14:오른무릎, 15:왼발목, 16:오른발목

FACE_KEYPOINT_INDICES = [0, 1, 2, 3, 4]  # 코, 양눈, 양귀
HAND_KEYPOINT_INDICES = [9, 10]  # 양손목

# 보호 마스크 기본 반지름 (픽셀, 1080p 기준)
DEFAULT_FACE_RADIUS = 80
DEFAULT_HAND_RADIUS = 50

# 가우시안 블러 커널 크기 (홀수)
DEFAULT_BLUR_KERNEL_SIZE = 31

# 키포인트 최소 신뢰도
MIN_KEYPOINT_CONFIDENCE = 0.3


# ---------------------------------------------------------------------------
# 합성기
# ---------------------------------------------------------------------------


class Compositor:
    """카메라 배경 + 의류 전경 합성기.

    배경 RGB와 전경 RGBA(또는 RGB + alpha 맵)를 블렌딩하고,
    키포인트 기반 보호 마스크로 얼굴/손 영역을 보호한다.
    """

    def __init__(
        self,
        face_radius: int = DEFAULT_FACE_RADIUS,
        hand_radius: int = DEFAULT_HAND_RADIUS,
        blur_kernel_size: int = DEFAULT_BLUR_KERNEL_SIZE,
        min_confidence: float = MIN_KEYPOINT_CONFIDENCE,
    ) -> None:
        self._face_radius = face_radius
        self._hand_radius = hand_radius
        self._blur_kernel_size = blur_kernel_size
        self._min_confidence = min_confidence
        self._composite_count = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def composite(
        self,
        background: np.ndarray,
        foreground: np.ndarray | None = None,
        alpha: np.ndarray | None = None,
        keypoints: np.ndarray | None = None,
    ) -> np.ndarray:
        """배경과 전경을 합성한다.

        Args:
            background: 카메라 RGB 프레임 [H, W, 3] uint8
            foreground: 의류 렌더링 RGB [H, W, 3] uint8 또는 None
            alpha: 전경 알파 맵 [H, W] float32 (0.0~1.0) 또는 None
            keypoints: COCO 17 키포인트 [K, 3] (x, y, confidence) 또는 None

        Returns:
            합성 결과 [H, W, 3] uint8
        """
        # 전경이 없으면 배경 그대로 반환
        if foreground is None:
            return background.copy()

        h, w = background.shape[:2]

        # 알파 맵이 없으면 전경의 비-검정 영역을 알파로 추정
        if alpha is None:
            alpha = self._estimate_alpha(foreground)

        # 크기 불일치 시 배경 그대로 반환
        if foreground.shape[:2] != (h, w) or alpha.shape[:2] != (h, w):
            logger.warning(
                "크기 불일치: 배경=%s, 전경=%s, 알파=%s",
                background.shape,
                foreground.shape,
                alpha.shape,
            )
            return background.copy()

        # 보호 마스크 생성 (얼굴/손 영역 → 알파를 0으로)
        if keypoints is not None:
            protection_mask = self._create_protection_mask(h, w, keypoints)
            alpha = alpha * (1.0 - protection_mask)

        # 가우시안 블러로 경계 부드럽게
        alpha = self._smooth_alpha(alpha)

        # Alpha blending: result = bg * (1 - a) + fg * a
        result = self._alpha_blend(background, foreground, alpha)

        self._composite_count += 1
        return result

    def create_face_mask(
        self,
        height: int,
        width: int,
        keypoints: np.ndarray,
    ) -> np.ndarray:
        """얼굴 보호 마스크를 생성한다.

        Args:
            height: 이미지 높이
            width: 이미지 너비
            keypoints: [K, 3] (x, y, confidence)

        Returns:
            마스크 [H, W] float32 (보호 영역=1.0)
        """
        return self._create_region_mask(
            height,
            width,
            keypoints,
            FACE_KEYPOINT_INDICES,
            self._face_radius,
        )

    def create_hand_mask(
        self,
        height: int,
        width: int,
        keypoints: np.ndarray,
    ) -> np.ndarray:
        """손 보호 마스크를 생성한다.

        Args:
            height: 이미지 높이
            width: 이미지 너비
            keypoints: [K, 3] (x, y, confidence)

        Returns:
            마스크 [H, W] float32 (보호 영역=1.0)
        """
        return self._create_region_mask(
            height,
            width,
            keypoints,
            HAND_KEYPOINT_INDICES,
            self._hand_radius,
        )

    @property
    def composite_count(self) -> int:
        """합성 호출 횟수."""
        return self._composite_count

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _estimate_alpha(self, foreground: np.ndarray) -> np.ndarray:
        """전경에서 알파 맵을 추정한다.

        비-검정 픽셀(RGB 합 > 0)을 불투명으로 간주한다.
        """
        gray = foreground.astype(np.float32).sum(axis=2)
        alpha = np.clip(gray / 255.0, 0.0, 1.0).astype(np.float32)
        return alpha

    def _create_protection_mask(
        self,
        height: int,
        width: int,
        keypoints: np.ndarray,
    ) -> np.ndarray:
        """얼굴+손 통합 보호 마스크를 생성한다."""
        face_mask = self.create_face_mask(height, width, keypoints)
        hand_mask = self.create_hand_mask(height, width, keypoints)
        # 두 마스크를 합산 (최대 1.0)
        combined = np.clip(face_mask + hand_mask, 0.0, 1.0)
        return combined

    def _create_region_mask(
        self,
        height: int,
        width: int,
        keypoints: np.ndarray,
        indices: list[int],
        radius: int,
    ) -> np.ndarray:
        """키포인트 인덱스 기반 원형 마스크를 생성한다."""
        mask = np.zeros((height, width), dtype=np.float32)

        for idx in indices:
            if idx >= len(keypoints):
                continue

            x, y, conf = keypoints[idx]

            # 신뢰도가 낮으면 건너뜀
            if conf < self._min_confidence:
                continue

            # 정수 좌표로 변환
            cx, cy = int(round(x)), int(round(y))

            # 원형 마스크 그리기 (벡터화)
            y_coords, x_coords = np.ogrid[:height, :width]
            dist_sq = (x_coords - cx) ** 2 + (y_coords - cy) ** 2
            circle = (dist_sq <= radius**2).astype(np.float32)
            mask = np.maximum(mask, circle)

        return mask

    def _smooth_alpha(self, alpha: np.ndarray) -> np.ndarray:
        """알파 맵에 가우시안 블러를 적용한다.

        OpenCV 미설치 환경에서는 간이 box blur를 사용한다.
        """
        try:
            import cv2

            ksize = self._blur_kernel_size
            smoothed = cv2.GaussianBlur(alpha, (ksize, ksize), 0)
            return smoothed
        except ImportError:
            # cv2 미설치 시 간이 box blur
            return self._box_blur(alpha, self._blur_kernel_size)

    def _box_blur(self, image: np.ndarray, kernel_size: int) -> np.ndarray:
        """간이 box blur (cv2 미설치 환경 대체)."""
        if kernel_size <= 1:
            return image

        pad = kernel_size // 2
        padded = np.pad(image, pad, mode="edge").astype(np.float32, copy=False)

        # sentinel 패딩(상/좌 1칸)을 둔 적분 영상으로 경계 인덱스 안전성 보장
        integral = np.pad(padded, ((1, 0), (1, 0)), mode="constant")
        integral = np.cumsum(np.cumsum(integral, axis=0), axis=1)

        h, w = image.shape[:2]
        result = np.zeros_like(image)

        for i in range(h):
            for j in range(w):
                r1, c1 = i, j
                r2, c2 = i + kernel_size, j + kernel_size

                total = (
                    integral[r2, c2]
                    - integral[r1, c2]
                    - integral[r2, c1]
                    + integral[r1, c1]
                )

                result[i, j] = total / (kernel_size * kernel_size)

        return result

    def _alpha_blend(
        self,
        background: np.ndarray,
        foreground: np.ndarray,
        alpha: np.ndarray,
    ) -> np.ndarray:
        """Alpha blending 수행.

        result = background * (1 - alpha) + foreground * alpha
        """
        # [H, W] → [H, W, 1] 브로드캐스팅
        a = alpha[:, :, np.newaxis].astype(np.float32)
        bg = background.astype(np.float32)
        fg = foreground.astype(np.float32)

        blended = bg * (1.0 - a) + fg * a
        return np.clip(blended, 0, 255).astype(np.uint8)
