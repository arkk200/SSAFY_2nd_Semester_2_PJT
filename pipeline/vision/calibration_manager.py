"""T-pose 캘리브레이션 통합 관리 모듈 (DATA-019-E).

CalibrationManager가 T-pose 2초(60프레임) 캘리브레이션 시퀀스를 통합 관리한다.
HeightEstimator, HMRCalibrator, BodyMeasurementCalculator를 DI로 조합하여
키 추정(EMA) + 선형 치수 수집 + HMR 2.0 SMPL beta → 둘레 치수를 단일 인터페이스로 제공한다.

RecalibrationTrigger가 키 드리프트 및 Depth 유효율 저하를 감지하여
재캘리브레이션을 자동으로 트리거한다.

캘리브레이션 시퀀스:
    1. T-pose 감지 → "collecting" 상태 진입
    2. 매 프레임: 키 추정(EMA) + 3D 관절 → 선형 치수(어깨/소매/몸통/인심)
    3. 60프레임 수집 완료 → HMR 2.0 단일 추론 → SMPL beta → 둘레 치수
    4. 모든 치수 통합 → "complete" 상태

재캘리브레이션 트리거 조건 (2가지):
    1. 키 드리프트: |현재 키 - 참조 키| > 5cm 가 5초 연속
    2. Depth 유효율: depth_valid_ratio < 80% 가 3초 연속

사용법:
    manager = CalibrationManager(
        height_estimator=height_estimator,
        hmr_calibrator=hmr_calibrator,
        measurement_calculator=measurement_calculator,
    )

    status = manager.process_frame(keypoints, depth_map, image)
    if manager.is_calibrated:
        print("캘리브레이션 완료!")

참조:
    - DATA-019 (HMR 2.0 캘리브레이션)
    - DATA-019-B (키 추정)
    - DATA-019-C (선형 치수 산출)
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
    from vision.body_measurements import BodyMeasurementCalculator, BodyMeasurements
    from vision.height_estimator import HeightEstimator
    from vision.hmr_calibration import CalibrationResult, HMRCalibrator

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# 캘리브레이션에 필요한 프레임 수 (2초 x 30fps = 60프레임)
CALIBRATION_FRAME_COUNT = 60

# 캘리브레이션 상태 문자열
STATE_IDLE = "idle"
STATE_COLLECTING = "collecting"
STATE_COMPLETE = "complete"
STATE_FAILED = "failed"

# 안내 메시지 (한국어)
MSG_IDLE = "T-pose를 취해주세요."
MSG_COLLECTING = "T-pose를 유지해주세요... ({progress:.0%})"
MSG_COMPLETE = "캘리브레이션이 완료되었습니다."
MSG_FAILED = "캘리브레이션에 실패했습니다. 다시 시도해주세요."

# 재캘리브레이션 트리거 기본값
DEFAULT_HEIGHT_DRIFT_CM = 5.0
DEFAULT_HEIGHT_DRIFT_SECONDS = 5.0
DEFAULT_DEPTH_VALID_THRESHOLD = 0.8
DEFAULT_DEPTH_INVALID_SECONDS = 3.0


# ---------------------------------------------------------------------------
# CalibrationStatus
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CalibrationStatus:
    """캘리브레이션 상태.

    process_frame()이 매 프레임 반환하는 상태 구조체.
    UI 레이어에서 상태 표시 및 사용자 안내에 사용한다.

    Attributes:
        state: 캘리브레이션 상태 ("idle" | "collecting" | "complete" | "failed")
        progress: 캘리브레이션 진행률 [0.0, 1.0]
        message: 사용자 안내 메시지 (한국어)
    """

    state: str
    progress: float
    message: str


# ---------------------------------------------------------------------------
# RecalibrationTrigger
# ---------------------------------------------------------------------------


class RecalibrationTrigger:
    """재캘리브레이션 자동 트리거.

    두 가지 조건을 모니터링하여 재캘리브레이션 필요 여부를 판단한다:
        1. 키 드리프트: |현재 키 - 참조 키| > height_drift_cm 가 height_drift_seconds 연속
        2. Depth 유효율 저하: depth_valid_ratio < depth_valid_threshold 가
           depth_invalid_seconds 연속

    Attributes:
        height_drift_cm: 키 드리프트 임계값 (cm)
        height_drift_seconds: 키 드리프트 지속 시간 임계값 (초)
        depth_valid_threshold: Depth 유효율 최소 임계값 (0.0~1.0)
        depth_invalid_seconds: Depth 유효율 저하 지속 시간 임계값 (초)
    """

    def __init__(
        self,
        height_drift_cm: float = DEFAULT_HEIGHT_DRIFT_CM,
        height_drift_seconds: float = DEFAULT_HEIGHT_DRIFT_SECONDS,
        depth_valid_threshold: float = DEFAULT_DEPTH_VALID_THRESHOLD,
        depth_invalid_seconds: float = DEFAULT_DEPTH_INVALID_SECONDS,
    ) -> None:
        """RecalibrationTrigger를 초기화한다.

        Args:
            height_drift_cm: 키 드리프트 임계값 (cm, 기본 5.0)
            height_drift_seconds: 키 드리프트 지속 시간 임계값 (초, 기본 5.0)
            depth_valid_threshold: Depth 유효율 최소 임계값 (기본 0.8)
            depth_invalid_seconds: Depth 유효율 저하 지속 시간 임계값 (초, 기본 3.0)
        """
        self._height_drift_cm = height_drift_cm
        self._height_drift_seconds = height_drift_seconds
        self._depth_valid_threshold = depth_valid_threshold
        self._depth_invalid_seconds = depth_invalid_seconds

        # 키 드리프트 타이머: 드리프트 시작 시각 (None이면 미감지)
        self._height_drift_start: float | None = None

        # Depth 유효율 저하 타이머: 저하 시작 시각 (None이면 정상)
        self._depth_invalid_start: float | None = None

        logger.info(
            "RecalibrationTrigger 초기화 완료",
            height_drift_cm=height_drift_cm,
            height_drift_seconds=height_drift_seconds,
            depth_valid_threshold=depth_valid_threshold,
            depth_invalid_seconds=depth_invalid_seconds,
        )

    def update(
        self,
        current_height_cm: float,
        reference_height_cm: float,
        depth_valid_ratio: float,
        timestamp: float,
    ) -> bool:
        """재캘리브레이션 필요 여부를 업데이트하고 반환한다.

        매 프레임 호출하여 키 드리프트와 Depth 유효율을 모니터링한다.
        두 조건 중 하나라도 충족되면 True를 반환한다.

        Args:
            current_height_cm: 현재 추정 키 (cm)
            reference_height_cm: 캘리브레이션 시 참조 키 (cm)
            depth_valid_ratio: 현재 프레임 Depth 유효율 (0.0~1.0)
            timestamp: 현재 시각 (초, monotonic)

        Returns:
            재캘리브레이션이 필요하면 True, 아니면 False
        """
        height_triggered = self._check_height_drift(
            current_height_cm, reference_height_cm, timestamp
        )
        depth_triggered = self._check_depth_validity(
            depth_valid_ratio, timestamp
        )

        if height_triggered:
            logger.warning(
                "키 드리프트 재캘리브레이션 트리거",
                current_cm=current_height_cm,
                reference_cm=reference_height_cm,
                drift_cm=abs(current_height_cm - reference_height_cm),
            )

        if depth_triggered:
            logger.warning(
                "Depth 유효율 저하 재캘리브레이션 트리거",
                depth_valid_ratio=depth_valid_ratio,
                threshold=self._depth_valid_threshold,
            )

        return height_triggered or depth_triggered

    def reset(self) -> None:
        """트리거 상태를 리셋한다.

        모든 내부 타이머를 초기화하여
        다음 update()에서 새로 카운트를 시작한다.
        """
        self._height_drift_start = None
        self._depth_invalid_start = None
        logger.debug("RecalibrationTrigger 리셋 완료")

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _check_height_drift(
        self,
        current_height_cm: float,
        reference_height_cm: float,
        timestamp: float,
    ) -> bool:
        """키 드리프트 조건을 확인한다.

        |현재 키 - 참조 키| > height_drift_cm 가
        height_drift_seconds 초 이상 지속되면 True.

        Args:
            current_height_cm: 현재 추정 키 (cm)
            reference_height_cm: 참조 키 (cm)
            timestamp: 현재 시각 (초)

        Returns:
            키 드리프트 트리거 여부
        """
        drift = abs(current_height_cm - reference_height_cm)

        if drift > self._height_drift_cm:
            # 드리프트 감지 중
            if self._height_drift_start is None:
                self._height_drift_start = timestamp
            elapsed = timestamp - self._height_drift_start
            return elapsed >= self._height_drift_seconds
        else:
            # 정상 범위로 복귀 → 타이머 리셋
            self._height_drift_start = None
            return False

    def _check_depth_validity(
        self,
        depth_valid_ratio: float,
        timestamp: float,
    ) -> bool:
        """Depth 유효율 저하 조건을 확인한다.

        depth_valid_ratio < depth_valid_threshold 가
        depth_invalid_seconds 초 이상 지속되면 True.

        Args:
            depth_valid_ratio: 현재 Depth 유효율 (0.0~1.0)
            timestamp: 현재 시각 (초)

        Returns:
            Depth 유효율 저하 트리거 여부
        """
        if depth_valid_ratio < self._depth_valid_threshold:
            # 유효율 저하 감지 중
            if self._depth_invalid_start is None:
                self._depth_invalid_start = timestamp
            elapsed = timestamp - self._depth_invalid_start
            return elapsed >= self._depth_invalid_seconds
        else:
            # 정상 범위로 복귀 → 타이머 리셋
            self._depth_invalid_start = None
            return False

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def height_drift_cm(self) -> float:
        """키 드리프트 임계값을 반환한다 (cm)."""
        return self._height_drift_cm

    @property
    def height_drift_seconds(self) -> float:
        """키 드리프트 지속 시간 임계값을 반환한다 (초)."""
        return self._height_drift_seconds

    @property
    def depth_valid_threshold(self) -> float:
        """Depth 유효율 최소 임계값을 반환한다."""
        return self._depth_valid_threshold

    @property
    def depth_invalid_seconds(self) -> float:
        """Depth 유효율 저하 지속 시간 임계값을 반환한다 (초)."""
        return self._depth_invalid_seconds

    def __repr__(self) -> str:
        return (
            f"RecalibrationTrigger("
            f"height_drift_cm={self._height_drift_cm}, "
            f"height_drift_seconds={self._height_drift_seconds}, "
            f"depth_valid_threshold={self._depth_valid_threshold}, "
            f"depth_invalid_seconds={self._depth_invalid_seconds})"
        )


# ---------------------------------------------------------------------------
# CalibrationManager
# ---------------------------------------------------------------------------


class CalibrationManager:
    """T-pose 캘리브레이션 통합 관리자.

    T-pose 2초(60프레임) 캘리브레이션 시퀀스를 관리하며,
    HeightEstimator, HMRCalibrator, BodyMeasurementCalculator를
    조합하여 체형 측정 파이프라인을 통합한다.

    캘리브레이션 시퀀스:
        1. T-pose 감지 → "collecting" 상태 진입
        2. 매 프레임: 키 추정(EMA) + 3D 관절 → 선형 치수
        3. 60프레임 수집 완료 → HMR 2.0 단일 추론 → SMPL beta
        4. 모든 치수 통합 → "complete" 상태

    Attributes:
        height_estimator: 키 추정기 (DI)
        hmr_calibrator: HMR 캘리브레이터 (DI)
        measurement_calculator: 신체 치수 산출기 (DI)
    """

    def __init__(
        self,
        height_estimator: HeightEstimator | None = None,
        hmr_calibrator: HMRCalibrator | None = None,
        measurement_calculator: BodyMeasurementCalculator | None = None,
        *,
        tpose_detector: object | None = None,
        recalibration_trigger: RecalibrationTrigger | None = None,
        required_frames: int = CALIBRATION_FRAME_COUNT,
    ) -> None:
        """CalibrationManager를 초기화한다.

        Args:
            height_estimator: 키 추정기 (None이면 키 추정 생략)
            hmr_calibrator: HMR 캘리브레이터 (None이면 HMR 추론 생략)
            measurement_calculator: 신체 치수 산출기 (None이면 치수 산출 생략)
            tpose_detector: T-pose 감지기 (None이면 HMRCalibrator 내부 감지기 사용)
            recalibration_trigger: 재캘리브레이션 트리거 (None이면 기본 생성)
            required_frames: 캘리브레이션에 필요한 프레임 수 (기본 60)
        """
        self._height_estimator = height_estimator
        self._hmr_calibrator = hmr_calibrator
        self._measurement_calculator = measurement_calculator
        self._recalibration_trigger = recalibration_trigger or RecalibrationTrigger()
        self._required_frames = required_frames

        # T-pose 감지기: 외부 주입 또는 HMRCalibrator 내부 감지기 사용
        if tpose_detector is not None:
            self._tpose_detector = tpose_detector
        elif hmr_calibrator is not None:
            self._tpose_detector = hmr_calibrator.tpose_detector
        else:
            # 감지기 없으면 지연 임포트로 기본 생성
            try:
                from vision.hmr_calibration import TPoseDetector
            except ModuleNotFoundError:
                from pipeline.vision.hmr_calibration import TPoseDetector
            self._tpose_detector = TPoseDetector()

        # 내부 상태
        self._state: str = STATE_IDLE
        self._frame_count: int = 0
        self._calibrated: bool = False

        # 수집된 데이터
        self._collected_measurements: list[BodyMeasurements] = []
        self._calibration_result: CalibrationResult | None = None
        self._reference_height_cm: float | None = None

        # 마지막 프레임의 이미지/키포인트 (HMR 추론용)
        self._last_image: np.ndarray | None = None
        self._last_keypoints: np.ndarray | None = None

        logger.info(
            "CalibrationManager 초기화 완료",
            has_height_estimator=height_estimator is not None,
            has_hmr_calibrator=hmr_calibrator is not None,
            has_measurement_calculator=measurement_calculator is not None,
            required_frames=required_frames,
        )

    def process_frame(
        self,
        keypoints: np.ndarray,
        depth_map: np.ndarray | None = None,
        image: np.ndarray | None = None,
    ) -> CalibrationStatus:
        """한 프레임을 처리하여 캘리브레이션 상태를 반환한다.

        T-pose 감지 → 매 프레임 키 추정(EMA) + 선형 치수 수집 →
        마지막 프레임: HMR 2.0 추론 → SMPL beta → 둘레 치수.

        Args:
            keypoints: COCO 17 키포인트 배열 [17, 3] (x, y, confidence)
            depth_map: 깊이 맵 [H, W] float32 (미터 단위). None 허용
            image: 입력 이미지 [H, W, 3] uint8. HMR 추론에 사용. None 허용

        Returns:
            CalibrationStatus: 현재 캘리브레이션 상태
        """
        # 이미 캘리브레이션 완료 상태면 추가 프레임 무시
        if self._calibrated:
            return CalibrationStatus(
                state=STATE_COMPLETE,
                progress=1.0,
                message=MSG_COMPLETE,
            )

        # T-pose 감지
        is_tpose = self._detect_tpose(keypoints)

        if not is_tpose:
            # T-pose 미감지 → idle 상태로 복귀
            if self._state == STATE_COLLECTING:
                logger.info("T-pose 중단 — idle 상태로 복귀")
            self._reset_collection()
            return CalibrationStatus(
                state=STATE_IDLE,
                progress=0.0,
                message=MSG_IDLE,
            )

        # T-pose 감지 → collecting 상태
        self._state = STATE_COLLECTING
        self._frame_count += 1

        # 마지막 프레임 저장 (HMR 추론용)
        self._last_keypoints = keypoints
        if image is not None:
            self._last_image = image

        # 매 프레임: 키 추정 수행
        self._update_height_estimation(keypoints, depth_map)

        # 매 프레임: 선형 치수 수집
        self._collect_measurements(keypoints, depth_map)

        # 진행률 계산
        progress = min(self._frame_count / self._required_frames, 1.0)

        # 60프레임 수집 완료 확인
        if self._frame_count >= self._required_frames:
            return self._finalize_calibration()

        # 수집 중 상태 반환
        return CalibrationStatus(
            state=STATE_COLLECTING,
            progress=progress,
            message=MSG_COLLECTING.format(progress=progress),
        )

    @property
    def is_calibrated(self) -> bool:
        """캘리브레이션 완료 여부를 반환한다."""
        return self._calibrated

    @property
    def calibration_progress(self) -> float:
        """캘리브레이션 진행률을 반환한다 [0.0, 1.0]."""
        if self._calibrated:
            return 1.0
        return min(self._frame_count / self._required_frames, 1.0)

    @property
    def state(self) -> str:
        """현재 캘리브레이션 상태 문자열을 반환한다."""
        return self._state

    @property
    def calibration_result(self) -> CalibrationResult | None:
        """HMR 캘리브레이션 결과를 반환한다."""
        return self._calibration_result

    @property
    def reference_height_cm(self) -> float | None:
        """캘리브레이션 시 참조 키를 반환한다 (cm)."""
        return self._reference_height_cm

    @property
    def collected_measurements(self) -> list[BodyMeasurements]:
        """수집된 선형 치수 목록을 반환한다."""
        return list(self._collected_measurements)

    @property
    def frame_count(self) -> int:
        """현재까지 수집된 프레임 수를 반환한다."""
        return self._frame_count

    def check_recalibration_needed(
        self,
        height_cm: float,
        depth_valid_ratio: float,
    ) -> bool:
        """재캘리브레이션 필요 여부를 확인한다.

        내부 RecalibrationTrigger를 사용하여 키 드리프트 및
        Depth 유효율 저하를 모니터링한다.

        Args:
            height_cm: 현재 추정 키 (cm)
            depth_valid_ratio: 현재 Depth 유효율 (0.0~1.0)

        Returns:
            재캘리브레이션이 필요하면 True
        """
        if not self._calibrated or self._reference_height_cm is None:
            return False

        return self._recalibration_trigger.update(
            current_height_cm=height_cm,
            reference_height_cm=self._reference_height_cm,
            depth_valid_ratio=depth_valid_ratio,
            timestamp=time.monotonic(),
        )

    def reset(self) -> None:
        """캘리브레이션 상태를 완전히 리셋한다.

        내부 프레임 카운트, 수집된 치수, HMR 결과, 참조 키,
        재캘리브레이션 트리거 상태를 모두 초기화한다.
        """
        self._state = STATE_IDLE
        self._frame_count = 0
        self._calibrated = False
        self._collected_measurements.clear()
        self._calibration_result = None
        self._reference_height_cm = None
        self._last_image = None
        self._last_keypoints = None

        # HMR 캘리브레이터 캐시도 초기화
        if self._hmr_calibrator is not None:
            self._hmr_calibrator.reset()

        # 재캘리브레이션 트리거 초기화
        self._recalibration_trigger.reset()

        logger.info("CalibrationManager 전체 리셋 완료")

    # ------------------------------------------------------------------
    # 내부 메서드
    # ------------------------------------------------------------------

    def _detect_tpose(self, keypoints: np.ndarray) -> bool:
        """T-pose 감지를 수행한다.

        Args:
            keypoints: COCO 17 키포인트 [17, 3]

        Returns:
            T-pose이면 True
        """
        if self._tpose_detector is None:
            return False

        return self._tpose_detector.is_tpose(keypoints)

    def _reset_collection(self) -> None:
        """수집 상태를 리셋한다 (idle 복귀 시 호출).

        완료(complete) 상태가 아닌 경우에만 호출된다.
        프레임 카운트와 수집된 치수를 초기화한다.
        """
        self._state = STATE_IDLE
        self._frame_count = 0
        self._collected_measurements.clear()
        self._last_image = None
        self._last_keypoints = None

    def _update_height_estimation(
        self,
        keypoints: np.ndarray,
        depth_map: np.ndarray | None,
    ) -> None:
        """키 추정 EMA를 업데이트한다.

        HeightEstimator가 주입된 경우에만 수행한다.

        Args:
            keypoints: COCO 17 키포인트 [17, 3]
            depth_map: 깊이 맵 또는 None
        """
        if self._height_estimator is None:
            return

        if depth_map is None:
            return

        # 키포인트에서 대략적 bbox 추출 (유효 키포인트 범위)
        valid_mask = keypoints[:, 2] > 0.1
        if not np.any(valid_mask):
            return

        valid_kps = keypoints[valid_mask, :2]
        x_min = float(np.min(valid_kps[:, 0]))
        y_min = float(np.min(valid_kps[:, 1]))
        x_max = float(np.max(valid_kps[:, 0]))
        y_max = float(np.max(valid_kps[:, 1]))

        # bbox 여유 추가 (10% 패딩)
        pad_x = (x_max - x_min) * 0.1
        pad_y = (y_max - y_min) * 0.1
        bbox = np.array([
            x_min - pad_x,
            y_min - pad_y,
            x_max + pad_x,
            y_max + pad_y,
        ])

        self._height_estimator.estimate(depth_map, bbox)

    def _collect_measurements(
        self,
        keypoints: np.ndarray,
        depth_map: np.ndarray | None,
    ) -> None:
        """선형 치수를 수집한다.

        BodyMeasurementCalculator가 주입된 경우에만 수행한다.
        2D 키포인트를 3D 좌표 (x, y, 0, valid) 형태로 변환하여 계산한다.

        Args:
            keypoints: COCO 17 키포인트 [17, 3] (x, y, confidence)
            depth_map: 깊이 맵 또는 None
        """
        if self._measurement_calculator is None:
            return

        # 키포인트를 [17, 4] (X, Y, Z, valid) 형태로 변환
        num_kpts = keypoints.shape[0]
        joint_3d = np.zeros((num_kpts, 4), dtype=np.float32)

        # X, Y는 키포인트 좌표 (미터 변환 없이 픽셀 좌표 사용)
        # 실제 환경에서는 DepthDeprojector로 3D 역투영하지만,
        # 캘리브레이션 시에는 2D 기반 비율 계산으로 대체
        joint_3d[:, 0] = keypoints[:, 0]  # X
        joint_3d[:, 1] = keypoints[:, 1]  # Y
        joint_3d[:, 2] = 0.0  # Z (2D 폴백)

        # confidence > 0.1이면 유효(valid=1.0)
        joint_3d[:, 3] = (keypoints[:, 2] > 0.1).astype(np.float32)

        try:
            measurements = self._measurement_calculator.calculate(joint_3d)
            self._collected_measurements.append(measurements)
        except (ValueError, RuntimeError) as e:
            logger.warning("치수 산출 실패", error=str(e))

    def _finalize_calibration(self) -> CalibrationStatus:
        """캘리브레이션을 완료 처리한다.

        HMR 2.0 추론을 수행하고, 참조 키를 저장하고,
        complete 상태로 전환한다.

        Returns:
            완료 상태의 CalibrationStatus
        """
        # HMR 2.0 추론 (마지막 프레임의 이미지/키포인트 사용)
        self._run_hmr_inference()

        # 참조 키 저장 (HeightEstimator의 EMA 값)
        self._save_reference_height()

        # 상태 전환
        self._state = STATE_COMPLETE
        self._calibrated = True

        logger.info(
            "캘리브레이션 완료",
            frame_count=self._frame_count,
            measurement_count=len(self._collected_measurements),
            reference_height_cm=self._reference_height_cm,
            has_hmr_result=self._calibration_result is not None,
        )

        return CalibrationStatus(
            state=STATE_COMPLETE,
            progress=1.0,
            message=MSG_COMPLETE,
        )

    def _run_hmr_inference(self) -> None:
        """HMR 2.0 추론을 수행한다.

        마지막 프레임의 이미지와 키포인트를 사용하여
        HMRCalibrator.calibrate()를 호출한다.
        """
        if self._hmr_calibrator is None:
            logger.debug("HMRCalibrator 미주입 — HMR 추론 생략")
            return

        if self._last_image is None or self._last_keypoints is None:
            logger.warning("HMR 추론에 필요한 이미지/키포인트 없음")
            return

        result = self._hmr_calibrator.calibrate(
            self._last_image, self._last_keypoints
        )
        self._calibration_result = result

        if result is not None:
            logger.info(
                "HMR 2.0 추론 완료",
                shape_params_shape=result.shape_params.shape,
            )
        else:
            logger.warning("HMR 2.0 추론 결과 None")

    def _save_reference_height(self) -> None:
        """참조 키를 저장한다.

        HeightEstimator의 EMA 안정화된 키 값을 사용한다.
        """
        if self._height_estimator is None:
            return

        height_cm = self._height_estimator.stable_height_cm
        if height_cm is not None:
            self._reference_height_cm = height_cm
            logger.info(
                "참조 키 저장",
                reference_height_cm=round(height_cm, 1),
            )

    def __repr__(self) -> str:
        return (
            f"CalibrationManager("
            f"state={self._state!r}, "
            f"frame_count={self._frame_count}, "
            f"calibrated={self._calibrated}, "
            f"required_frames={self._required_frames})"
        )
