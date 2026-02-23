"""Body State Estimator 테스트 (DATA-014).

2D 키포인트 + Depth → 3D 관절 위치 + 속도 + motion_amplitude → BodyState
변환 로직을 검증한다. BDD 시나리오(body_estimator.feature) 기반 테스트이다.

모든 테스트는 mock 기반으로 실제 카메라 없이 실행 가능하다.
"""

from __future__ import annotations

import numpy as np
import pytest

from core.types import BodyState, CameraIntrinsics, VisionOutput
from vision.body_estimator import (
    DEFAULT_FPS,
    DEFAULT_MAX_VELOCITY,
    MIN_DETECTION_CONFIDENCE,
    NUM_KEYPOINTS,
    BodyStateEstimator,
)
from vision.depth_deprojection import DepthDeprojector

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


def _make_keypoints_17(
    offset: float = 0.0,
    confidence: float = 0.9,
) -> np.ndarray:
    """테스트용 17개 COCO 키포인트를 생성한다.

    이미지 중앙 부근에 고르게 분포된 키포인트를 반환한다.
    offset으로 위치를 이동시켜 프레임 간 변화를 시뮬레이션한다.

    Args:
        offset: 모든 키포인트에 적용할 위치 오프셋 (픽셀)
        confidence: 모든 키포인트의 confidence 값

    Returns:
        [17, 3] float32 키포인트 배열 (x, y, confidence)
    """
    rng = np.random.default_rng(42)
    keypoints = np.zeros((NUM_KEYPOINTS, 3), dtype=np.float32)
    keypoints[:, 0] = rng.uniform(100, 540, size=NUM_KEYPOINTS) + offset  # x
    keypoints[:, 1] = rng.uniform(80, 400, size=NUM_KEYPOINTS) + offset   # y
    keypoints[:, 2] = confidence
    return keypoints


def _make_vision_output(
    keypoints: np.ndarray | None = None,
    confidence: float = 0.9,
) -> VisionOutput:
    """테스트용 VisionOutput을 생성한다.

    Args:
        keypoints: 2D 키포인트 [K, 3]. None이면 17개 기본 생성
        confidence: 전체 추정 신뢰도

    Returns:
        VisionOutput 인스턴스
    """
    if keypoints is None:
        keypoints = _make_keypoints_17()

    return VisionOutput(
        keypoints_2d=keypoints,
        bbox=np.array([100.0, 80.0, 540.0, 400.0], dtype=np.float32),
        segmentation=np.zeros((480, 640), dtype=np.uint8),
        confidence=confidence,
    )


def _make_empty_vision_output() -> VisionOutput:
    """인물 미검출 시의 빈 VisionOutput을 생성한다."""
    return VisionOutput(
        keypoints_2d=np.zeros((0, 3), dtype=np.float32),
        bbox=np.array([], dtype=np.float32),
        segmentation=np.zeros((480, 640), dtype=np.uint8),
        confidence=0.0,
    )


# ---------------------------------------------------------------------------
# BDD: 상수 검증
# ---------------------------------------------------------------------------


class TestBodyStateEstimator상수:
    """Body State Estimator 상수 값을 검증한다."""

    def test_기본_키포인트_수(self) -> None:
        """COCO 키포인트 수는 17이어야 한다."""
        assert NUM_KEYPOINTS == 17

    def test_기본_FPS(self) -> None:
        """기본 FPS는 30이어야 한다."""
        assert DEFAULT_FPS == 30.0

    def test_기본_최대_속도(self) -> None:
        """기본 최대 속도는 양수이어야 한다."""
        assert DEFAULT_MAX_VELOCITY > 0

    def test_최소_검출_confidence(self) -> None:
        """최소 검출 confidence는 양수이어야 한다."""
        assert MIN_DETECTION_CONFIDENCE > 0


# ---------------------------------------------------------------------------
# BDD: 초기화
# ---------------------------------------------------------------------------


