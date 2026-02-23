"""Depth 기반 실시간 키 추정 모듈 (DATA-019-B).

바닥면 캘리브레이션 결과와 depth 맵을 사용하여 인물의 키를 실시간으로 추정한다.
인물 바운딩 박스 내 실루엣 최상단 픽셀을 3D 역투영하고,
바닥 평면까지 수직 거리를 계산하여 키를 산출한다.

EMA(지수 이동 평균)와 이상치 필터링으로 프레임 간 안정성을 확보한다.

핵심 알고리즘:
    1. bbox 내 depth 영역 추출
    2. 유효 depth가 있는 최상단 행 탐색 (머리 꼭대기)
    3. 최상단 행의 중앙 픽셀 -> 3D 역투영
    4. 머리 3D 좌표 -> 바닥 평면 수직 거리 = height_raw
    5. EMA + 이상치 필터 -> 안정화된 키

사용법:
    estimator = HeightEstimator(floor_config, intrinsics)
    height = estimator.estimate(depth_map, bbox)
    stable = estimator.stable_height_cm  # EMA 안정화된 cm 값

참조:
    - DATA-019-A (DepthDeprojector)
    - DATA-019-B (FloorCalibration)
    - pipeline/core/types.py (CameraIntrinsics)
"""

from __future__ import annotations

from collections import deque

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import CameraIntrinsics
except ModuleNotFoundError:
    from pipeline.core.types import CameraIntrinsics

try:
    from vision.calibration import FloorCalibration
except ModuleNotFoundError:
    from pipeline.vision.calibration import FloorCalibration

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# 유효 깊이 최소값 (미터)
MIN_VALID_DEPTH = 0.1

# 유효 깊이 최대값 (미터)
MAX_VALID_DEPTH = 10.0

# 합리적인 인체 키 범위 (미터)
MIN_HEIGHT_M = 0.3
MAX_HEIGHT_M = 2.5

# EMA 수렴 판정에 사용할 히스토리 길이
CONVERGENCE_WINDOW = 30

# 수렴 판정 표준편차 임계값 (cm)
CONVERGENCE_STD_THRESHOLD_CM = 0.5


# ---------------------------------------------------------------------------
# HeightStabilizer
# ---------------------------------------------------------------------------


class HeightStabilizer:
    """EMA + 이상치 필터로 키 추정값을 안정화한다.

    지수 이동 평균(EMA)을 사용하여 프레임 간 노이즈를 줄이고,
    이상치 필터링으로 급격한 변화를 무시한다.

    Attributes:
        alpha: EMA 계수 (0~1, 클수록 최신값 가중치 높음)
        outlier_threshold_cm: 이상치 판정 임계값 (cm)
    """

    def __init__(
        self,
        alpha: float = 0.1,
        outlier_threshold_cm: float = 5.0,
    ) -> None:
        """HeightStabilizer를 초기화한다.

        Args:
            alpha: EMA 계수 (기본 0.1)
            outlier_threshold_cm: 이상치 필터링 임계값 cm (기본 5.0cm)
        """
        self._alpha = alpha
        self._outlier_threshold_cm = outlier_threshold_cm
        self._ema_value: float | None = None
        self._history: deque[float] = deque(maxlen=CONVERGENCE_WINDOW)

    def update(self, height_cm: float) -> float:
        """새로운 키 추정값으로 EMA를 업데이트한다.

        이상치 판정: |new - ema| > outlier_threshold_cm 이면 무시
        첫 번째 값은 이상치 판정 없이 EMA 초기값으로 설정한다.

        Args:
            height_cm: 새로운 키 추정값 (cm)

        Returns:
            업데이트된 EMA 값 (cm)
        """
        if self._ema_value is None:
            # 최초 값은 무조건 수용
            self._ema_value = height_cm
            self._history.append(height_cm)
            return self._ema_value

        # 이상치 필터링
        diff = abs(height_cm - self._ema_value)
        if diff > self._outlier_threshold_cm:
            logger.debug(
                "키 추정 이상치 무시",
                new_cm=height_cm,
                ema_cm=self._ema_value,
                diff_cm=diff,
            )
            return self._ema_value

        # EMA 업데이트
        self._ema_value = self._alpha * height_cm + (1.0 - self._alpha) * self._ema_value
        self._history.append(self._ema_value)

        return self._ema_value

    @property
    def value(self) -> float | None:
        """현재 EMA 값을 반환한다 (cm)."""
        return self._ema_value

    @property
    def is_converged(self) -> bool:
        """EMA가 수렴했는지 판정한다.

        최근 CONVERGENCE_WINDOW(30)프레임의 표준편차가
        CONVERGENCE_STD_THRESHOLD_CM(0.5cm) 미만이면 수렴으로 판정한다.

        Returns:
            수렴 여부
        """
        if len(self._history) < CONVERGENCE_WINDOW:
            return False
        std = float(np.std(list(self._history)))
        return std < CONVERGENCE_STD_THRESHOLD_CM

    def reset(self) -> None:
        """내부 상태를 초기화한다."""
        self._ema_value = None
        self._history.clear()
        logger.debug("HeightStabilizer 리셋 완료")

    def __repr__(self) -> str:
        return (
            f"HeightStabilizer(alpha={self._alpha}, "
            f"outlier_threshold_cm={self._outlier_threshold_cm}, "
            f"ema={self._ema_value})"
        )


# ---------------------------------------------------------------------------
# HeightEstimator
# ---------------------------------------------------------------------------


