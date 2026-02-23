"""칼만 필터 기반 키포인트 안정화 모듈.

RTMPose 출력의 키포인트 떨림을 1D 칼만 필터로 안정화한다.
각 키포인트의 x, y 좌표에 독립적인 칼만 필터를 적용하며,
저 confidence 키포인트는 관측 업데이트를 스킵하여 예측만 수행한다.

상태 벡터: [position, velocity] (2차원)
관측 벡터: [position] (1차원)

사용법:
    smoother = KeypointSmoother(num_keypoints=17)
    smoothed = smoother.smooth(keypoints)  # [K, 3] -> [K, 3]

참조:
    - DATA-013 (칼만 필터 적용 — 키포인트 안정화)
    - DATA-009 (RTMPose 추론 래퍼)
"""

from __future__ import annotations

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)


class _KalmanFilter1D:
    """1D 칼만 필터.

    단일 좌표축(x 또는 y)에 대한 위치-속도 모델 기반 칼만 필터이다.
    상태 벡터는 [position, velocity]이고, 관측은 [position]만 사용한다.

    Attributes:
        x: 상태 벡터 [position, velocity]
        P: 오차 공분산 행렬 [2, 2]
        F: 상태 전이 행렬 [2, 2]
        H: 관측 행렬 [1, 2]
        Q: 프로세스 노이즈 공분산 [2, 2]
        R: 측정 노이즈 공분산 [1, 1]
    """

    def __init__(
        self,
        process_noise: float = 0.01,
        measurement_noise: float = 0.1,
    ) -> None:
        """1D 칼만 필터를 초기화한다.

        Args:
            process_noise: 프로세스 노이즈 계수 (작을수록 모델 신뢰도 높음)
            measurement_noise: 측정 노이즈 계수 (작을수록 관측 신뢰도 높음)
        """
        # 상태 벡터: [위치, 속도]
        self.x = np.zeros(2, dtype=np.float64)
        # 오차 공분산 행렬 (초기: 큰 불확실성)
        self.P = np.eye(2, dtype=np.float64) * 1000.0

        # 상태 전이 행렬: dt=1 가정 (프레임 단위)
        # [pos_new] = [1, 1] [pos]
        # [vel_new]   [0, 1] [vel]
        self.F = np.array([[1.0, 1.0], [0.0, 1.0]], dtype=np.float64)

        # 관측 행렬: 위치만 관측
        self.H = np.array([[1.0, 0.0]], dtype=np.float64)

        # 프로세스 노이즈 공분산
        self.Q = np.array(
            [
                [process_noise, 0.0],
                [0.0, process_noise],
            ],
            dtype=np.float64,
        )

        # 측정 노이즈 공분산
        self.R = np.array([[measurement_noise]], dtype=np.float64)

        # 초기화 여부 플래그
        self._initialized = False

    def predict(self) -> float:
        """상태를 예측한다.

        Returns:
            예측된 위치 값
        """
        # x = F @ x
        self.x = self.F @ self.x
        # P = F @ P @ F^T + Q
        self.P = self.F @ self.P @ self.F.T + self.Q
        return float(self.x[0])

    def update(self, measurement: float) -> float:
        """관측값으로 상태를 갱신한다.

        Args:
            measurement: 관측된 위치 값

        Returns:
            갱신된 위치 값
        """
        z = np.array([measurement], dtype=np.float64)

        # 혁신(innovation): y = z - H @ x
        y = z - self.H @ self.x

        # 혁신 공분산: s = H @ P @ H^T + R
        innovation_cov = self.H @ self.P @ self.H.T + self.R

        # 칼만 이득: k = P @ H^T @ s^(-1)
        kalman_gain = self.P @ self.H.T @ np.linalg.inv(innovation_cov)

        # 상태 갱신: x = x + k @ y
        self.x = self.x + (kalman_gain @ y).flatten()

        # 공분산 갱신: P = (eye - k @ H) @ P
        eye = np.eye(2, dtype=np.float64)
        self.P = (eye - kalman_gain @ self.H) @ self.P

        return float(self.x[0])

    def initialize(self, measurement: float) -> None:
        """첫 관측값으로 필터를 초기화한다.

        Args:
            measurement: 첫 관측 위치 값
        """
        self.x = np.array([measurement, 0.0], dtype=np.float64)
        self.P = np.eye(2, dtype=np.float64) * 1000.0
        self._initialized = True

    @property
    def initialized(self) -> bool:
        """필터 초기화 여부를 반환한다."""
        return self._initialized

    def reset(self) -> None:
        """필터 상태를 초기화한다."""
        self.x = np.zeros(2, dtype=np.float64)
        self.P = np.eye(2, dtype=np.float64) * 1000.0
        self._initialized = False