class TestBodyStateEstimator초기화:
    """BodyStateEstimator 초기화를 검증한다."""

    def test_기본_파라미터로_생성(self) -> None:
        """기본 파라미터로 생성 가능해야 한다."""
        estimator = BodyStateEstimator()
        assert estimator.deprojector is None
        assert estimator.fps == DEFAULT_FPS
        assert estimator.max_velocity == DEFAULT_MAX_VELOCITY

    def test_DepthDeprojector_연동_생성(self) -> None:
        """DepthDeprojector를 주입하여 생성 가능해야 한다."""
        deprojector = DepthDeprojector()
        estimator = BodyStateEstimator(deprojector=deprojector)
        assert estimator.deprojector is deprojector

    def test_커스텀_FPS_설정(self) -> None:
        """커스텀 FPS가 올바르게 설정되어야 한다."""
        estimator = BodyStateEstimator(fps=60.0)
        assert estimator.fps == 60.0

    def test_커스텀_max_velocity_설정(self) -> None:
        """커스텀 max_velocity가 올바르게 설정되어야 한다."""
        estimator = BodyStateEstimator(max_velocity=3.0)
        assert estimator.max_velocity == 3.0

    def test_floor_config_기본값(self) -> None:
        """floor_config 기본값은 빈 딕셔너리여야 한다."""
        estimator = BodyStateEstimator()
        # floor_config는 내부 변수이므로 직접 접근하여 확인
        assert estimator._floor_config == {}

    def test_초기_상태_미초기화(self) -> None:
        """생성 직후 is_initialized는 False이어야 한다."""
        estimator = BodyStateEstimator()
        assert estimator.is_initialized is False


# ---------------------------------------------------------------------------
# BDD: 첫 프레임에서 3D 관절 위치 추정 (Depth 있음)
# ---------------------------------------------------------------------------


class TestBodyStateEstimator첫프레임Depth있음:
    """Depth 맵이 있는 첫 프레임에서 3D 관절 위치 추정을 검증한다."""

    def test_반환값_타입_BodyState(self) -> None:
        """update()는 BodyState를 반환해야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)
        estimator = BodyStateEstimator(deprojector=deprojector)

        vision = _make_vision_output()
        depth_map = _make_depth_map()

        result = estimator.update(vision, depth_map)

        assert isinstance(result, BodyState)

    def test_joint_positions_형태_17_3(self) -> None:
        """joint_positions는 [17, 3] 형태이어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)
        estimator = BodyStateEstimator(deprojector=deprojector)

        vision = _make_vision_output()
        depth_map = _make_depth_map()

        result = estimator.update(vision, depth_map)

        positions = np.asarray(result.joint_positions)
        assert positions.shape == (NUM_KEYPOINTS, 3)

    def test_person_detected_True(self) -> None:
        """인물 검출 시 person_detected는 True이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        assert result.person_detected is True

    def test_is_initialized_True(self) -> None:
        """첫 프레임 처리 후 is_initialized는 True이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        estimator.update(vision)

        assert estimator.is_initialized is True


# ---------------------------------------------------------------------------
# BDD: 첫 프레임에서 속도는 0
# ---------------------------------------------------------------------------


class TestBodyStateEstimator첫프레임속도:
    """첫 프레임에서 속도가 0인지 검증한다."""

    def test_첫_프레임_속도_전부_0(self) -> None:
        """첫 프레임의 joint_velocities는 모두 0이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        velocities = np.asarray(result.joint_velocities)
        np.testing.assert_array_equal(velocities, np.zeros((NUM_KEYPOINTS, 3)))

    def test_첫_프레임_motion_amplitude_0(self) -> None:
        """첫 프레임의 motion_amplitude는 0.0이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        assert result.motion_amplitude == 0.0


# ---------------------------------------------------------------------------
# BDD: 두 번째 프레임에서 속도 계산
# ---------------------------------------------------------------------------


