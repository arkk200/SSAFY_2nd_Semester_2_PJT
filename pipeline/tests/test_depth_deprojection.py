"""Depth Deprojection 파이프라인 테스트 (DATA-019-A).

2D 키포인트 + Depth 맵 → 3D 실세계 좌표 변환 로직을 검증한다.
BDD 시나리오(depth_deprojection.feature) 기반 테스트이다.

모든 테스트는 mock 기반으로 실제 RealSense 없이 실행 가능하다.
"""

from __future__ import annotations

import numpy as np
import pytest

from core.types import CameraIntrinsics
from vision.depth_deprojection import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    DEFAULT_DEPTH_SEARCH_RADIUS,
    DEFAULT_INTRINSICS,
    MAX_VALID_DEPTH,
    MIN_VALID_DEPTH,
    DepthDeprojector,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_intrinsics(
    fx: float = 500.0,
    fy: float = 500.0,
    cx: float = 320.0,
    cy: float = 240.0,
    width: int = 640,
    height: int = 480,
) -> CameraIntrinsics:
    """테스트용 카메라 내부 파라미터를 생성한다."""
    return CameraIntrinsics(fx=fx, fy=fy, cx=cx, cy=cy, width=width, height=height)


def _make_depth_map(
    width: int = 640,
    height: int = 480,
    depth_m: float = 1.5,
) -> np.ndarray:
    """테스트용 균일 Depth 맵을 생성한다 (미터 단위).

    Returns:
        [H, W] float32 depth 맵
    """
    return np.full((height, width), depth_m, dtype=np.float32)


def _make_keypoints(
    points: list[tuple[float, float, float]],
) -> np.ndarray:
    """테스트용 2D 키포인트를 생성한다.

    Args:
        points: [(x, y, confidence), ...] 리스트

    Returns:
        [K, 3] float32 키포인트 배열
    """
    if len(points) == 0:
        return np.zeros((0, 3), dtype=np.float32)
    return np.array(points, dtype=np.float32)


# ---------------------------------------------------------------------------
# BDD: 상수 및 기본값 검증
# ---------------------------------------------------------------------------


class TestDepthDeprojector상수:
    """Depth Deprojection 상수 값을 검증한다."""

    def test_기본_confidence_임계값(self) -> None:
        """기본 confidence 임계값은 0.3이어야 한다."""
        assert DEFAULT_CONFIDENCE_THRESHOLD == 0.3

    def test_기본_깊이_탐색_반지름(self) -> None:
        """기본 깊이 탐색 반지름은 3이어야 한다."""
        assert DEFAULT_DEPTH_SEARCH_RADIUS == 3

    def test_최소_유효_깊이(self) -> None:
        """최소 유효 깊이는 양수이어야 한다."""
        assert MIN_VALID_DEPTH > 0

    def test_최대_유효_깊이(self) -> None:
        """최대 유효 깊이는 최소 유효 깊이보다 커야 한다."""
        assert MAX_VALID_DEPTH > MIN_VALID_DEPTH

    def test_기본_내부_파라미터_존재(self) -> None:
        """기본 RealSense D435i 내부 파라미터가 정의되어야 한다."""
        assert DEFAULT_INTRINSICS.fx > 0
        assert DEFAULT_INTRINSICS.fy > 0
        assert DEFAULT_INTRINSICS.width > 0
        assert DEFAULT_INTRINSICS.height > 0


# ---------------------------------------------------------------------------
# BDD: 초기화
# ---------------------------------------------------------------------------


class TestDepthDeprojector초기화:
    """DepthDeprojector 초기화를 검증한다."""

    def test_기본_파라미터로_생성(self) -> None:
        """None 전달 시 RealSense D435i 기본 파라미터를 사용해야 한다."""
        deprojector = DepthDeprojector()
        assert deprojector.intrinsics == DEFAULT_INTRINSICS

    def test_사용자_지정_파라미터(self) -> None:
        """사용자 지정 CameraIntrinsics가 올바르게 설정되어야 한다."""
        custom = _make_intrinsics(fx=600.0, fy=600.0, cx=400.0, cy=300.0)
        deprojector = DepthDeprojector(intrinsics=custom)
        assert deprojector.intrinsics.fx == 600.0
        assert deprojector.intrinsics.fy == 600.0
        assert deprojector.intrinsics.cx == 400.0
        assert deprojector.intrinsics.cy == 300.0

    def test_confidence_임계값_설정(self) -> None:
        """커스텀 confidence 임계값이 설정되어야 한다."""
        deprojector = DepthDeprojector(confidence_threshold=0.5)
        assert deprojector.confidence_threshold == 0.5

    def test_깊이_탐색_반지름_설정(self) -> None:
        """커스텀 깊이 탐색 반지름이 설정되어야 한다."""
        deprojector = DepthDeprojector(depth_search_radius=5)
        assert deprojector.depth_search_radius == 5


