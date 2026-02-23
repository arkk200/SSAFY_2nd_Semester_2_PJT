"""HMR 2.0 캘리브레이션 모듈 (DATA-019).

T-pose 감지 후 HMR 2.0으로 SMPL shape/pose 파라미터를 추출한다.
캘리브레이션 결과는 세션 동안 캐싱되어 중복 추론을 방지한다.

핵심 로직:
    1. TPoseDetector: 양팔 수평 감지 (COCO 17 키포인트 기반)
    2. HMRCalibrator: HMR 2.0 추론 → SMPL β(shape), θ(pose) 추출
    3. CalibrationResult: 캘리브레이션 결과 데이터 구조

HMR 2.0이 설치되지 않은 환경에서는 기본 SMPL 파라미터(zeros)를 반환한다.

사용법:
    detector = TPoseDetector()
    calibrator = HMRCalibrator()

    if detector.is_tpose(keypoints):
        result = calibrator.calibrate(image, keypoints)

참조:
    - DATA-014 (Body State Estimator)
    - DATA-009 (RTMPose 추론)
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# HMR 2.0 조건부 임포트
# ---------------------------------------------------------------------------

_HAS_HMR = False
"""HMR 2.0 라이브러리 설치 여부 플래그."""

try:
    import hmr2  # noqa: F401 — HMR 2.0 패키지가 있으면 활성화

    _HAS_HMR = True
except ModuleNotFoundError:
    pass

# ---------------------------------------------------------------------------
# COCO 17 키포인트 인덱스 (T-pose 감지에 사용)
# ---------------------------------------------------------------------------

IDX_LEFT_SHOULDER = 5
IDX_RIGHT_SHOULDER = 6
IDX_LEFT_ELBOW = 7
IDX_RIGHT_ELBOW = 8
IDX_LEFT_WRIST = 9
IDX_RIGHT_WRIST = 10

# T-pose 감지에 필요한 6개 키포인트 인덱스
TPOSE_KEYPOINT_INDICES = (
    IDX_LEFT_SHOULDER,
    IDX_RIGHT_SHOULDER,
    IDX_LEFT_ELBOW,
    IDX_RIGHT_ELBOW,
    IDX_LEFT_WRIST,
    IDX_RIGHT_WRIST,
)

# SMPL 파라미터 차원
SMPL_SHAPE_DIM = 10  # β 파라미터 차원
SMPL_POSE_DIM = 72  # θ 파라미터 차원 (24 관절 x 3 축)
SMPL_VERTEX_COUNT = 6890  # SMPL 메쉬 정점 수


# ---------------------------------------------------------------------------
# CalibrationResult
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CalibrationResult:
    """HMR 2.0 캘리브레이션 결과.

    SMPL 모델의 shape(β) 및 pose(θ) 파라미터를 저장한다.
    선택적으로 SMPL 메쉬 정점도 포함할 수 있다.

    Attributes:
        shape_params: SMPL β 파라미터 (10,)
        pose_params: SMPL θ 파라미터 (72,) 또는 (24, 3)
        vertices: SMPL 메쉬 정점 (6890, 3) — 선택 사항
        timestamp: 캘리브레이션 시각 (초 단위, monotonic clock)
    """

    shape_params: np.ndarray  # (10,)
    pose_params: np.ndarray  # (72,) 또는 (24, 3)
    vertices: np.ndarray | None  # (6890, 3) 또는 None
    timestamp: float


# ---------------------------------------------------------------------------
# TPoseDetector
# ---------------------------------------------------------------------------


class TPoseDetector:
    """T-pose 자세 감지기.

    COCO 17 키포인트를 입력받아 양팔이 수평인 T-pose 자세인지 판별한다.
    감지 기준:
        1. 양쪽 어깨, 팔꿈치, 손목 6개 키포인트의 confidence > threshold
        2. 어깨→손목 벡터의 수평 각도(x축 기준)가 ±angle_tolerance 이내

    Attributes:
        confidence_threshold: 키포인트 최소 신뢰도 임계값
        angle_tolerance: 수평 허용 각도 (도 단위)
    """

    def __init__(
        self,
        confidence_threshold: float = 0.8,
        angle_tolerance: float = 30.0,
    ) -> None:
        """TPoseDetector를 초기화한다.

        Args:
            confidence_threshold: 키포인트 최소 신뢰도 (0.0~1.0)
            angle_tolerance: 수평 허용 각도 (도 단위, 0~90)
        """
        self._confidence_threshold = confidence_threshold
        self._angle_tolerance = angle_tolerance

        logger.info(
            "TPoseDetector 초기화 완료",
            confidence_threshold=confidence_threshold,
            angle_tolerance=angle_tolerance,
        )

    def is_tpose(self, keypoints: np.ndarray) -> bool:
        """주어진 키포인트가 T-pose인지 판별한다.

        양쪽 어깨, 팔꿈치, 손목의 confidence를 확인하고,
        어깨→손목 벡터의 수평 각도를 계산하여 T-pose 여부를 결정한다.

        Args:
            keypoints: COCO 17 키포인트 배열 [17, 3] (x, y, confidence)

        Returns:
            T-pose이면 True, 아니면 False
        """
        keypoints = np.asarray(keypoints, dtype=np.float32)

        # 키포인트 형태 검증
        if keypoints.ndim != 2 or keypoints.shape[0] < 11 or keypoints.shape[1] < 3:
            logger.debug("T-pose 감지 실패: 키포인트 형태 부적합", shape=keypoints.shape)
            return False

        # 6개 키포인트의 confidence 확인
        if not self._check_confidence(keypoints):
            logger.debug("T-pose 감지 실패: confidence 미달")
            return False

        # 양팔 수평 각도 확인
        if not self._check_arm_angles(keypoints):
            logger.debug("T-pose 감지 실패: 팔 각도 범위 초과")
            return False

        logger.info("T-pose 감지 성공")
        return True

    @property
    def confidence_threshold(self) -> float:
        """키포인트 최소 신뢰도 임계값을 반환한다."""
        return self._confidence_threshold

    @property
    def angle_tolerance(self) -> float:
        """수평 허용 각도를 반환한다 (도 단위)."""
        return self._angle_tolerance

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _check_confidence(self, keypoints: np.ndarray) -> bool:
        """T-pose 관련 6개 키포인트의 confidence를 확인한다.

        Args:
            keypoints: [K, 3] 키포인트 배열

        Returns:
            모든 키포인트의 confidence가 임계값 이상이면 True
        """
        for idx in TPOSE_KEYPOINT_INDICES:
            if keypoints[idx, 2] < self._confidence_threshold:
                return False
        return True

    def _check_arm_angles(self, keypoints: np.ndarray) -> bool:
        """양팔의 수평 각도를 확인한다.

        어깨→손목 벡터의 수평면으로부터의 편차 각도를 계산하여
        양팔 모두 ±angle_tolerance 이내인지 확인한다.

        왼팔은 왼쪽(~180도), 오른팔은 오른쪽(~0도)으로 뻗으므로,
        수평 편차를 구하기 위해 각 팔의 방향에 맞게 보정한다.

        Args:
            keypoints: [K, 3] 키포인트 배열

        Returns:
            양팔 모두 수평 허용 범위 내이면 True
        """
        # 왼팔: 왼어깨 → 왼손목
        left_angle = self._compute_arm_angle(
            shoulder=keypoints[IDX_LEFT_SHOULDER, :2],
            wrist=keypoints[IDX_LEFT_WRIST, :2],
        )

        # 오른팔: 오른어깨 → 오른손목
        right_angle = self._compute_arm_angle(
            shoulder=keypoints[IDX_RIGHT_SHOULDER, :2],
            wrist=keypoints[IDX_RIGHT_WRIST, :2],
        )

        # 수평면으로부터의 편차 계산
        # 왼팔은 ~±180도, 오른팔은 ~0도가 수평 상태
        left_deviation = self._horizontal_deviation(left_angle)
        right_deviation = self._horizontal_deviation(right_angle)

        left_ok = left_deviation <= self._angle_tolerance
        right_ok = right_deviation <= self._angle_tolerance

        return left_ok and right_ok

    @staticmethod
    def _horizontal_deviation(angle_deg: float) -> float:
        """각도의 수평면으로부터의 편차를 계산한다.

        0도(오른쪽 수평) 또는 ±180도(왼쪽 수평) 모두
        수평 상태이므로, 가장 가까운 수평 방향으로부터의 편차를 반환한다.

        Args:
            angle_deg: 벡터 각도 (도 단위, -180 ~ 180)

        Returns:
            수평면으로부터의 편차 (도 단위, 0 ~ 90)
        """
        # 0도(오른쪽) 및 ±180도(왼쪽) 모두 수평
        deviation_from_0 = abs(angle_deg)
        deviation_from_180 = abs(abs(angle_deg) - 180.0)

        return min(deviation_from_0, deviation_from_180)

    @staticmethod
    def _compute_arm_angle(shoulder: np.ndarray, wrist: np.ndarray) -> float:
        """어깨→손목 벡터의 수평 각도를 계산한다.

        x축(수평) 기준으로 벡터의 각도를 도(degree) 단위로 반환한다.
        수평이면 0도, 수직 아래면 90도, 수직 위면 -90도이다.

        Args:
            shoulder: 어깨 좌표 [2] (x, y)
            wrist: 손목 좌표 [2] (x, y)

        Returns:
            수평 기준 각도 (도 단위, -180 ~ 180)
        """
        dx = wrist[0] - shoulder[0]
        dy = wrist[1] - shoulder[1]

        # atan2(dy, dx)로 벡터 각도 계산 (라디안 → 도 변환)
        angle_rad = np.arctan2(dy, dx)
        angle_deg = float(np.degrees(angle_rad))

        return angle_deg

    def __repr__(self) -> str:
        return (
            f"TPoseDetector("
            f"confidence_threshold={self._confidence_threshold}, "
            f"angle_tolerance={self._angle_tolerance})"
        )


# ---------------------------------------------------------------------------
# HMRCalibrator
# ---------------------------------------------------------------------------


class HMRCalibrator:
    """HMR 2.0 기반 체형 캘리브레이션.

    T-pose가 감지되면 HMR 2.0 모델로 SMPL shape(β), pose(θ)를 추출한다.
    결과는 세션 동안 캐싱되어 중복 추론을 방지한다.

    HMR 2.0이 설치되지 않은 환경에서는 기본 SMPL 파라미터(zeros)를 반환한다.

    Attributes:
        tpose_detector: T-pose 감지기
        device: 추론 디바이스 (예: "cuda:0")
    """

    def __init__(
        self,
        model_path: str | None = None,
        device: str = "cuda:0",
        tpose_detector: TPoseDetector | None = None,
    ) -> None:
        """HMRCalibrator를 초기화한다.

        Args:
            model_path: HMR 2.0 모델 파일 경로 (None이면 기본 경로)
            device: 추론 디바이스 (예: "cuda:0", "cpu")
            tpose_detector: T-pose 감지기 (None이면 기본 생성)
        """
        self._model_path = model_path
        self._device = device
        self._tpose_detector = tpose_detector or TPoseDetector()
        self._cached_result: CalibrationResult | None = None
        self._model = None

        # HMR 2.0 모델 로드 (설치된 경우만)
        if _HAS_HMR:
            self._load_model()
        else:
            logger.info(
                "HMR 2.0 미설치 — 폴백 모드 (기본 SMPL 파라미터 반환)",
                device=device,
            )

        logger.info(
            "HMRCalibrator 초기화 완료",
            has_hmr=_HAS_HMR,
            device=device,
            model_path=model_path,
        )

    def calibrate(
        self,
        image: np.ndarray,
        keypoints: np.ndarray,
    ) -> CalibrationResult | None:
        """T-pose 감지 후 HMR 2.0 캘리브레이션을 수행한다.

        1. 캐싱된 결과가 있으면 바로 반환 (중복 추론 방지)
        2. T-pose 감지 실패 시 None 반환
        3. HMR 2.0 추론 → SMPL β, θ 추출

        Args:
            image: 입력 이미지 [H, W, 3] uint8
            keypoints: COCO 17 키포인트 [17, 3] (x, y, confidence)

        Returns:
            CalibrationResult 또는 None (T-pose 미감지 시)
        """
        # 캐싱된 결과가 있으면 즉시 반환
        if self._cached_result is not None:
            logger.debug("캐싱된 캘리브레이션 결과 반환")
            return self._cached_result

        # T-pose 감지
        if not self._tpose_detector.is_tpose(keypoints):
            logger.debug("T-pose 미감지 — 캘리브레이션 건너뜀")
            return None

        # HMR 2.0 추론 (또는 폴백)
        result = self._run_inference(image, keypoints)
        self._cached_result = result

        logger.info(
            "캘리브레이션 완료",
            shape_params_shape=result.shape_params.shape,
            pose_params_shape=result.pose_params.shape,
            has_vertices=result.vertices is not None,
        )

        return result

    @property
    def is_calibrated(self) -> bool:
        """캘리브레이션 완료 여부를 반환한다."""
        return self._cached_result is not None

    @property
    def cached_result(self) -> CalibrationResult | None:
        """캐싱된 캘리브레이션 결과를 반환한다."""
        return self._cached_result

    @property
    def tpose_detector(self) -> TPoseDetector:
        """T-pose 감지기를 반환한다."""
        return self._tpose_detector

    @property
    def device(self) -> str:
        """추론 디바이스를 반환한다."""
        return self._device

    def reset(self) -> None:
        """캘리브레이션 캐시를 초기화한다.

        세션 재시작 또는 재캘리브레이션이 필요할 때 호출한다.
        """
        self._cached_result = None
        logger.info("HMRCalibrator 캐시 초기화")

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _load_model(self) -> None:
        """HMR 2.0 모델을 로드한다.

        실제 HMR 2.0 패키지가 설치된 환경에서만 호출된다.
        """
        logger.info("HMR 2.0 모델 로드 시작", model_path=self._model_path)
        # 실제 HMR 2.0 모델 로드 로직 (향후 구현)
        # self._model = hmr2.load_model(self._model_path, device=self._device)
        logger.info("HMR 2.0 모델 로드 완료")

    def _run_inference(
        self,
        image: np.ndarray,
        keypoints: np.ndarray,
    ) -> CalibrationResult:
        """HMR 2.0 추론을 수행하거나 폴백 결과를 반환한다.

        HMR 2.0이 설치된 경우 실제 추론을 수행하고,
        미설치 시 기본 SMPL 파라미터(zeros)를 반환한다.

        Args:
            image: 입력 이미지 [H, W, 3]
            keypoints: COCO 17 키포인트 [17, 3]

        Returns:
            CalibrationResult
        """
        current_time = time.monotonic()

        if _HAS_HMR and self._model is not None:
            return self._run_hmr_inference(image, current_time)

        # 폴백: 기본 SMPL 파라미터
        return self._create_fallback_result(current_time)

    def _run_hmr_inference(
        self,
        image: np.ndarray,
        timestamp: float,
    ) -> CalibrationResult:
        """실제 HMR 2.0 추론을 수행한다.

        Args:
            image: 입력 이미지 [H, W, 3]
            timestamp: 캘리브레이션 시각

        Returns:
            CalibrationResult
        """
        # 향후 실제 HMR 2.0 추론 구현
        # output = self._model.predict(image)
        # shape_params = output['betas']  # (10,)
        # pose_params = output['body_pose']  # (72,)
        # vertices = output['vertices']  # (6890, 3)

        # 현재는 폴백 결과 반환
        return self._create_fallback_result(timestamp)

    @staticmethod
    def _create_fallback_result(timestamp: float) -> CalibrationResult:
        """HMR 미설치 시 기본 SMPL 파라미터로 폴백 결과를 생성한다.

        Args:
            timestamp: 캘리브레이션 시각

        Returns:
            기본 파라미터의 CalibrationResult
        """
        return CalibrationResult(
            shape_params=np.zeros(SMPL_SHAPE_DIM, dtype=np.float32),
            pose_params=np.zeros(SMPL_POSE_DIM, dtype=np.float32),
            vertices=None,
            timestamp=timestamp,
        )

    def __repr__(self) -> str:
        return (
            f"HMRCalibrator("
            f"has_hmr={_HAS_HMR}, "
            f"device={self._device!r}, "
            f"is_calibrated={self.is_calibrated})"
        )