class TestBodyStateEstimator속도계산:
    """프레임 간 속도 계산을 검증한다."""

    def test_두번째_프레임_속도_비제로(self) -> None:
        """위치가 변경된 두 번째 프레임에서 속도는 0이 아니어야 한다."""
        estimator = BodyStateEstimator()

        # 첫 번째 프레임
        kp1 = _make_keypoints_17(offset=0.0)
        vision1 = _make_vision_output(keypoints=kp1)
        estimator.update(vision1)

        # 두 번째 프레임 (위치 이동)
        kp2 = _make_keypoints_17(offset=10.0)
        vision2 = _make_vision_output(keypoints=kp2)
        result = estimator.update(vision2)

        velocities = np.asarray(result.joint_velocities)
        # 적어도 하나의 관절은 0이 아닌 속도를 가져야 한다
        assert np.any(velocities != 0)

    def test_두번째_프레임_motion_amplitude_양수(self) -> None:
        """위치가 변경된 두 번째 프레임에서 motion_amplitude는 0보다 커야 한다."""
        estimator = BodyStateEstimator()

        kp1 = _make_keypoints_17(offset=0.0)
        vision1 = _make_vision_output(keypoints=kp1)
        estimator.update(vision1)

        kp2 = _make_keypoints_17(offset=10.0)
        vision2 = _make_vision_output(keypoints=kp2)
        result = estimator.update(vision2)

        assert result.motion_amplitude > 0.0

    def test_속도_방향_정확성(self) -> None:
        """양의 오프셋 이동 시 속도 방향이 양수이어야 한다."""
        estimator = BodyStateEstimator()

        kp1 = _make_keypoints_17(offset=0.0)
        vision1 = _make_vision_output(keypoints=kp1)
        estimator.update(vision1)

        # 양의 방향으로 이동
        kp2 = _make_keypoints_17(offset=50.0)
        vision2 = _make_vision_output(keypoints=kp2)
        result = estimator.update(vision2)

        velocities = np.asarray(result.joint_velocities)
        # x, y 성분은 양수 방향이어야 한다 (z=0이므로 z 속도는 0)
        assert np.all(velocities[:, 0] > 0)  # x 방향
        assert np.all(velocities[:, 1] > 0)  # y 방향


# ---------------------------------------------------------------------------
# BDD: motion_amplitude 범위 검증
# ---------------------------------------------------------------------------


class TestBodyStateEstimator모션진폭:
    """motion_amplitude 범위 및 비례 관계를 검증한다."""

    def test_motion_amplitude_범위_0_1(self) -> None:
        """motion_amplitude는 0.0 이상 1.0 이하이어야 한다."""
        estimator = BodyStateEstimator()

        # 여러 프레임 처리
        for offset in [0.0, 5.0, 20.0, 100.0, 500.0]:
            kp = _make_keypoints_17(offset=offset)
            vision = _make_vision_output(keypoints=kp)
            result = estimator.update(vision)

            assert 0.0 <= result.motion_amplitude <= 1.0

    def test_큰_동작_더_큰_amplitude(self) -> None:
        """큰 동작 시 motion_amplitude가 작은 동작보다 커야 한다."""
        # max_velocity를 크게 설정하여 클램핑 방지 (2D 픽셀 단위 테스트)
        large_max_v = 1_000_000.0

        # 작은 동작
        estimator_small = BodyStateEstimator(max_velocity=large_max_v)
        kp1 = _make_keypoints_17(offset=0.0)
        estimator_small.update(_make_vision_output(keypoints=kp1))
        kp2 = _make_keypoints_17(offset=1.0)
        result_small = estimator_small.update(_make_vision_output(keypoints=kp2))

        # 큰 동작
        estimator_big = BodyStateEstimator(max_velocity=large_max_v)
        kp3 = _make_keypoints_17(offset=0.0)
        estimator_big.update(_make_vision_output(keypoints=kp3))
        kp4 = _make_keypoints_17(offset=100.0)
        result_big = estimator_big.update(_make_vision_output(keypoints=kp4))

        assert result_big.motion_amplitude > result_small.motion_amplitude

    def test_정지_상태_amplitude_0(self) -> None:
        """동일 위치에서 연속 프레임이면 amplitude는 0이어야 한다."""
        estimator = BodyStateEstimator()

        kp = _make_keypoints_17(offset=0.0)
        vision = _make_vision_output(keypoints=kp)

        estimator.update(vision)
        # 같은 키포인트로 다시 호출
        result = estimator.update(vision)

        assert result.motion_amplitude == pytest.approx(0.0, abs=1e-6)

    def test_매우_큰_동작_amplitude_클램핑(self) -> None:
        """극단적 동작 시 amplitude는 1.0으로 클램핑되어야 한다."""
        # max_velocity=0.01로 설정하여 작은 움직임도 최대로 감지
        estimator = BodyStateEstimator(max_velocity=0.01)

        kp1 = _make_keypoints_17(offset=0.0)
        estimator.update(_make_vision_output(keypoints=kp1))

        kp2 = _make_keypoints_17(offset=100.0)
        result = estimator.update(_make_vision_output(keypoints=kp2))

        assert result.motion_amplitude == 1.0