# ---------------------------------------------------------------------------
# BDD: 유효한 키포인트의 3D 좌표 변환
# ---------------------------------------------------------------------------


class TestDepthDeprojector유효변환:
    """유효한 키포인트의 3D 좌표 변환을 검증한다."""

    def test_반환값_형태_K_4(self) -> None:
        """반환값은 [K, 4] 형태이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result.shape == (1, 4)

    def test_반환값_dtype_float32(self) -> None:
        """반환값은 float32이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result.dtype == np.float32

    def test_유효_키포인트_valid_1(self) -> None:
        """유효한 키포인트의 valid 플래그는 1.0이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0

    def test_복수_키포인트_변환(self) -> None:
        """복수 키포인트가 모두 변환되어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([
            (100.0, 100.0, 0.9),
            (200.0, 200.0, 0.8),
            (320.0, 240.0, 0.7),
        ])
        depth_map = _make_depth_map(depth_m=2.0)

        result = deprojector.deproject(keypoints, depth_map)

        assert result.shape == (3, 4)
        # 모든 키포인트가 유효
        assert np.all(result[:, 3] == 1.0)


# ---------------------------------------------------------------------------
# BDD: 핀홀 모델 역투영 공식 검증
# ---------------------------------------------------------------------------


class TestDepthDeprojector핀홀공식:
    """핀홀 모델 역투영 공식을 검증한다."""

    def test_주점에서의_역투영(self) -> None:
        """주점(cx, cy)에서의 역투영: X=0, Y=0, Z=depth."""
        intrinsics = _make_intrinsics(fx=500.0, fy=500.0, cx=320.0, cy=240.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # 주점에 키포인트 배치
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=2.0)

        result = deprojector.deproject(keypoints, depth_map)

        # X = (320 - 320) * 2.0 / 500 = 0.0
        # Y = (240 - 240) * 2.0 / 500 = 0.0
        # Z = 2.0
        np.testing.assert_almost_equal(result[0, 0], 0.0, decimal=5)
        np.testing.assert_almost_equal(result[0, 1], 0.0, decimal=5)
        np.testing.assert_almost_equal(result[0, 2], 2.0, decimal=5)

    def test_오프셋_위치에서의_역투영(self) -> None:
        """주점에서 벗어난 위치의 역투영을 검증한다."""
        intrinsics = _make_intrinsics(fx=500.0, fy=500.0, cx=320.0, cy=240.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # (420, 340) — 주점으로부터 (100, 100) 오프셋
        keypoints = _make_keypoints([(420.0, 340.0, 0.9)])
        depth_map = _make_depth_map(depth_m=2.0)

        result = deprojector.deproject(keypoints, depth_map)

        # X = (420 - 320) * 2.0 / 500 = 100 * 2.0 / 500 = 0.4
        # Y = (340 - 240) * 2.0 / 500 = 100 * 2.0 / 500 = 0.4
        # Z = 2.0
        expected_x = (420.0 - 320.0) * 2.0 / 500.0
        expected_y = (340.0 - 240.0) * 2.0 / 500.0

        np.testing.assert_almost_equal(result[0, 0], expected_x, decimal=5)
        np.testing.assert_almost_equal(result[0, 1], expected_y, decimal=5)
        np.testing.assert_almost_equal(result[0, 2], 2.0, decimal=5)

    def test_음수_오프셋_역투영(self) -> None:
        """주점 좌상단(음수 오프셋)의 역투영을 검증한다."""
        intrinsics = _make_intrinsics(fx=500.0, fy=500.0, cx=320.0, cy=240.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # (120, 140) — 주점으로부터 (-200, -100) 오프셋
        keypoints = _make_keypoints([(120.0, 140.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.0)

        result = deprojector.deproject(keypoints, depth_map)

        # X = (120 - 320) * 1.0 / 500 = -200 / 500 = -0.4
        # Y = (140 - 240) * 1.0 / 500 = -100 / 500 = -0.2
        expected_x = (120.0 - 320.0) * 1.0 / 500.0
        expected_y = (140.0 - 240.0) * 1.0 / 500.0

        np.testing.assert_almost_equal(result[0, 0], expected_x, decimal=5)
        np.testing.assert_almost_equal(result[0, 1], expected_y, decimal=5)
        np.testing.assert_almost_equal(result[0, 2], 1.0, decimal=5)

    def test_비대칭_초점거리_역투영(self) -> None:
        """fx != fy인 경우 비대칭 역투영을 검증한다."""
        intrinsics = _make_intrinsics(fx=600.0, fy=400.0, cx=320.0, cy=240.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(420.0, 340.0, 0.9)])
        depth_map = _make_depth_map(depth_m=3.0)

        result = deprojector.deproject(keypoints, depth_map)

        expected_x = (420.0 - 320.0) * 3.0 / 600.0  # 100 * 3 / 600 = 0.5
        expected_y = (340.0 - 240.0) * 3.0 / 400.0  # 100 * 3 / 400 = 0.75

        np.testing.assert_almost_equal(result[0, 0], expected_x, decimal=5)
        np.testing.assert_almost_equal(result[0, 1], expected_y, decimal=5)
        np.testing.assert_almost_equal(result[0, 2], 3.0, decimal=5)


# ---------------------------------------------------------------------------
# BDD: 깊이 0 처리 — 주변 탐색
# ---------------------------------------------------------------------------


class TestDepthDeprojector깊이0처리:
    """깊이 0인 키포인트의 주변 탐색 보정을 검증한다."""

    def test_중앙_깊이_0_주변_유효(self) -> None:
        """중앙 깊이가 0이지만 주변에 유효 깊이가 있으면 보정해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # 전체 depth=1.5m, 중앙(320,240)만 0
        depth_map = _make_depth_map(depth_m=1.5)
        depth_map[240, 320] = 0.0

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        # 주변 중앙값 1.5m로 보정 → valid
        assert result[0, 3] == 1.0
        np.testing.assert_almost_equal(result[0, 2], 1.5, decimal=3)

    def test_깊이_0_주변도_모두_0(self) -> None:
        """주변 radius 내 모든 깊이가 0이면 invalid이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics, depth_search_radius=3)

        # 전체 0인 depth 맵
        depth_map = np.zeros((480, 640), dtype=np.float32)

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0
        assert result[0, 0] == 0.0
        assert result[0, 1] == 0.0
        assert result[0, 2] == 0.0

    def test_부분적_깊이_0_주변_중앙값(self) -> None:
        """주변에 여러 유효 깊이가 있으면 중앙값을 사용해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics, depth_search_radius=2)

        # 전체 0
        depth_map = np.zeros((480, 640), dtype=np.float32)
        # 주변에 다양한 깊이값 설정
        depth_map[239, 320] = 1.0  # 위
        depth_map[241, 320] = 2.0  # 아래
        depth_map[240, 319] = 1.5  # 왼쪽

        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        # 중앙값: median([1.0, 1.5, 2.0]) = 1.5
        assert result[0, 3] == 1.0
        np.testing.assert_almost_equal(result[0, 2], 1.5, decimal=3)

    def test_get_depth_at_point_직접_유효(self) -> None:
        """직접 깊이가 유효하면 그대로 반환해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        depth_map = _make_depth_map(depth_m=2.5)

        depth = deprojector._get_depth_at_point(depth_map, 100, 100)

        assert depth == pytest.approx(2.5, abs=1e-5)


# ---------------------------------------------------------------------------
# BDD: confidence 임계값 미달 키포인트 처리
# ---------------------------------------------------------------------------


class TestDepthDeprojectorConfidence:
    """confidence 임계값 미달 키포인트 처리를 검증한다."""

    def test_낮은_confidence_무효(self) -> None:
        """confidence < 임계값인 키포인트는 invalid이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics, confidence_threshold=0.3)

        keypoints = _make_keypoints([(320.0, 240.0, 0.1)])  # 0.1 < 0.3
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0
        assert result[0, 0] == 0.0
        assert result[0, 1] == 0.0
        assert result[0, 2] == 0.0

    def test_경계값_confidence(self) -> None:
        """confidence == 임계값인 키포인트는 유효해야 한다 (< 조건)."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics, confidence_threshold=0.3)

        keypoints = _make_keypoints([(320.0, 240.0, 0.3)])  # 정확히 0.3
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        # 0.3 >= 0.3 이므로 유효
        assert result[0, 3] == 1.0

    def test_혼합_confidence_키포인트(self) -> None:
        """유효/무효 키포인트가 혼합된 경우 개별 판정해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics, confidence_threshold=0.3)

        keypoints = _make_keypoints([
            (100.0, 100.0, 0.9),  # 유효
            (200.0, 200.0, 0.1),  # 무효
            (300.0, 300.0, 0.5),  # 유효
        ])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0  # 유효
        assert result[1, 3] == 0.0  # 무효
        assert result[2, 3] == 1.0  # 유효


# ---------------------------------------------------------------------------
# BDD: 빈 키포인트 배열 입력
# ---------------------------------------------------------------------------


class TestDepthDeprojector빈입력:
    """빈 키포인트 배열 입력 처리를 검증한다."""

    def test_빈_배열_반환(self) -> None:
        """빈 키포인트 배열 입력 시 [0, 4] 배열이 반환되어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result.shape == (0, 4)
        assert result.dtype == np.float32


# ---------------------------------------------------------------------------
# BDD: 이미지 경계 밖 키포인트 처리
# ---------------------------------------------------------------------------


class TestDepthDeprojector경계처리:
    """이미지 경계 밖 키포인트 처리를 검증한다."""

    def test_음수_좌표_무효(self) -> None:
        """음수 좌표의 키포인트는 invalid이어야 한다."""
        intrinsics = _make_intrinsics(width=640, height=480)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(-10.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_너비_초과_무효(self) -> None:
        """이미지 너비를 초과하는 키포인트는 invalid이어야 한다."""
        intrinsics = _make_intrinsics(width=640, height=480)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(700.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_높이_초과_무효(self) -> None:
        """이미지 높이를 초과하는 키포인트는 invalid이어야 한다."""
        intrinsics = _make_intrinsics(width=640, height=480)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(320.0, 500.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_경계값_정확히_너비_무효(self) -> None:
        """x == width인 좌표는 invalid이어야 한다 (0-indexed)."""
        intrinsics = _make_intrinsics(width=640, height=480)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(640.0, 240.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_경계값_max_유효(self) -> None:
        """x == width-1인 좌표는 유효해야 한다."""
        intrinsics = _make_intrinsics(width=640, height=480)
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([(639.0, 479.0, 0.9)])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0


# ---------------------------------------------------------------------------
# BDD: 깊이 범위 유효성 검사
# ---------------------------------------------------------------------------


class TestDepthDeprojector깊이범위:
    """깊이 유효 범위 검증을 수행한다."""

    def test_너무_가까운_깊이_무효(self) -> None:
        """MIN_VALID_DEPTH 미만 깊이는 invalid이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # 0.05m < MIN_VALID_DEPTH(0.1m)
        depth_map = _make_depth_map(depth_m=0.05)
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_너무_먼_깊이_무효(self) -> None:
        """MAX_VALID_DEPTH 초과 깊이는 invalid이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # 6.0m > MAX_VALID_DEPTH(5.0m)
        depth_map = _make_depth_map(depth_m=6.0)
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 0.0

    def test_유효_범위_내_깊이(self) -> None:
        """유효 범위 내 깊이는 valid이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        depth_map = _make_depth_map(depth_m=1.5)
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0


# ---------------------------------------------------------------------------
# BDD: Depth 맵 차원 처리
# ---------------------------------------------------------------------------


class TestDepthDeprojectorDepth차원:
    """Depth 맵의 다양한 차원 형태를 검증한다."""

    def test_2D_depth_맵_처리(self) -> None:
        """[H, W] 형태 depth 맵을 올바르게 처리해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # [H, W] 형태
        depth_map = np.full((480, 640), 1.5, dtype=np.float32)
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0
        np.testing.assert_almost_equal(result[0, 2], 1.5, decimal=3)

    def test_3D_depth_맵_처리(self) -> None:
        """[H, W, 1] 형태 depth 맵을 올바르게 처리해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # [H, W, 1] 형태 (CaptureOutput.frame_depth 형식)
        depth_map = np.full((480, 640, 1), 1.5, dtype=np.float32)
        keypoints = _make_keypoints([(320.0, 240.0, 0.9)])

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0
        np.testing.assert_almost_equal(result[0, 2], 1.5, decimal=3)


# ---------------------------------------------------------------------------
# BDD: 배치 처리 (17 COCO 키포인트)
# ---------------------------------------------------------------------------


class TestDepthDeprojector배치처리:
    """17개 COCO 키포인트 배치 처리를 검증한다."""

    def test_17개_키포인트_전체_변환(self) -> None:
        """17개 COCO 키포인트가 모두 변환되어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        # 17개 COCO 키포인트 시뮬레이션
        rng = np.random.default_rng(42)
        points = []
        for _ in range(17):
            x = rng.uniform(50, 590)
            y = rng.uniform(50, 430)
            conf = rng.uniform(0.5, 1.0)
            points.append((x, y, conf))

        keypoints = _make_keypoints(points)
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result.shape == (17, 4)
        # 모든 키포인트가 유효 범위 내
        assert np.all(result[:, 3] == 1.0)

    def test_독립적_유효성_판정(self) -> None:
        """각 키포인트별 유효성이 독립적으로 판정되어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)

        keypoints = _make_keypoints([
            (100.0, 100.0, 0.9),   # 유효
            (200.0, 200.0, 0.1),   # 무효 (confidence 낮음)
            (700.0, 240.0, 0.9),   # 무효 (경계 밖)
            (300.0, 300.0, 0.8),   # 유효
        ])
        depth_map = _make_depth_map(depth_m=1.5)

        result = deprojector.deproject(keypoints, depth_map)

        assert result[0, 3] == 1.0  # 유효
        assert result[1, 3] == 0.0  # confidence 미달
        assert result[2, 3] == 0.0  # 경계 밖
        assert result[3, 3] == 1.0  # 유효


# ---------------------------------------------------------------------------
# BDD: 1920x1080 고해상도 테스트
# ---------------------------------------------------------------------------


class TestDepthDeprojector고해상도:
    """1920x1080 고해상도 Depth 맵에서의 동작을 검증한다."""

    def test_1920x1080_기본_파라미터(self) -> None:
        """기본 RealSense 파라미터로 1920x1080 맵 처리를 검증한다."""
        deprojector = DepthDeprojector()  # 기본값 = RealSense D435i

        keypoints = _make_keypoints([(960.0, 540.0, 0.9)])
        depth_map = np.full((1080, 1920), 2.0, dtype=np.float32)

        result = deprojector.deproject(keypoints, depth_map)

        # 주점(960, 540)에서 X=0, Y=0
        np.testing.assert_almost_equal(result[0, 0], 0.0, decimal=3)
        np.testing.assert_almost_equal(result[0, 1], 0.0, decimal=3)
        np.testing.assert_almost_equal(result[0, 2], 2.0, decimal=3)
        assert result[0, 3] == 1.0


# ---------------------------------------------------------------------------
# BDD: repr
# ---------------------------------------------------------------------------


class TestDepthDeprojector표현:
    """DepthDeprojector __repr__을 검증한다."""

    def test_repr_형식(self) -> None:
        """repr에 주요 파라미터가 포함되어야 한다."""
        intrinsics = _make_intrinsics(fx=500.0, fy=500.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)
        r = repr(deprojector)
        assert "500.0" in r
        assert "640x480" in r

    def test_has_realsense_속성(self) -> None:
        """has_realsense 속성이 존재해야 한다."""
        deprojector = DepthDeprojector()
        # pyrealsense2 미설치 환경에서는 False
        assert isinstance(deprojector.has_realsense, bool)
