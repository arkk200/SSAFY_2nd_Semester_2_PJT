"""매장 설치 시 바닥면 캘리브레이션 모듈 (DATA-019-B).

카메라 설치 후 바닥면을 자동 감지하여 평면 방정식을 산출한다.
SVD 기반 최소자승 평면 피팅을 사용하며, 결과를 floor_config.json으로 저장/로드한다.

핵심 알고리즘:
    1. 10개 depth 프레임 평균화 (노이즈 저감)
    2. 하단 20% 영역에서 3D 포인트 추출 (바닥 가능성 높은 영역)
    3. SVD로 최소자승 평면 피팅 -> 법선 벡터 + 오프셋
    4. 카메라 높이 = 원점(카메라)에서 바닥 평면까지 거리

사용법:
    calibrator = FloorCalibration()
    config = calibrator.calibrate(depth_frames, intrinsics)
    calibrator.save(config, Path("floor_config.json"))

참조:
    - DATA-019-A (DepthDeprojector)
    - pipeline/core/types.py (CameraIntrinsics)
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import CameraIntrinsics
except ModuleNotFoundError:
    from pipeline.core.types import CameraIntrinsics

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# 바닥 추출에 사용할 프레임 하단 비율 (하단 20%)
FLOOR_REGION_RATIO = 0.2

# 유효 깊이 최소값 (미터) — 노이즈 필터링
MIN_VALID_DEPTH = 0.1

# 유효 깊이 최대값 (미터) — 범위 초과 필터링
MAX_VALID_DEPTH = 10.0

# 3D 포인트 서브샘플링 스텝 (SVD 성능 최적화)
SUBSAMPLE_STEP = 4


# ---------------------------------------------------------------------------
# FloorCalibration
# ---------------------------------------------------------------------------


class FloorCalibration:
    """매장 설치 시 바닥면 캘리브레이션.

    depth 프레임 시퀀스로부터 바닥 평면 방정식을 추출하고,
    카메라 높이를 계산한다. 결과는 JSON 파일로 저장/로드할 수 있다.

    Attributes:
        config_path: 기본 설정 파일 경로 (None이면 수동 지정 필요)
    """

    def __init__(self, config_path: Path | None = None) -> None:
        """FloorCalibration을 초기화한다.

        Args:
            config_path: floor_config.json 기본 경로. None이면 저장 시 명시적 지정 필요
        """
        self._config_path = config_path
        self._config: dict | None = None

        if config_path is not None and config_path.exists():
            self._config = self.load(config_path)
            logger.info("바닥면 설정 로드 완료", path=str(config_path))
        else:
            logger.info("FloorCalibration 초기화 (설정 없음)")

    def calibrate(
        self,
        depth_frames: list[np.ndarray],
        intrinsics: CameraIntrinsics,
    ) -> dict:
        """depth 프레임 시퀀스로부터 바닥면 캘리브레이션을 수행한다.

        처리 순서:
            1. 프레임 평균화 (노이즈 저감)
            2. 하단 20% 영역 3D 포인트 추출
            3. SVD 최소자승 평면 피팅
            4. 법선 방향 정규화 (카메라 방향으로)
            5. 카메라 높이 계산

        Args:
            depth_frames: depth 프레임 리스트 [H, W] float32, 미터 단위
            intrinsics: 카메라 내부 파라미터

        Returns:
            캘리브레이션 결과 딕셔너리:
                {"normal": [a, b, c], "d": float, "camera_height": float}

        Raises:
            ValueError: depth 프레임이 비어있거나 유효 포인트가 부족한 경우
        """
        if not depth_frames:
            msg = "depth 프레임 리스트가 비어있습니다"
            raise ValueError(msg)

        logger.info("바닥면 캘리브레이션 시작", num_frames=len(depth_frames))

        # 1단계: 프레임 평균화
        avg_depth = self._average_frames(depth_frames)

        # 2단계: 하단 20% 영역 3D 포인트 추출
        points_3d = self._extract_floor_points(avg_depth, intrinsics)

        if points_3d.shape[0] < 3:
            msg = "평면 피팅에 필요한 유효 3D 포인트가 부족합니다 (최소 3개)"
            raise ValueError(msg)

        logger.debug("바닥 영역 3D 포인트 추출 완료", num_points=points_3d.shape[0])

        # 3단계: SVD 평면 피팅
        normal, d = self._fit_plane_svd(points_3d)

        # 4단계: 법선 방향 정규화
        # 카메라(원점)에서 바닥으로 향하는 방향이 되도록 보정
        # 원점에서 평면까지 거리가 양수가 되도록 법선 방향 조정
        origin_dist = self.point_to_plane_distance(
            np.array([0.0, 0.0, 0.0]), normal, d
        )
        if origin_dist < 0:
            normal = -normal
            d = -d

        # 5단계: 카메라 높이 계산 (원점에서 바닥 평면까지 거리)
        camera_height = abs(
            self.point_to_plane_distance(np.array([0.0, 0.0, 0.0]), normal, d)
        )

        config = {
            "normal": normal.tolist(),
            "d": float(d),
            "camera_height": float(camera_height),
        }

        self._config = config

        logger.info(
            "바닥면 캘리브레이션 완료",
            normal=config["normal"],
            d=config["d"],
            camera_height=config["camera_height"],
        )

        return config

    def save(self, config: dict, path: Path) -> None:
        """캘리브레이션 결과를 JSON 파일로 저장한다.

        Args:
            config: 캘리브레이션 결과 딕셔너리
            path: 저장할 파일 경로
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

        logger.info("캘리브레이션 결과 저장 완료", path=str(path))

    def load(self, path: Path) -> dict:
        """JSON 파일에서 캘리브레이션 결과를 로드한다.

        Args:
            path: 로드할 파일 경로

        Returns:
            캘리브레이션 결과 딕셔너리

        Raises:
            FileNotFoundError: 파일이 존재하지 않는 경우
            ValueError: 필수 키(normal, d, camera_height)가 누락된 경우
        """
        if not path.exists():
            msg = f"캘리브레이션 파일을 찾을 수 없습니다: {path}"
            raise FileNotFoundError(msg)

        with open(path, encoding="utf-8") as f:
            config = json.load(f)

        required_keys = {"normal", "d", "camera_height"}
        missing = required_keys - config.keys()
        if missing:
            msg = f"캘리브레이션 파일에 필수 키가 누락되었습니다: {missing}"
            raise ValueError(msg)

        logger.info("캘리브레이션 결과 로드 완료", path=str(path))
        return config

    @staticmethod
    def point_to_plane_distance(
        point: np.ndarray,
        normal: np.ndarray,
        d: float,
    ) -> float:
        """점에서 평면까지의 부호 있는 거리를 계산한다.

        평면 방정식: n dot x + d = 0
        부호 있는 거리: (n dot point + d) / ||n||

        Args:
            point: 3D 점 좌표 [3]
            normal: 평면 법선 벡터 [3]
            d: 평면 오프셋

        Returns:
            부호 있는 거리 (양수: 법선 방향, 음수: 반대 방향)
        """
        norm_len = float(np.linalg.norm(normal))
        if norm_len < 1e-10:
            return 0.0
        return float((np.dot(normal, point) + d) / norm_len)

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _average_frames(self, depth_frames: list[np.ndarray]) -> np.ndarray:
        """depth 프레임들을 평균화하여 노이즈를 저감한다.

        0인 깊이는 평균 계산에서 제외한다.

        Args:
            depth_frames: depth 프레임 리스트 [H, W] float32

        Returns:
            평균화된 depth 맵 [H, W] float32

        Raises:
            ValueError: 프레임 형상이 일치하지 않는 경우
        """
        shapes = {f.shape for f in depth_frames}
        if len(shapes) > 1:
            msg = f"depth 프레임 형상이 일치하지 않습니다: {shapes}"
            raise ValueError(msg)

        stacked = np.stack(depth_frames, axis=0)  # [N, H, W]
        # 0이 아닌 값만 평균
        valid_mask = stacked > 0
        valid_counts = valid_mask.sum(axis=0)  # [H, W]

        # 0으로 나누기 방지
        safe_counts = np.maximum(valid_counts, 1)
        avg = (stacked * valid_mask).sum(axis=0) / safe_counts

        return avg.astype(np.float32)

    def _extract_floor_points(
        self,
        depth_map: np.ndarray,
        intrinsics: CameraIntrinsics,
    ) -> np.ndarray:
        """depth 맵의 하단 영역에서 3D 포인트를 추출한다.

        하단 FLOOR_REGION_RATIO(20%) 영역에서 유효 depth 픽셀을
        3D 좌표로 역투영한다.

        Args:
            depth_map: 평균화된 depth 맵 [H, W] float32 (미터)
            intrinsics: 카메라 내부 파라미터

        Returns:
            3D 포인트 배열 [N, 3] float32
        """
        h, w = depth_map.shape[:2]
        floor_start_row = int(h * (1.0 - FLOOR_REGION_RATIO))

        # 서브샘플링된 행/열 인덱스 생성
        floor_rows = np.arange(floor_start_row, h, SUBSAMPLE_STEP)
        floor_cols = np.arange(0, w, SUBSAMPLE_STEP)
        row_grid, col_grid = np.meshgrid(floor_rows, floor_cols, indexing="ij")

        v_coords = row_grid.ravel()
        u_coords = col_grid.ravel()
        depths = depth_map[v_coords, u_coords]

        # 유효 깊이 필터링
        valid = (depths > MIN_VALID_DEPTH) & (depths < MAX_VALID_DEPTH)
        v_valid = v_coords[valid].astype(np.float64)
        u_valid = u_coords[valid].astype(np.float64)
        d_valid = depths[valid].astype(np.float64)

        if len(d_valid) == 0:
            return np.zeros((0, 3), dtype=np.float32)

        # 핀홀 모델 역투영
        x_3d = (u_valid - intrinsics.cx) * d_valid / intrinsics.fx
        y_3d = (v_valid - intrinsics.cy) * d_valid / intrinsics.fy
        z_3d = d_valid

        points = np.stack([x_3d, y_3d, z_3d], axis=1).astype(np.float32)

        return points

    @staticmethod
    def _fit_plane_svd(points: np.ndarray) -> tuple[np.ndarray, float]:
        """SVD로 3D 포인트 집합에 최소자승 평면을 피팅한다.

        평면 방정식: n dot x + d = 0
        SVD의 마지막 오른쪽 특이벡터가 법선 벡터가 된다.

        Args:
            points: 3D 포인트 배열 [N, 3]

        Returns:
            (normal, d) 튜플
                normal: 단위 법선 벡터 [3]
                d: 평면 오프셋
        """
        centroid = points.mean(axis=0).astype(np.float64)
        centered = points.astype(np.float64) - centroid

        _, _, vt = np.linalg.svd(centered)
        normal = vt[-1]  # 최소 특이값에 대응하는 방향 = 법선

        # 단위 벡터 정규화
        norm_len = float(np.linalg.norm(normal))
        if norm_len > 1e-10:
            normal = normal / norm_len

        # d = -n dot centroid
        d = float(-np.dot(normal, centroid))

        return normal, d

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def config(self) -> dict | None:
        """현재 캘리브레이션 결과를 반환한다."""
        return self._config

    @property
    def config_path(self) -> Path | None:
        """기본 설정 파일 경로를 반환한다."""
        return self._config_path

    def __repr__(self) -> str:
        has_config = self._config is not None
        return f"FloorCalibration(has_config={has_config}, path={self._config_path})"