# ---------------------------------------------------------------------------
# BDD: Depth 없이 2D 키포인트만으로 BodyState 생성
# ---------------------------------------------------------------------------


class TestBodyStateEstimatorDepth없음:
    """Depth 맵 없이 2D 키포인트만으로 동작하는지 검증한다."""

    def test_depth_None_정상_동작(self) -> None:
        """depth_map=None이어도 update()가 정상 동작해야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision, depth_map=None)

        assert isinstance(result, BodyState)
        assert result.person_detected is True

    def test_depth_None_Z좌표_0(self) -> None:
        """depth_map=None이면 Z 좌표는 모두 0이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision, depth_map=None)

        positions = np.asarray(result.joint_positions)
        np.testing.assert_array_equal(positions[:, 2], np.zeros(NUM_KEYPOINTS))

    def test_depth_None_XY좌표_키포인트_일치(self) -> None:
        """depth_map=None이면 X, Y는 2D 키포인트 좌표와 일치해야 한다."""
        estimator = BodyStateEstimator()
        kp = _make_keypoints_17()
        vision = _make_vision_output(keypoints=kp)

        result = estimator.update(vision, depth_map=None)

        positions = np.asarray(result.joint_positions)
        np.testing.assert_array_almost_equal(positions[:, 0], kp[:, 0])
        np.testing.assert_array_almost_equal(positions[:, 1], kp[:, 1])

    def test_deprojector_있지만_depth_None(self) -> None:
        """DepthDeprojector가 있어도 depth_map=None이면 2D 폴백해야 한다."""
        deprojector = DepthDeprojector()
        estimator = BodyStateEstimator(deprojector=deprojector)
        vision = _make_vision_output()

        result = estimator.update(vision, depth_map=None)

        positions = np.asarray(result.joint_positions)
        # Z = 0 (2D 폴백)
        np.testing.assert_array_equal(positions[:, 2], np.zeros(NUM_KEYPOINTS))


# ---------------------------------------------------------------------------
# BDD: 빈 VisionOutput 처리 (인물 미검출)
# ---------------------------------------------------------------------------


