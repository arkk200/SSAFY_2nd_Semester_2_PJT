"""합성기(Compositor) 테스트.

카메라 배경 + 의류 전경 alpha blending 로직,
얼굴/손 보호 마스크 생성, edge-aware 블렌딩을 검증한다.
"""

from __future__ import annotations

import builtins

import numpy as np

from rendering.compositor import (
    FACE_KEYPOINT_INDICES,
    HAND_KEYPOINT_INDICES,
    Compositor,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_background(
    width: int = 1920,
    height: int = 1080,
    color: tuple[int, int, int] = (100, 150, 200),
) -> np.ndarray:
    """단색 배경 프레임 생성."""
    bg = np.zeros((height, width, 3), dtype=np.uint8)
    bg[:, :] = color
    return bg


def _make_foreground(
    width: int = 1920,
    height: int = 1080,
    color: tuple[int, int, int] = (255, 0, 0),
) -> np.ndarray:
    """단색 전경 프레임 생성."""
    fg = np.zeros((height, width, 3), dtype=np.uint8)
    fg[:, :] = color
    return fg


def _make_alpha(
    width: int = 1920,
    height: int = 1080,
    value: float = 1.0,
) -> np.ndarray:
    """균일 알파 맵 생성."""
    return np.full((height, width), value, dtype=np.float32)


def _make_keypoints_17() -> np.ndarray:
    """COCO 17 키포인트 더미 데이터 (1080p 화면 중앙).

    Returns:
        [17, 3] (x, y, confidence)
    """
    kp = np.zeros((17, 3), dtype=np.float32)
    # 코 (0): 화면 중앙 상단
    kp[0] = [960, 200, 0.95]
    # 왼눈 (1)
    kp[1] = [940, 185, 0.90]
    # 오른눈 (2)
    kp[2] = [980, 185, 0.90]
    # 왼귀 (3)
    kp[3] = [920, 200, 0.85]
    # 오른귀 (4)
    kp[4] = [1000, 200, 0.85]
    # 왼어깨 (5)
    kp[5] = [860, 350, 0.90]
    # 오른어깨 (6)
    kp[6] = [1060, 350, 0.90]
    # 왼팔꿈치 (7)
    kp[7] = [800, 500, 0.85]
    # 오른팔꿈치 (8)
    kp[8] = [1120, 500, 0.85]
    # 왼손목 (9)
    kp[9] = [750, 650, 0.80]
    # 오른손목 (10)
    kp[10] = [1170, 650, 0.80]
    # 왼엉덩이 (11)
    kp[11] = [900, 600, 0.85]
    # 오른엉덩이 (12)
    kp[12] = [1020, 600, 0.85]
    # 왼무릎 (13)
    kp[13] = [890, 780, 0.80]
    # 오른무릎 (14)
    kp[14] = [1030, 780, 0.80]
    # 왼발목 (15)
    kp[15] = [885, 950, 0.75]
    # 오른발목 (16)
    kp[16] = [1035, 950, 0.75]
    return kp


# ---------------------------------------------------------------------------
# BDD: 기본 합성
# ---------------------------------------------------------------------------


class TestCompositor기본합성:
    """배경 + 전경 alpha blending 기본 동작을 검증한다."""

    def test_합성_결과_크기는_원본과_동일(self) -> None:
        """합성 결과 프레임의 크기는 배경과 동일해야 한다."""
        compositor = Compositor()
        bg = _make_background(1920, 1080)
        fg = _make_foreground(1920, 1080)
        alpha = _make_alpha(1920, 1080, 0.5)

        result = compositor.composite(bg, fg, alpha)

        assert result.shape == bg.shape

    def test_합성_결과_dtype은_uint8(self) -> None:
        """합성 결과의 dtype은 uint8이어야 한다."""
        compositor = Compositor()
        bg = _make_background()
        fg = _make_foreground()
        alpha = _make_alpha()

        result = compositor.composite(bg, fg, alpha)

        assert result.dtype == np.uint8

    def test_alpha_1이면_전경이_표시(self) -> None:
        """alpha=1.0이면 전경 색상이 그대로 표시되어야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        bg = _make_background(100, 100, (0, 0, 0))
        fg = _make_foreground(100, 100, (255, 0, 0))
        alpha = _make_alpha(100, 100, 1.0)

        result = compositor.composite(bg, fg, alpha)

        # 중앙 픽셀 확인
        np.testing.assert_array_equal(result[50, 50], [255, 0, 0])

    def test_alpha_0이면_배경이_표시(self) -> None:
        """alpha=0.0이면 배경 색상이 그대로 표시되어야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        bg = _make_background(100, 100, (0, 255, 0))
        fg = _make_foreground(100, 100, (255, 0, 0))
        alpha = _make_alpha(100, 100, 0.0)

        result = compositor.composite(bg, fg, alpha)

        np.testing.assert_array_equal(result[50, 50], [0, 255, 0])

    def test_alpha_05이면_중간값(self) -> None:
        """alpha=0.5이면 배경과 전경의 중간값이어야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        bg = _make_background(100, 100, (0, 0, 0))
        fg = _make_foreground(100, 100, (200, 200, 200))
        alpha = _make_alpha(100, 100, 0.5)

        result = compositor.composite(bg, fg, alpha)

        # 0 * 0.5 + 200 * 0.5 = 100
        assert abs(int(result[50, 50, 0]) - 100) <= 1

    def test_composite_count_증가(self) -> None:
        """합성 호출마다 카운터가 증가해야 한다."""
        compositor = Compositor()
        bg = _make_background(100, 100)
        fg = _make_foreground(100, 100)

        assert compositor.composite_count == 0
        compositor.composite(bg, fg)
        assert compositor.composite_count == 1
        compositor.composite(bg, fg)
        assert compositor.composite_count == 2


# ---------------------------------------------------------------------------
# BDD: 전경 없이 합성
# ---------------------------------------------------------------------------


class TestCompositor전경없음:
    """전경이 없을 때 배경을 그대로 반환하는지 검증한다."""

    def test_전경_None이면_배경_반환(self) -> None:
        """foreground가 None이면 배경을 그대로 반환해야 한다."""
        compositor = Compositor()
        bg = _make_background(100, 100, (42, 42, 42))

        result = compositor.composite(bg, foreground=None)

        np.testing.assert_array_equal(result, bg)

    def test_전경_None이면_복사본_반환(self) -> None:
        """foreground=None 시 원본과 다른 객체여야 한다 (복사)."""
        compositor = Compositor()
        bg = _make_background(100, 100)

        result = compositor.composite(bg, foreground=None)

        assert result is not bg

    def test_크기_불일치_시_배경_반환(self) -> None:
        """전경과 배경 크기가 다르면 배경을 반환해야 한다."""
        compositor = Compositor()
        bg = _make_background(100, 100)
        fg = _make_foreground(200, 200)

        result = compositor.composite(bg, fg)

        np.testing.assert_array_equal(result, bg)


# ---------------------------------------------------------------------------
# BDD: 얼굴 보호 마스크
# ---------------------------------------------------------------------------


class TestCompositor얼굴마스크:
    """얼굴 보호 마스크 생성을 검증한다."""

    def test_얼굴_마스크_크기(self) -> None:
        """얼굴 마스크 크기는 이미지 크기와 같아야 한다."""
        compositor = Compositor()
        kp = _make_keypoints_17()

        mask = compositor.create_face_mask(1080, 1920, kp)

        assert mask.shape == (1080, 1920)

    def test_얼굴_마스크_dtype(self) -> None:
        """마스크 dtype은 float32여야 한다."""
        compositor = Compositor()
        kp = _make_keypoints_17()

        mask = compositor.create_face_mask(1080, 1920, kp)

        assert mask.dtype == np.float32

    def test_코_주변_마스킹(self) -> None:
        """코 키포인트(idx=0) 주변이 마스킹되어야 한다."""
        compositor = Compositor(face_radius=50)
        kp = _make_keypoints_17()
        nose_x, nose_y = int(kp[0, 0]), int(kp[0, 1])

        mask = compositor.create_face_mask(1080, 1920, kp)

        # 코 중심은 반드시 마스킹
        assert mask[nose_y, nose_x] == 1.0

    def test_얼굴_영역_외_비마스킹(self) -> None:
        """얼굴 영역 외 픽셀은 마스킹되지 않아야 한다."""
        compositor = Compositor(face_radius=30)
        kp = _make_keypoints_17()

        mask = compositor.create_face_mask(1080, 1920, kp)

        # 화면 좌하단은 얼굴과 거리가 멀어 0이어야 함
        assert mask[1000, 100] == 0.0

    def test_보호_마스크가_합성에_적용(self) -> None:
        """얼굴 보호 마스크 적용 시 해당 영역은 배경이 보여야 한다."""
        compositor = Compositor(face_radius=50, blur_kernel_size=1)
        bg = _make_background(200, 200, (0, 255, 0))
        fg = _make_foreground(200, 200, (255, 0, 0))
        alpha = _make_alpha(200, 200, 1.0)

        # 키포인트: 코가 (100, 100)
        kp = np.zeros((17, 3), dtype=np.float32)
        kp[0] = [100, 100, 0.95]

        result = compositor.composite(bg, fg, alpha, keypoints=kp)

        # 코 위치는 배경 색상(녹색)에 가까워야 함
        pixel = result[100, 100]
        assert pixel[1] > pixel[0], "보호 영역에서 배경(녹)이 전경(적)보다 강해야 함"


# ---------------------------------------------------------------------------
# BDD: 손 보호 마스크
# ---------------------------------------------------------------------------


class TestCompositor손마스크:
    """손 보호 마스크 생성을 검증한다."""

    def test_손_마스크_크기(self) -> None:
        """손 마스크 크기는 이미지 크기와 같아야 한다."""
        compositor = Compositor()
        kp = _make_keypoints_17()

        mask = compositor.create_hand_mask(1080, 1920, kp)

        assert mask.shape == (1080, 1920)

    def test_왼손목_마스킹(self) -> None:
        """왼손목 키포인트(idx=9) 주변이 마스킹되어야 한다."""
        compositor = Compositor(hand_radius=30)
        kp = _make_keypoints_17()
        lw_x, lw_y = int(kp[9, 0]), int(kp[9, 1])

        mask = compositor.create_hand_mask(1080, 1920, kp)

        assert mask[lw_y, lw_x] == 1.0

    def test_오른손목_마스킹(self) -> None:
        """오른손목 키포인트(idx=10) 주변이 마스킹되어야 한다."""
        compositor = Compositor(hand_radius=30)
        kp = _make_keypoints_17()
        rw_x, rw_y = int(kp[10, 0]), int(kp[10, 1])

        mask = compositor.create_hand_mask(1080, 1920, kp)

        assert mask[rw_y, rw_x] == 1.0

    def test_손_키포인트_인덱스_정의(self) -> None:
        """손 키포인트 인덱스가 양손목(9, 10)이어야 한다."""
        assert 9 in HAND_KEYPOINT_INDICES
        assert 10 in HAND_KEYPOINT_INDICES

    def test_얼굴_키포인트_인덱스_정의(self) -> None:
        """얼굴 키포인트 인덱스가 코/눈/귀(0-4)이어야 한다."""
        for idx in [0, 1, 2, 3, 4]:
            assert idx in FACE_KEYPOINT_INDICES


# ---------------------------------------------------------------------------
# BDD: Edge-aware 블렌딩
# ---------------------------------------------------------------------------


class TestCompositor가우시안블렌딩:
    """가우시안 블러 기반 edge-aware 블렌딩을 검증한다."""

    def test_블렌딩_마스크_범위(self) -> None:
        """블렌딩된 알파 값은 0.0~1.0 범위여야 한다."""
        compositor = Compositor()
        alpha = np.zeros((100, 100), dtype=np.float32)
        alpha[40:60, 40:60] = 1.0

        smoothed = compositor._smooth_alpha(alpha)

        assert smoothed.min() >= 0.0
        assert smoothed.max() <= 1.0

    def test_가우시안_블러_경계_부드러움(self) -> None:
        """가우시안 블러 적용 후 경계가 원본보다 부드러워야 한다."""
        compositor = Compositor(blur_kernel_size=11)
        alpha = np.zeros((100, 100), dtype=np.float32)
        alpha[40:60, 40:60] = 1.0

        smoothed = compositor._smooth_alpha(alpha)

        # 경계 근처에 중간값(0~1 사이)이 있어야 함
        border_val = smoothed[40, 50]
        assert 0.0 < border_val < 1.0, f"경계값이 부드럽지 않음: {border_val}"

    def test_blur_kernel_1이면_원본_유지(self) -> None:
        """커널 크기 1이면 알파가 변하지 않아야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        alpha = np.zeros((50, 50), dtype=np.float32)
        alpha[20:30, 20:30] = 1.0

        smoothed = compositor._smooth_alpha(alpha)

        np.testing.assert_array_almost_equal(smoothed, alpha, decimal=5)


class TestCompositorFallbackBlur:
    """cv2 미설치 환경 fallback blur 안정성을 검증한다."""

    def test_box_blur_경계_인덱스_안정성(self) -> None:
        """작은 입력에서도 box blur가 IndexError 없이 수행되어야 한다."""
        compositor = Compositor(blur_kernel_size=3)
        alpha = np.arange(16, dtype=np.float32).reshape(4, 4) / 15.0

        smoothed = compositor._box_blur(alpha, kernel_size=3)

        assert smoothed.shape == alpha.shape
        assert smoothed.dtype == alpha.dtype
        assert np.isfinite(smoothed).all()

    def test_cv2_미설치_시_smooth_alpha가_fallback_사용(self, monkeypatch) -> None:
        """cv2 import 실패 시 _smooth_alpha()가 fallback blur로 정상 동작해야 한다."""
        compositor = Compositor(blur_kernel_size=3)
        alpha = np.zeros((4, 4), dtype=np.float32)
        alpha[1:3, 1:3] = 1.0

        original_import = builtins.__import__

        def _import_without_cv2(name, *args, **kwargs):
            if name == "cv2":
                raise ImportError("cv2 미설치 환경 시뮬레이션")
            return original_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", _import_without_cv2)

        smoothed = compositor._smooth_alpha(alpha)

        assert smoothed.shape == alpha.shape
        assert smoothed.dtype == alpha.dtype
        assert np.isfinite(smoothed).all()


# ---------------------------------------------------------------------------
# BDD: 키포인트 없이 합성
# ---------------------------------------------------------------------------


class TestCompositor키포인트없음:
    """키포인트 없이 합성 시 보호 마스크 없이 동작하는지 검증한다."""

    def test_키포인트_None이면_보호마스크_미적용(self) -> None:
        """keypoints=None이면 전체 영역이 블렌딩되어야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        bg = _make_background(100, 100, (0, 0, 0))
        fg = _make_foreground(100, 100, (200, 200, 200))
        alpha = _make_alpha(100, 100, 1.0)

        result = compositor.composite(bg, fg, alpha, keypoints=None)

        # 전체가 전경 색상이어야 함
        np.testing.assert_array_equal(result[50, 50], [200, 200, 200])

    def test_낮은_신뢰도_키포인트_무시(self) -> None:
        """키포인트 신뢰도가 임계값 미만이면 무시해야 한다."""
        compositor = Compositor(face_radius=30, min_confidence=0.5)
        kp = np.zeros((17, 3), dtype=np.float32)
        kp[0] = [50, 50, 0.1]  # 낮은 신뢰도

        mask = compositor.create_face_mask(100, 100, kp)

        # 신뢰도가 낮아 마스크가 생성되지 않아야 함
        assert mask[50, 50] == 0.0


# ---------------------------------------------------------------------------
# BDD: 알파 추정
# ---------------------------------------------------------------------------


class TestCompositor알파추정:
    """전경에서 자동 알파 추정을 검증한다."""

    def test_검정_전경은_alpha_0(self) -> None:
        """검정(0,0,0) 전경의 알파는 0이어야 한다."""
        compositor = Compositor()
        fg = _make_foreground(100, 100, (0, 0, 0))

        alpha = compositor._estimate_alpha(fg)

        assert alpha[50, 50] == 0.0

    def test_비검정_전경은_alpha_양수(self) -> None:
        """비-검정 전경의 알파는 양수여야 한다."""
        compositor = Compositor()
        fg = _make_foreground(100, 100, (128, 128, 128))

        alpha = compositor._estimate_alpha(fg)

        assert alpha[50, 50] > 0.0

    def test_알파_없이_합성_시_자동추정(self) -> None:
        """alpha=None이면 자동 추정되어 합성해야 한다."""
        compositor = Compositor(blur_kernel_size=1)
        bg = _make_background(100, 100, (0, 0, 0))
        fg = _make_foreground(100, 100, (255, 255, 255))

        result = compositor.composite(bg, fg, alpha=None)

        # 흰색 전경이 불투명으로 추정되어 합성됨
        assert result[50, 50, 0] > 0
