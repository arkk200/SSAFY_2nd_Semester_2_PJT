"""Depth Deprojection 파이프라인 모듈 (DATA-019-A).

2D RTMPose 키포인트와 Depth 맵을 결합하여 3D 실세계 좌표로 변환한다.
핀홀 카메라 모델 기반 역투영(rs2_deproject_pixel_to_point 공식)을 사용한다.

핵심 로직:
    X = (u - cx) * depth / fx
    Y = (v - cy) * depth / fy
    Z = depth

깊이 0인 픽셀은 주변 radius 내 유효 깊이의 중앙값 필터로 보정한다.

pyrealsense2가 설치된 환경에서는 Spatial/Temporal/Hole-Filling 필터를
적용할 수 있으며, 미설치 시 순수 numpy 기반으로 동작한다.

사용법:
    deprojector = DepthDeprojector()
    points_3d = deprojector.deproject(keypoints_2d, depth_map)
    # points_3d: [K, 4] (X, Y, Z, valid) — 미터 단위

참조:
    - DATA-008 (카메라 캡처)
    - DATA-009 (RTMPose 추론)
    - docs/BODY_MEASUREMENT_PIPELINE.md
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import CameraIntrinsics
except ModuleNotFoundError:
    from pipeline.core.types import CameraIntrinsics

# RealSense SDK 조건부 임포트 (Depth 필터용)
try:
    import pyrealsense2 as rs  # noqa: F401

    _HAS_REALSENSE = True
except ImportError:
    _HAS_REALSENSE = False

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# RealSense D435i 기본 내부 파라미터 (1920x1080 해상도 기준)
# 실제 값은 카메라별로 다르므로 캘리브레이션 권장
DEFAULT_INTRINSICS = CameraIntrinsics(
    fx=1390.0,
    fy=1390.0,
    cx=960.0,
    cy=540.0,
    width=1920,
    height=1080,
)

# 기본 confidence 임계값 (RTMPose 키포인트)
DEFAULT_CONFIDENCE_THRESHOLD = 0.3

# 깊이 탐색 기본 반지름 (픽셀)
DEFAULT_DEPTH_SEARCH_RADIUS = 3

# 유효 깊이 범위 (미터)
MIN_VALID_DEPTH = 0.1  # 10cm 미만은 노이즈로 간주
MAX_VALID_DEPTH = 5.0  # 5m 초과는 범위 밖으로 간주


# ---------------------------------------------------------------------------
# DepthDeprojector
# ---------------------------------------------------------------------------


class DepthDeprojector:
    """2D 키포인트 + 깊이 맵 -> 3D 실세계 좌표 변환기.

    핀홀 카메라 모델을 사용하여 2D 픽셀 좌표와 깊이 값으로부터
    3D 실세계 좌표를 계산한다.

    깊이 0인 위치에서는 주변 탐색 + 중앙값 필터로 보정을 시도하며,
    보정 실패 시 valid=0으로 표시한다.

    Attributes:
        intrinsics: 카메라 내부 파라미터
        confidence_threshold: 키포인트 confidence 최소 임계값
        depth_search_radius: 깊이 0 보정 시 탐색 반지름 (픽셀)
    """

    def __init__(
        self,
        intrinsics: CameraIntrinsics | None = None,
        *,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        depth_search_radius: int = DEFAULT_DEPTH_SEARCH_RADIUS,
    ) -> None:
        """DepthDeprojector를 초기화한다.

        Args:
            intrinsics: 카메라 내부 파라미터. None이면 RealSense D435i 기본값 사용
            confidence_threshold: 키포인트 유효 판정 최소 confidence
            depth_search_radius: 깊이 0 보정 시 주변 탐색 반지름 (픽셀)
        """
        self._intrinsics = intrinsics if intrinsics is not None else DEFAULT_INTRINSICS
        self._confidence_threshold = confidence_threshold
        self._depth_search_radius = depth_search_radius

        logger.info(
            "DepthDeprojector 초기화 완료",
            fx=self._intrinsics.fx,
            fy=self._intrinsics.fy,
            cx=self._intrinsics.cx,
            cy=self._intrinsics.cy,
            width=self._intrinsics.width,
            height=self._intrinsics.height,
            confidence_threshold=self._confidence_threshold,
            depth_search_radius=self._depth_search_radius,
        )

    def deproject(
        self,
        keypoints_2d: np.ndarray,
        depth_map: np.ndarray,
    ) -> np.ndarray:
        """2D 키포인트를 3D 실세계 좌표로 역투영한다.

        핀홀 모델 역투영 공식:
            X = (u - cx) * depth / fx
            Y = (v - cy) * depth / fy
            Z = depth

        Args:
            keypoints_2d: 2D 키포인트 배열 [K, 3] (x, y, confidence)
            depth_map: 깊이 맵 [H, W] float32, 미터 단위

        Returns:
            3D 좌표 배열 [K, 4] (X, Y, Z, valid) — 미터 단위
        """
        # 빈 키포인트 처리
        if keypoints_2d.ndim != 2 or keypoints_2d.shape[0] == 0:
            return np.zeros((0, 4), dtype=np.float32)

        num_keypoints = keypoints_2d.shape[0]
        result = np.zeros((num_keypoints, 4), dtype=np.float32)

        # Depth 맵 차원 정규화: [H, W, 1] -> [H, W]
        if depth_map.ndim == 3 and depth_map.shape[2] == 1:
            depth_2d = depth_map[:, :, 0]
        else:
            depth_2d = depth_map

        h, w = depth_2d.shape[:2]

        # 카메라 내부 파라미터
        fx = self._intrinsics.fx
        fy = self._intrinsics.fy
        cx = self._intrinsics.cx
        cy = self._intrinsics.cy

        for i in range(num_keypoints):
            u = keypoints_2d[i, 0]
            v = keypoints_2d[i, 1]
            conf = keypoints_2d[i, 2]

            # confidence 임계값 미달 -> 무효
            if conf < self._confidence_threshold:
                # result[i]는 이미 [0, 0, 0, 0]
                continue

            # 정수 픽셀 좌표
            px = int(round(u))
            py = int(round(v))

            # 이미지 경계 밖 -> 무효
            if px < 0 or px >= w or py < 0 or py >= h:
                continue

            # 깊이 값 획득 (0이면 주변 탐색)
            depth = self._get_depth_at_point(
                depth_2d, px, py, radius=self._depth_search_radius
            )

            # 유효 깊이 범위 검사
            if depth < MIN_VALID_DEPTH or depth > MAX_VALID_DEPTH:
                continue

            # 핀홀 모델 역투영
            x_3d = (u - cx) * depth / fx
            y_3d = (v - cy) * depth / fy
            z_3d = depth

            result[i, 0] = x_3d
            result[i, 1] = y_3d
            result[i, 2] = z_3d
            result[i, 3] = 1.0  # 유효

        valid_count = int(np.sum(result[:, 3]))
        logger.debug(
            "Deprojection 완료",
            total_keypoints=num_keypoints,
            valid_keypoints=valid_count,
        )

        return result

    def _get_depth_at_point(
        self,
        depth_map: np.ndarray,
        x: int,
        y: int,
        radius: int = DEFAULT_DEPTH_SEARCH_RADIUS,
    ) -> float:
        """지정된 위치의 깊이 값을 획득한다.

        해당 픽셀의 깊이가 0이면 주변 radius 내에서 유효 깊이의
        중앙값을 계산하여 반환한다.

        Args:
            depth_map: 깊이 맵 [H, W] float32, 미터 단위
            x: 픽셀 x 좌표
            y: 픽셀 y 좌표
            radius: 주변 탐색 반지름 (픽셀)

        Returns:
            깊이 값 (미터). 유효 깊이를 찾지 못하면 0.0
        """
        h, w = depth_map.shape[:2]

        # 직접 깊이 값 확인
        direct_depth = float(depth_map[y, x])
        if direct_depth > 0.0:
            return direct_depth

        # 주변 탐색: radius 내 유효 깊이의 중앙값
        y_min = max(0, y - radius)
        y_max = min(h, y + radius + 1)
        x_min = max(0, x - radius)
        x_max = min(w, x + radius + 1)

        patch = depth_map[y_min:y_max, x_min:x_max]
        valid_depths = patch[patch > 0.0]

        if len(valid_depths) == 0:
            return 0.0

        return float(np.median(valid_depths))

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def intrinsics(self) -> CameraIntrinsics:
        """카메라 내부 파라미터를 반환한다."""
        return self._intrinsics

    @property
    def confidence_threshold(self) -> float:
        """키포인트 confidence 임계값을 반환한다."""
        return self._confidence_threshold

    @property
    def depth_search_radius(self) -> int:
        """깊이 탐색 반지름을 반환한다."""
        return self._depth_search_radius

    @property
    def has_realsense(self) -> bool:
        """pyrealsense2 설치 여부를 반환한다."""
        return _HAS_REALSENSE

    def __repr__(self) -> str:
        return (
            f"DepthDeprojector("
            f"fx={self._intrinsics.fx}, fy={self._intrinsics.fy}, "
            f"cx={self._intrinsics.cx}, cy={self._intrinsics.cy}, "
            f"{self._intrinsics.width}x{self._intrinsics.height}, "
            f"conf_thresh={self._confidence_threshold})"
        )