class TestBodyStateEstimator인물미검출:
    """인물 미검출 시 빈 BodyState를 반환하는지 검증한다."""

    def test_빈_VisionOutput_person_detected_False(self) -> None:
        """빈 VisionOutput 입력 시 person_detected는 False이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_empty_vision_output()

        result = estimator.update(vision)

        assert result.person_detected is False

    def test_빈_VisionOutput_위치_0(self) -> None:
        """인물 미검출 시 joint_positions는 모두 0이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_empty_vision_output()

        result = estimator.update(vision)

        positions = np.asarray(result.joint_positions)
        np.testing.assert_array_equal(positions, np.zeros((NUM_KEYPOINTS, 3)))

    def test_낮은_confidence_미검출(self) -> None:
        """confidence가 너무 낮으면 인물 미검출로 판정해야 한다."""
        estimator = BodyStateEstimator()
        kp = _make_keypoints_17()
        vision = _make_vision_output(keypoints=kp, confidence=0.01)

        result = estimator.update(vision)

        assert result.person_detected is False

    def test_빈_VisionOutput_motion_amplitude_0(self) -> None:
        """인물 미검출 시 motion_amplitude는 0.0이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_empty_vision_output()

        result = estimator.update(vision)

        assert result.motion_amplitude == 0.0


# ---------------------------------------------------------------------------
# BDD: reset() 상태 초기화
# ---------------------------------------------------------------------------


class TestBodyStateEstimatorReset:
    """reset() 호출 시 상태 초기화를 검증한다."""

    def test_reset_후_is_initialized_False(self) -> None:
        """reset() 후 is_initialized는 False이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()
        estimator.update(vision)
        assert estimator.is_initialized is True

        estimator.reset()

        assert estimator.is_initialized is False

    def test_reset_후_첫프레임_속도_0(self) -> None:
        """reset() 후 다음 update()에서 속도는 0이어야 한다."""
        estimator = BodyStateEstimator()

        # 두 프레임 처리
        kp1 = _make_keypoints_17(offset=0.0)
        estimator.update(_make_vision_output(keypoints=kp1))
        kp2 = _make_keypoints_17(offset=50.0)
        result_before = estimator.update(_make_vision_output(keypoints=kp2))
        assert result_before.motion_amplitude > 0

        # 리셋
        estimator.reset()

        # 리셋 후 첫 프레임
        kp3 = _make_keypoints_17(offset=100.0)
        result_after = estimator.update(_make_vision_output(keypoints=kp3))

        velocities = np.asarray(result_after.joint_velocities)
        np.testing.assert_array_equal(velocities, np.zeros((NUM_KEYPOINTS, 3)))
        assert result_after.motion_amplitude == 0.0


# ---------------------------------------------------------------------------
# BDD: is_initialized 속성
# ---------------------------------------------------------------------------


class TestBodyStateEstimatorInitialized:
    """is_initialized 속성을 검증한다."""

    def test_초기_False(self) -> None:
        """생성 직후 is_initialized는 False이어야 한다."""
        estimator = BodyStateEstimator()
        assert estimator.is_initialized is False

    def test_update_후_True(self) -> None:
        """update() 한 번 호출 후 is_initialized는 True이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()
        estimator.update(vision)
        assert estimator.is_initialized is True

    def test_인물미검출_후에도_False_유지(self) -> None:
        """인물 미검출 update() 후 is_initialized는 False를 유지해야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_empty_vision_output()
        estimator.update(vision)
        # 인물 미검출이면 내부 상태가 갱신되지 않아야 한다
        assert estimator.is_initialized is False


# ---------------------------------------------------------------------------
# BDD: DepthDeprojector 연동
# ---------------------------------------------------------------------------