class KeypointSmoother:
    """칼만 필터 기반 키포인트 안정화 모듈.

    각 키포인트의 x, y 좌표에 독립적인 1D 칼만 필터를 적용하여
    프레임 간 떨림을 안정화한다. 저 confidence 키포인트는
    관측 업데이트를 스킵하고 예측만 수행하여 급격한 점프를 방지한다.

    Attributes:
        num_keypoints: 키포인트 수 (기본값: 17, COCO 형식)
        process_noise: 프로세스 노이즈 계수
        measurement_noise: 측정 노이즈 계수
        min_confidence: 관측 업데이트를 수행할 최소 confidence
        fail_threshold: 추적 실패로 판정할 연속 저 confidence 프레임 수
    """

    def __init__(
        self,
        num_keypoints: int = 17,
        process_noise: float = 0.01,
        measurement_noise: float = 0.1,
        min_confidence: float = 0.3,
        fail_threshold: int = 3,
    ) -> None:
        """KeypointSmoother를 초기화한다.

        Args:
            num_keypoints: 키포인트 수 (기본값: 17)
            process_noise: 프로세스 노이즈 계수 (작을수록 부드러움)
            measurement_noise: 측정 노이즈 계수 (작을수록 관측 반영 강화)
            min_confidence: 관측 업데이트 최소 confidence 임계값
            fail_threshold: 추적 실패 판정 연속 프레임 수
        """
        self._num_keypoints = num_keypoints
        self._process_noise = process_noise
        self._measurement_noise = measurement_noise
        self._min_confidence = min_confidence
        self._fail_threshold = fail_threshold

        # 키포인트별 x, y 좌표에 독립 1D 칼만 필터 (K * 2개)
        self._filters: list[list[_KalmanFilter1D]] = [
            [
                _KalmanFilter1D(process_noise, measurement_noise),
                _KalmanFilter1D(process_noise, measurement_noise),
            ]
            for _ in range(num_keypoints)
        ]

        # 추적 실패 감지용 연속 저 confidence 프레임 카운터
        self._low_confidence_count = 0

        logger.info(
            "KeypointSmoother 초기화 완료",
            num_keypoints=num_keypoints,
            process_noise=process_noise,
            measurement_noise=measurement_noise,
            min_confidence=min_confidence,
            fail_threshold=fail_threshold,
        )

    def smooth(
        self,
        keypoints: np.ndarray,
    ) -> np.ndarray:
        """키포인트에 칼만 필터를 적용하여 안정화한다.

        각 키포인트의 x, y 좌표에 독립적으로 1D 칼만 필터를 적용한다.
        confidence가 min_confidence 미만인 키포인트는 관측 업데이트를 스킵하고
        예측만 수행하여 급격한 점프를 방지한다.

        Args:
            keypoints: 키포인트 배열 [K, 3] (x, y, confidence)

        Returns:
            스무딩된 키포인트 배열 [K, 3] (x, y, confidence)
        """
        if keypoints.shape[0] == 0:
            return keypoints.copy()

        result = keypoints.copy().astype(np.float32)
        num_kpts = min(keypoints.shape[0], self._num_keypoints)

        # 평균 confidence 계산으로 추적 실패 감지 업데이트
        mean_conf = float(np.mean(keypoints[:num_kpts, 2]))
        self._update_tracking_state(mean_conf)

        for k in range(num_kpts):
            x_val = float(keypoints[k, 0])
            y_val = float(keypoints[k, 1])
            conf = float(keypoints[k, 2])

            filter_x = self._filters[k][0]
            filter_y = self._filters[k][1]

            # 첫 프레임: 필터 초기화 후 입력값 그대로 반환
            if not filter_x.initialized:
                filter_x.initialize(x_val)
                filter_y.initialize(y_val)
                continue

            # 예측 단계
            pred_x = filter_x.predict()
            pred_y = filter_y.predict()

            if conf >= self._min_confidence:
                # 관측 업데이트 수행
                smoothed_x = filter_x.update(x_val)
                smoothed_y = filter_y.update(y_val)
            else:
                # 저 confidence: 예측값만 사용 (관측 업데이트 스킵)
                smoothed_x = pred_x
                smoothed_y = pred_y

            result[k, 0] = smoothed_x
            result[k, 1] = smoothed_y
            # confidence는 원본 유지

        return result

    def _update_tracking_state(self, mean_confidence: float) -> None:
        """추적 상태를 업데이트한다.

        연속 저 confidence 프레임 수를 카운팅하여 추적 실패를 감지한다.

        Args:
            mean_confidence: 현재 프레임의 평균 confidence
        """
        if mean_confidence < self._min_confidence:
            self._low_confidence_count += 1
        else:
            self._low_confidence_count = 0

    def reset(self) -> None:
        """필터 상태를 초기화한다.

        모든 칼만 필터를 리셋하고 추적 실패 카운터를 초기화한다.
        """
        for kpt_filters in self._filters:
            for f in kpt_filters:
                f.reset()
        self._low_confidence_count = 0
        logger.debug("KeypointSmoother 필터 리셋 완료")

    @property
    def is_tracking_lost(self) -> bool:
        """추적 실패 여부를 반환한다.

        연속 fail_threshold 프레임 이상 평균 confidence가
        min_confidence 미만이면 추적 실패로 판정한다.

        Returns:
            추적 실패 여부
        """
        return self._low_confidence_count >= self._fail_threshold

    @property
    def num_keypoints(self) -> int:
        """키포인트 수를 반환한다."""
        return self._num_keypoints

    @property
    def min_confidence(self) -> float:
        """최소 confidence 임계값을 반환한다."""
        return self._min_confidence

    def __repr__(self) -> str:
        return (
            f"KeypointSmoother("
            f"num_keypoints={self._num_keypoints}, "
            f"process_noise={self._process_noise}, "
            f"measurement_noise={self._measurement_noise}, "
            f"min_confidence={self._min_confidence}, "
            f"fail_threshold={self._fail_threshold})"
        )
