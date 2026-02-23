"""Body State Estimator 모듈 (DATA-014).

2D RTMPose 키포인트와 깊이 정보를 결합하여 3D 신체 상태(BodyState)를 추정한다.
관절 위치, 속도, 동작 크기(motion_amplitude)를 프레임 단위로 산출한다.

핵심 로직:
    1. 2D 키포인트 + depth → 3D 관절 위치 (DepthDeprojector)
    2. 이전 프레임과의 차분 → 관절 속도
    3. 속도 L2 norm → motion_amplitude [0, 1]
    4. BodyState 구성 후 반환

Depth 맵이 없는 환경에서는 2D 키포인트만으로 폴백 동작한다.
(x_pixel, y_pixel, 0.0) 형태로 3D 좌표를 구성한다.

사용법:
    estimator = BodyStateEstimator()
    body_state = estimator.update(vision_output, depth_map)

참조:
    - DATA-009 (RTMPose 추론)
    - DATA-012 (RealSense 깊이 카메라)
    - DATA-019-A (Depth Deprojection)
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

try:
    from core.types import BodyState, VisionOutput
except ModuleNotFoundError:
    from pipeline.core.types import BodyState, VisionOutput

try:
    from vision.depth_deprojection import DepthDeprojector
except ModuleNotFoundError:
    from pipeline.vision.depth_deprojection import DepthDeprojector

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# COCO 17 관절 기본 키포인트 수
NUM_KEYPOINTS = 17

# 기본 FPS (속도 계산 시 dt = 1/fps)
DEFAULT_FPS = 30.0

# motion_amplitude 정규화 기준 최대 속도 (m/s)
# 활발한 동작 시 관절 속도 상한 근사값
DEFAULT_MAX_VELOCITY = 2.0

# 인물 검출 최소 confidence 임계값
MIN_DETECTION_CONFIDENCE = 0.1


# ---------------------------------------------------------------------------
# BodyStateEstimator
# ---------------------------------------------------------------------------


class BodyStateEstimator:
    """2D 키포인트와 깊이 정보로 3D 신체 상태를 추정한다.

    VisionOutput(2D 키포인트)과 선택적 Depth 맵을 입력받아
    3D 관절 위치, 속도, motion_amplitude를 포함한 BodyState를 산출한다.

    프레임 간 시간 차분(dt)을 이용하여 관절 속도를 계산하며,
    속도의 L2 norm 평균으로 motion_amplitude를 정규화한다.

    Attributes:
        deprojector: Depth 역투영기 (없으면 2D 폴백)
        fps: 기본 FPS (dt 계산 기본값)
        max_velocity: motion_amplitude 정규화 기준 최대 속도
    """

    def __init__(
        self,
        deprojector: DepthDeprojector | None = None,
        floor_config: dict[str, float] | None = None,
        *,
        fps: float = DEFAULT_FPS,
        max_velocity: float = DEFAULT_MAX_VELOCITY,
    ) -> None:
        """BodyStateEstimator를 초기화한다.

        Args:
            deprojector: Depth 역투영기. None이면 2D 키포인트만 사용
            floor_config: 바닥면 설정 (향후 확장용, 현재 미사용)
            fps: 기본 FPS (속도 계산 시 dt = 1/fps)
            max_velocity: motion_amplitude 정규화 기준 최대 속도 (m/s)
        """
        self._deprojector = deprojector
        self._floor_config = floor_config or {}
        self._fps = fps
        self._max_velocity = max_velocity

        # 이전 프레임 상태
        self._prev_positions: np.ndarray | None = None
        self._prev_timestamp: float | None = None
        self._initialized = False

        logger.info(
            "BodyStateEstimator 초기화 완료",
            has_deprojector=deprojector is not None,
            fps=fps,
            max_velocity=max_velocity,
        )

    def update(
        self,
        vision_output: VisionOutput,
        depth_map: np.ndarray | None = None,
    ) -> BodyState:
        """VisionOutput과 깊이 정보로 BodyState를 갱신한다.

        1. 인물 검출 여부 판정
        2. 2D 키포인트 + depth → 3D 관절 위치
        3. 이전 프레임과의 차분 → 관절 속도
        4. 속도 L2 norm → motion_amplitude [0, 1]
        5. BodyState 구성 후 반환

        Args:
            vision_output: 비전 추정 결과 (VisionOutput)
            depth_map: 깊이 맵 [H, W] float32 (미터 단위). None이면 2D 폴백

        Returns:
            BodyState: 3D 신체 상태
        """
        current_time = time.monotonic()

        # 인물 미검출 시 빈 BodyState 반환
        if not self._is_person_detected(vision_output):
            logger.debug("인물 미검출 — 빈 BodyState 반환")
            return self._empty_body_state(current_time)

        # 2D 키포인트 → numpy 변환
        keypoints_2d = self._extract_keypoints(vision_output)
        num_kpts = keypoints_2d.shape[0]

        # 3D 관절 위치 추정
        positions_3d = self._estimate_3d_positions(keypoints_2d, depth_map)

        # 관절 속도 계산
        velocities, dt = self._compute_velocities(positions_3d, current_time)

        # motion_amplitude 계산
        amplitude = self._compute_motion_amplitude(velocities)

        # 상태 갱신
        self._prev_positions = positions_3d.copy()
        self._prev_timestamp = current_time
        self._initialized = True

        body_state = BodyState(
            joint_positions=positions_3d,
            joint_velocities=velocities,
            motion_amplitude=amplitude,
            person_detected=True,
            timestamp=current_time,
        )

        logger.debug(
            "BodyState 갱신 완료",
            num_joints=num_kpts,
            motion_amplitude=round(amplitude, 4),
            has_depth=depth_map is not None,
        )

        return body_state

    def reset(self) -> None:
        """추정기 상태를 초기화한다.

        이전 프레임 정보를 모두 삭제하여
        다음 update()에서 첫 프레임처럼 동작하게 한다.
        """
        self._prev_positions = None
        self._prev_timestamp = None
        self._initialized = False
        logger.info("BodyStateEstimator 상태 리셋")

    @property
    def is_initialized(self) -> bool:
        """최소 1프레임 이상 처리되었는지 여부를 반환한다."""
        return self._initialized

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _is_person_detected(self, vision_output: VisionOutput) -> bool:
        """VisionOutput에서 인물 검출 여부를 판정한다.

        confidence가 임계값 이상이고 키포인트가 존재하면 검출로 판정한다.

        Args:
            vision_output: 비전 추정 결과

        Returns:
            인물 검출 여부
        """
        if vision_output.confidence < MIN_DETECTION_CONFIDENCE:
            return False

        keypoints = np.asarray(vision_output.keypoints_2d)
        return keypoints.ndim == 2 and keypoints.shape[0] > 0

    def _extract_keypoints(self, vision_output: VisionOutput) -> np.ndarray:
        """VisionOutput에서 2D 키포인트를 numpy 배열로 추출한다.

        Args:
            vision_output: 비전 추정 결과

        Returns:
            [K, 3] float32 키포인트 배열 (x, y, confidence)
        """
        keypoints = np.asarray(vision_output.keypoints_2d, dtype=np.float32)
        return keypoints

    def _estimate_3d_positions(
        self,
        keypoints_2d: np.ndarray,
        depth_map: np.ndarray | None,
    ) -> np.ndarray:
        """2D 키포인트를 3D 관절 위치로 변환한다.

        DepthDeprojector가 있고 depth_map이 제공되면 역투영을 수행한다.
        그렇지 않으면 (x_pixel, y_pixel, 0.0) 형태로 폴백한다.

        Args:
            keypoints_2d: 2D 키포인트 [K, 3] (x, y, confidence)
            depth_map: 깊이 맵 또는 None

        Returns:
            [K, 3] float32 3D 좌표 배열 (미터 단위 또는 픽셀+0)
        """
        num_kpts = keypoints_2d.shape[0]

        # Depth 역투영 경로
        if self._deprojector is not None and depth_map is not None:
            result_4d = self._deprojector.deproject(keypoints_2d, depth_map)
            # [K, 4] (X, Y, Z, valid) → [K, 3] (X, Y, Z)
            positions_3d = result_4d[:, :3].copy()

            # valid=0인 관절은 (0, 0, 0)으로 유지 (이미 0)
            return positions_3d

        # Depth 없음: 2D 폴백 (x_pixel, y_pixel, 0.0)
        positions_3d = np.zeros((num_kpts, 3), dtype=np.float32)
        positions_3d[:, 0] = keypoints_2d[:, 0]  # x
        positions_3d[:, 1] = keypoints_2d[:, 1]  # y
        # z = 0.0 (이미 0)

        return positions_3d

    def _compute_velocities(
        self,
        current_positions: np.ndarray,
        current_time: float,
    ) -> tuple[np.ndarray, float]:
        """이전 프레임과의 차분으로 관절 속도를 계산한다.

        첫 프레임이거나 이전 위치가 없으면 속도 = 0.

        Args:
            current_positions: 현재 3D 관절 위치 [K, 3]
            current_time: 현재 시각 (초)

        Returns:
            (velocities, dt) 튜플
            - velocities: [K, 3] 관절 속도 (m/s 또는 pixel/s)
            - dt: 프레임 간 시간 차이 (초)
        """
        num_kpts = current_positions.shape[0]

        # 첫 프레임: 속도 = 0
        if self._prev_positions is None or self._prev_timestamp is None:
            return np.zeros((num_kpts, 3), dtype=np.float32), 1.0 / self._fps

        # dt 계산 (0 방지)
        dt = current_time - self._prev_timestamp
        if dt <= 0:
            dt = 1.0 / self._fps

        # 키포인트 수가 다른 경우 대응
        prev_kpts = self._prev_positions.shape[0]
        if prev_kpts != num_kpts:
            return np.zeros((num_kpts, 3), dtype=np.float32), dt

        # 속도 = (현재 위치 - 이전 위치) / dt
        velocities = (current_positions - self._prev_positions) / dt

        return velocities, dt

    def _compute_motion_amplitude(self, velocities: np.ndarray) -> float:
        """관절 속도의 L2 norm 평균으로 motion_amplitude를 계산한다.

        각 관절의 속도 벡터 L2 norm을 구하고, 평균을 구한 뒤
        max_velocity로 정규화하여 [0, 1] 범위로 클램핑한다.

        Args:
            velocities: [K, 3] 관절 속도 배열

        Returns:
            motion_amplitude: [0.0, 1.0] 범위 동작 크기
        """
        if velocities.shape[0] == 0:
            return 0.0

        # 각 관절의 속도 L2 norm: [K]
        speed_per_joint = np.linalg.norm(velocities, axis=1)

        # 평균 속도
        mean_speed = float(np.mean(speed_per_joint))

        # [0, 1] 정규화 + 클램핑
        amplitude = min(mean_speed / self._max_velocity, 1.0)
        amplitude = max(amplitude, 0.0)

        return amplitude

    def _empty_body_state(self, timestamp: float) -> BodyState:
        """인물 미검출 시 빈 BodyState를 생성한다.

        Args:
            timestamp: 현재 시각 (초)

        Returns:
            person_detected=False인 빈 BodyState
        """
        return BodyState(
            joint_positions=np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32),
            joint_velocities=np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32),
            motion_amplitude=0.0,
            person_detected=False,
            timestamp=timestamp,
        )

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def deprojector(self) -> DepthDeprojector | None:
        """Depth 역투영기를 반환한다."""
        return self._deprojector

    @property
    def fps(self) -> float:
        """기본 FPS를 반환한다."""
        return self._fps

    @property
    def max_velocity(self) -> float:
        """motion_amplitude 정규화 기준 최대 속도를 반환한다."""
        return self._max_velocity

    def __repr__(self) -> str:
        return (
            f"BodyStateEstimator("
            f"has_deprojector={self._deprojector is not None}, "
            f"fps={self._fps}, "
            f"max_velocity={self._max_velocity}, "
            f"initialized={self._initialized})"
        )