class HeightEstimator:
    """Depth 기반 실시간 키 추정기.

    바닥면 캘리브레이션 결과와 카메라 내부 파라미터를 사용하여
    depth 맵 + 인물 bbox로부터 키를 추정한다.

    Attributes:
        floor_config: 바닥면 캘리브레이션 결과 딕셔너리
        intrinsics: 카메라 내부 파라미터
    """

    def __init__(
        self,
        floor_config: dict,
        intrinsics: CameraIntrinsics,
        *,
        stabilizer_alpha: float = 0.1,
        stabilizer_outlier_cm: float = 5.0,
    ) -> None:
        """HeightEstimator를 초기화한다.

        Args:
            floor_config: 바닥면 캘리브레이션 결과
                {"normal": [a, b, c], "d": float, "camera_height": float}
            intrinsics: 카메라 내부 파라미터
            stabilizer_alpha: EMA 계수
            stabilizer_outlier_cm: 이상치 필터 임계값 (cm)
        """
        self._floor_normal = np.array(floor_config["normal"], dtype=np.float64)
        self._floor_d = float(floor_config["d"])
        self._camera_height = float(floor_config["camera_height"])
        self._intrinsics = intrinsics

        self._stabilizer = HeightStabilizer(
            alpha=stabilizer_alpha,
            outlier_threshold_cm=stabilizer_outlier_cm,
        )

        logger.info(
            "HeightEstimator 초기화 완료",
            floor_normal=floor_config["normal"],
            floor_d=self._floor_d,
            camera_height=self._camera_height,
        )

    def estimate(
        self,
        depth_map: np.ndarray,
        bbox: np.ndarray,
    ) -> float | None:
        """depth 맵과 인물 bbox로부터 키를 추정한다.

        처리 순서:
            1. bbox 클리핑 및 유효성 검증
            2. bbox 내 depth 영역 추출
            3. 유효 depth 최상단 행 탐색 (머리 꼭대기)
            4. 최상단 행의 중앙 픽셀 -> 3D 역투영
            5. 머리 3D 좌표 -> 바닥 평면 수직 거리 = height_raw
            6. EMA 안정화

        Args:
            depth_map: depth 맵 [H, W] float32, 미터 단위
            bbox: 인물 바운딩 박스 [x1, y1, x2, y2]

        Returns:
            키 추정값 (미터) 또는 None (추정 불가 시)
        """
        h, w = depth_map.shape[:2]

        # bbox 정수 변환 및 클리핑
        x1 = int(max(0, bbox[0]))
        y1 = int(max(0, bbox[1]))
        x2 = int(min(w, bbox[2]))
        y2 = int(min(h, bbox[3]))

        # bbox 유효성 검증
        if x1 >= x2 or y1 >= y2:
            logger.debug("무효한 bbox — 키 추정 불가", bbox=bbox.tolist())
            return None

        # bbox 내 depth 영역 추출
        roi_depth = depth_map[y1:y2, x1:x2]

        # 유효 depth 마스크
        valid_mask = (roi_depth > MIN_VALID_DEPTH) & (roi_depth < MAX_VALID_DEPTH)

        # 유효 depth가 있는 행 탐색
        row_has_valid = valid_mask.any(axis=1)

        if not row_has_valid.any():
            logger.debug("bbox 내 유효 depth 없음 — 키 추정 불가")
            return None

        # 최상단 유효 행 인덱스 (bbox 내부 기준)
        top_row_local = int(np.argmax(row_has_valid))

        # 최상단 행에서 유효 depth 픽셀의 중앙 열 찾기
        top_row_mask = valid_mask[top_row_local]
        valid_cols = np.where(top_row_mask)[0]

        if len(valid_cols) == 0:
            return None

        # 중앙 열 선택
        mid_col_local = valid_cols[len(valid_cols) // 2]

        # 원본 이미지 기준 좌표
        head_u = float(x1 + mid_col_local)
        head_v = float(y1 + top_row_local)
        head_depth = float(roi_depth[top_row_local, mid_col_local])

        # 핀홀 모델 역투영 -> 3D 좌표
        head_x = (head_u - self._intrinsics.cx) * head_depth / self._intrinsics.fx
        head_y = (head_v - self._intrinsics.cy) * head_depth / self._intrinsics.fy
        head_z = head_depth

        head_3d = np.array([head_x, head_y, head_z], dtype=np.float64)

        # 머리 꼭대기에서 바닥 평면까지 수직 거리
        head_to_floor = abs(
            FloorCalibration.point_to_plane_distance(
                head_3d, self._floor_normal, self._floor_d
            )
        )

        # 합리적 범위 검증
        if head_to_floor < MIN_HEIGHT_M or head_to_floor > MAX_HEIGHT_M:
            logger.debug(
                "추정 키가 합리적 범위 밖",
                height_m=head_to_floor,
            )
            return None

        # EMA 안정화 (cm 단위)
        height_cm = head_to_floor * 100.0
        self._stabilizer.update(height_cm)

        logger.debug(
            "키 추정 완료",
            height_raw_m=head_to_floor,
            height_ema_cm=self._stabilizer.value,
        )

        return head_to_floor

    @property
    def stable_height_cm(self) -> float | None:
        """EMA 안정화된 키 (cm 단위)를 반환한다.

        Returns:
            안정화된 키 (cm) 또는 None (아직 추정값 없음)
        """
        return self._stabilizer.value

    @property
    def is_converged(self) -> bool:
        """키 추정이 수렴했는지 반환한다."""
        return self._stabilizer.is_converged

    @property
    def stabilizer(self) -> HeightStabilizer:
        """내부 HeightStabilizer를 반환한다."""
        return self._stabilizer

    def reset(self) -> None:
        """내부 상태를 리셋한다."""
        self._stabilizer.reset()
        logger.debug("HeightEstimator 리셋 완료")

    def __repr__(self) -> str:
        return (
            f"HeightEstimator("
            f"camera_height={self._camera_height:.3f}m, "
            f"stable_height_cm={self.stable_height_cm})"
        )