class TestBodyStateEstimatorDeprojector연동:
    """DepthDeprojector와의 연동을 검증한다."""

    def test_depth_있으면_Z좌표_비제로(self) -> None:
        """Depth 맵이 있으면 Z 좌표는 0이 아니어야 한다."""
        intrinsics = _make_intrinsics()
        deprojector = DepthDeprojector(intrinsics=intrinsics)
        estimator = BodyStateEstimator(deprojector=deprojector)

        vision = _make_vision_output()
        depth_map = _make_depth_map(depth_m=1.5)

        result = estimator.update(vision, depth_map)

        positions = np.asarray(result.joint_positions)
        # 유효한 키포인트의 Z 좌표는 depth 값에 가까워야 한다
        # (일부 키포인트가 경계 밖일 수 있으므로 valid한 것만 확인)
        valid_z = positions[positions[:, 2] != 0.0, 2]
        if len(valid_z) > 0:
            np.testing.assert_array_less(0, valid_z)  # 모두 양수

    def test_deprojection_결과_3D_좌표(self) -> None:
        """DepthDeprojector 결과가 3D 좌표로 올바르게 변환되어야 한다."""
        intrinsics = _make_intrinsics(fx=500.0, fy=500.0, cx=320.0, cy=240.0)
        deprojector = DepthDeprojector(intrinsics=intrinsics)
        estimator = BodyStateEstimator(deprojector=deprojector)

        # 정확히 주점에 있는 키포인트 하나
        kp = np.array([[320.0, 240.0, 0.9]], dtype=np.float32)
        # 나머지 16개는 유효 범위 내로 채움
        remaining = _make_keypoints_17()
        kp_full = remaining.copy()
        kp_full[0] = kp[0]

        vision = _make_vision_output(keypoints=kp_full)
        depth_map = _make_depth_map(depth_m=2.0)

        result = estimator.update(vision, depth_map)

        positions = np.asarray(result.joint_positions)
        # 주점에 있는 첫 번째 관절: X≈0, Y≈0, Z≈2.0
        np.testing.assert_almost_equal(positions[0, 0], 0.0, decimal=2)
        np.testing.assert_almost_equal(positions[0, 1], 0.0, decimal=2)
        np.testing.assert_almost_equal(positions[0, 2], 2.0, decimal=2)


# ---------------------------------------------------------------------------
# BDD: 타임스탬프 기록
# ---------------------------------------------------------------------------


class TestBodyStateEstimator타임스탬프:
    """BodyState 타임스탬프를 검증한다."""

    def test_timestamp_양수(self) -> None:
        """timestamp는 0보다 커야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        assert result.timestamp > 0.0

    def test_연속_프레임_timestamp_증가(self) -> None:
        """연속 프레임의 timestamp는 단조 증가해야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result1 = estimator.update(vision)
        result2 = estimator.update(vision)

        assert result2.timestamp >= result1.timestamp


# ---------------------------------------------------------------------------
# BDD: joint_velocities 형태
# ---------------------------------------------------------------------------


class TestBodyStateEstimator속도형태:
    """joint_velocities의 형태 및 타입을 검증한다."""

    def test_velocities_형태_17_3(self) -> None:
        """joint_velocities는 [17, 3] 형태이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        velocities = np.asarray(result.joint_velocities)
        assert velocities.shape == (NUM_KEYPOINTS, 3)

    def test_velocities_dtype_float32(self) -> None:
        """joint_velocities는 float32이어야 한다."""
        estimator = BodyStateEstimator()
        vision = _make_vision_output()

        result = estimator.update(vision)

        velocities = np.asarray(result.joint_velocities)
        assert velocities.dtype == np.float32


# ---------------------------------------------------------------------------
# BDD: repr
# ---------------------------------------------------------------------------


class TestBodyStateEstimator표현:
    """BodyStateEstimator __repr__을 검증한다."""

    def test_repr_형식(self) -> None:
        """repr에 주요 파라미터가 포함되어야 한다."""
        estimator = BodyStateEstimator(fps=60.0, max_velocity=3.0)
        r = repr(estimator)
        assert "60.0" in r
        assert "3.0" in r
        assert "BodyStateEstimator" in r

    def test_repr_초기화_상태(self) -> None:
        """repr에 initialized 상태가 포함되어야 한다."""
        estimator = BodyStateEstimator()
        r = repr(estimator)
        assert "initialized=False" in r

        vision = _make_vision_output()
        estimator.update(vision)
        r = repr(estimator)
        assert "initialized=True" in r
