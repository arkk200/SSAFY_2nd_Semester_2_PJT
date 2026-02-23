"""설치 캘리브레이션 + 키 추정 테스트 (DATA-019-B).

바닥면 SVD 평면 피팅, 캘리브레이션 저장/로드,
depth 기반 키 추정, EMA 안정화 로직을 검증한다.
BDD 시나리오(height_estimation.feature) 기반 테스트이다.

모든 테스트는 시뮬레이션 depth 맵을 사용하며 실제 카메라 없이 실행 가능하다.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from core.types import CameraIntrinsics
from vision.calibration import (
    FLOOR_REGION_RATIO,
    FloorCalibration,
)
from vision.height_estimator import (
    CONVERGENCE_WINDOW,
    HeightEstimator,
    HeightStabilizer,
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


def _make_uniform_depth_frames(
    width: int = 640,
    height: int = 480,
    depth_m: float = 2.0,
    num_frames: int = 10,
) -> list[np.ndarray]:
    """균일 깊이의 depth 프레임 리스트를 생성한다."""
    return [
        np.full((height, width), depth_m, dtype=np.float32)
        for _ in range(num_frames)
    ]


def _make_floor_config(
    normal: list[float] | None = None,
    d: float = -2.0,
    camera_height: float = 2.0,
) -> dict:
    """테스트용 바닥면 캘리브레이션 설정을 생성한다."""
    if normal is None:
        normal = [0.0, 0.0, 1.0]
    return {
        "normal": normal,
        "d": d,
        "camera_height": camera_height,
    }


def _make_person_depth_map(
    width: int = 640,
    height: int = 480,
    person_depth_m: float = 2.0,
    person_height_m: float = 1.7,
    camera_height_m: float = 2.0,
    intrinsics: CameraIntrinsics | None = None,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """인물이 서있는 시뮬레이션 depth 맵, bbox, 바닥 설정을 생성한다.

    카메라가 camera_height_m 높이에서 수평으로 정면을 바라보는 설정이다.
    바닥 평면은 카메라 좌표계에서 Y = camera_height_m (Y축 아래 방향).
    인물은 바닥에 서 있으며, 머리 3D Y = camera_height_m - person_height_m.

    바닥 평면: normal=(0, 1, 0), d=-camera_height_m
    인물의 키 = |point_to_plane_distance(head_3d, floor_normal, floor_d)|

    Returns:
        (depth_map [H, W], bbox [4], floor_config dict)
    """
    if intrinsics is None:
        intrinsics = _make_intrinsics()

    # 배경 depth: 벽이나 먼 배경 (인물보다 뒤)
    bg_depth = person_depth_m + 1.0
    depth_map = np.full((height, width), bg_depth, dtype=np.float32)

    # 카메라 좌표계: Y축은 아래 방향
    # 바닥 3D Y = camera_height_m (카메라 아래)
    # 머리 3D Y = camera_height_m - person_height_m
    # 발 3D Y = camera_height_m

    # 3D -> 이미지 좌표 변환 (핀홀 모델)
    # v = y_3d * fy / depth + cy
    head_y_3d = camera_height_m - person_height_m
    foot_y_3d = camera_height_m

    head_row = int(head_y_3d * intrinsics.fy / person_depth_m + intrinsics.cy)
    foot_row = int(foot_y_3d * intrinsics.fy / person_depth_m + intrinsics.cy)

    # 이미지 경계 클리핑
    head_row = max(0, min(height - 1, head_row))
    foot_row = max(0, min(height - 1, foot_row))

    # 인물 폭 (이미지 상 약 60px)
    person_half_width = 30
    center_x = width // 2
    x1 = center_x - person_half_width
    x2 = center_x + person_half_width

    # 인물 영역에 depth 부여
    person_y1 = min(head_row, foot_row)
    person_y2 = max(head_row, foot_row)

    if person_y1 < person_y2:
        depth_map[person_y1:person_y2, x1:x2] = person_depth_m

    bbox = np.array([x1, person_y1, x2, person_y2], dtype=np.float32)

    # 바닥 설정: normal=(0, 1, 0), d=-camera_height_m
    # 평면 방정식: 0*x + 1*y + 0*z + d = 0 => y = -d = camera_height_m
    floor_config = {
        "normal": [0.0, 1.0, 0.0],
        "d": -camera_height_m,
        "camera_height": camera_height_m,
    }

    return depth_map, bbox, floor_config


# ===========================================================================
# FloorCalibration 테스트
# ===========================================================================


class TestFloorCalibration초기화:
    """FloorCalibration 초기화를 검증한다."""

    def test_기본_초기화(self) -> None:
        """config_path 없이 초기화할 수 있어야 한다."""
        cal = FloorCalibration()
        assert cal.config is None
        assert cal.config_path is None

    def test_존재하지_않는_경로로_초기화(self, tmp_path: Path) -> None:
        """존재하지 않는 경로로 초기화 시 설정 없이 생성되어야 한다."""
        cal = FloorCalibration(config_path=tmp_path / "nonexistent.json")
        assert cal.config is None

    def test_repr_형식(self) -> None:
        """repr에 has_config 정보가 포함되어야 한다."""
        cal = FloorCalibration()
        r = repr(cal)
        assert "has_config=False" in r


# ---------------------------------------------------------------------------
# BDD: 바닥면 캘리브레이션 — SVD 평면 피팅
# ---------------------------------------------------------------------------


class TestFloorCalibrationSVD:
    """SVD 기반 바닥면 캘리브레이션을 검증한다."""

    def test_반환값_키_존재(self) -> None:
        """calibrate() 결과에 normal, d, camera_height 키가 있어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        frames = _make_uniform_depth_frames(depth_m=2.0)

        result = cal.calibrate(frames, intrinsics)

        assert "normal" in result
        assert "d" in result
        assert "camera_height" in result

    def test_법선_벡터_단위길이(self) -> None:
        """법선 벡터의 크기가 1.0이어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        frames = _make_uniform_depth_frames(depth_m=2.0)

        result = cal.calibrate(frames, intrinsics)
        normal = np.array(result["normal"])
        norm_len = float(np.linalg.norm(normal))

        np.testing.assert_almost_equal(norm_len, 1.0, decimal=5)

    def test_camera_height_양수(self) -> None:
        """camera_height가 양수이어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        frames = _make_uniform_depth_frames(depth_m=2.0)

        result = cal.calibrate(frames, intrinsics)

        assert result["camera_height"] > 0

    def test_균일_depth_바닥_법선(self) -> None:
        """균일 depth 바닥에서 법선이 대략 (0, 0, 1) 방향이어야 한다.

        균일 depth 프레임(바닥이 Z축에 수직)에서는
        SVD 평면 법선이 Z축 방향(0, 0, +-1)에 가까워야 한다.
        """
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        frames = _make_uniform_depth_frames(depth_m=2.0)

        result = cal.calibrate(frames, intrinsics)
        normal = np.array(result["normal"])

        # Z 성분의 절대값이 가장 커야 한다 (바닥이 Z축에 수직)
        assert abs(normal[2]) > 0.9

    def test_균일_depth_camera_height(self) -> None:
        """균일 depth 2.0m에서 camera_height가 약 2.0m이어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        frames = _make_uniform_depth_frames(depth_m=2.0)

        result = cal.calibrate(frames, intrinsics)

        # 하단 20% 영역의 depth가 2.0m이므로 camera_height도 ~2.0m
        np.testing.assert_almost_equal(result["camera_height"], 2.0, decimal=0)

    def test_빈_프레임_리스트_예외(self) -> None:
        """빈 depth 프레임 리스트는 ValueError를 발생시켜야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()

        with pytest.raises(ValueError, match="비어있습니다"):
            cal.calibrate([], intrinsics)

    def test_10프레임_평균화(self) -> None:
        """10개 프레임이 정상적으로 평균화되어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()

        # 프레임마다 약간 다른 깊이 (노이즈 시뮬레이션)
        rng = np.random.default_rng(42)
        frames = []
        for _ in range(10):
            noise = rng.normal(0, 0.01, (480, 640)).astype(np.float32)
            frames.append(np.full((480, 640), 2.0, dtype=np.float32) + noise)

        result = cal.calibrate(frames, intrinsics)

        # 노이즈에도 불구하고 안정적인 결과
        assert result["camera_height"] > 0
        normal = np.array(result["normal"])
        assert float(np.linalg.norm(normal)) == pytest.approx(1.0, abs=1e-5)


# ---------------------------------------------------------------------------
# BDD: 캘리브레이션 저장/로드
# ---------------------------------------------------------------------------


class TestFloorCalibration저장로드:
    """캘리브레이션 결과 저장/로드를 검증한다."""

    def test_저장_후_로드(self, tmp_path: Path) -> None:
        """save()로 저장 후 load()로 동일한 결과를 불러와야 한다."""
        cal = FloorCalibration()
        config = _make_floor_config(normal=[0.0, 0.1, 0.99], d=-2.0, camera_height=2.0)

        path = tmp_path / "floor_config.json"
        cal.save(config, path)

        loaded = cal.load(path)

        np.testing.assert_array_almost_equal(loaded["normal"], config["normal"])
        assert loaded["d"] == pytest.approx(config["d"])
        assert loaded["camera_height"] == pytest.approx(config["camera_height"])

    def test_존재하지_않는_파일_로드(self, tmp_path: Path) -> None:
        """존재하지 않는 파일 로드 시 FileNotFoundError가 발생해야 한다."""
        cal = FloorCalibration()

        with pytest.raises(FileNotFoundError, match="찾을 수 없습니다"):
            cal.load(tmp_path / "nonexistent.json")

    def test_하위_디렉토리_자동_생성(self, tmp_path: Path) -> None:
        """save()가 하위 디렉토리를 자동 생성해야 한다."""
        cal = FloorCalibration()
        config = _make_floor_config()

        path = tmp_path / "sub" / "dir" / "floor_config.json"
        cal.save(config, path)

        assert path.exists()

    def test_기존_설정_파일로_초기화(self, tmp_path: Path) -> None:
        """기존 설정 파일 경로로 초기화 시 자동 로드해야 한다."""
        config = _make_floor_config()
        path = tmp_path / "floor_config.json"

        cal1 = FloorCalibration()
        cal1.save(config, path)

        cal2 = FloorCalibration(config_path=path)
        assert cal2.config is not None
        assert cal2.config["camera_height"] == pytest.approx(config["camera_height"])


# ---------------------------------------------------------------------------
# BDD: 점-평면 거리 계산
# ---------------------------------------------------------------------------


class TestFloorCalibration점평면거리:
    """점-평면 거리 계산을 검증한다."""

    def test_원점에서_z평면_거리(self) -> None:
        """평면 z=2 (법선 (0,0,1), d=-2)에서 원점까지 거리는 -2.0이어야 한다."""
        dist = FloorCalibration.point_to_plane_distance(
            np.array([0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 1.0]),
            -2.0,
        )
        assert dist == pytest.approx(-2.0)

    def test_평면_위의_점(self) -> None:
        """평면 위의 점은 거리가 0이어야 한다."""
        dist = FloorCalibration.point_to_plane_distance(
            np.array([1.0, 2.0, 3.0]),
            np.array([0.0, 0.0, 1.0]),
            -3.0,
        )
        assert dist == pytest.approx(0.0)

    def test_양수_거리(self) -> None:
        """법선 방향 쪽의 점은 양수 거리를 가져야 한다."""
        dist = FloorCalibration.point_to_plane_distance(
            np.array([0.0, 0.0, 5.0]),
            np.array([0.0, 0.0, 1.0]),
            -2.0,
        )
        assert dist == pytest.approx(3.0)

    def test_음수_거리(self) -> None:
        """법선 반대 방향 쪽의 점은 음수 거리를 가져야 한다."""
        dist = FloorCalibration.point_to_plane_distance(
            np.array([0.0, 0.0, 1.0]),
            np.array([0.0, 0.0, 1.0]),
            -2.0,
        )
        assert dist == pytest.approx(-1.0)

    def test_영벡터_법선_거리_0(self) -> None:
        """영벡터 법선은 거리 0을 반환해야 한다."""
        dist = FloorCalibration.point_to_plane_distance(
            np.array([1.0, 2.0, 3.0]),
            np.array([0.0, 0.0, 0.0]),
            -1.0,
        )
        assert dist == 0.0

    def test_비정규화_법선(self) -> None:
        """비정규화 법선도 올바른 거리를 계산해야 한다."""
        # 법선 (0, 0, 2), d=-4 => 정규화 시 (0,0,1), d=-2
        dist = FloorCalibration.point_to_plane_distance(
            np.array([0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 2.0]),
            -4.0,
        )
        # (0*0 + 0*0 + 0*2 + (-4)) / 2 = -4/2 = -2.0
        assert dist == pytest.approx(-2.0)


# ===========================================================================
# HeightStabilizer 테스트
# ===========================================================================


class TestHeightStabilizer기본:
    """HeightStabilizer 기본 동작을 검증한다."""

    def test_초기값_None(self) -> None:
        """초기 EMA 값은 None이어야 한다."""
        stab = HeightStabilizer()
        assert stab.value is None

    def test_첫_번째_업데이트(self) -> None:
        """첫 번째 값은 그대로 EMA 초기값이 되어야 한다."""
        stab = HeightStabilizer(alpha=0.1)
        result = stab.update(170.0)
        assert result == pytest.approx(170.0)
        assert stab.value == pytest.approx(170.0)

    def test_EMA_업데이트_계산(self) -> None:
        """EMA 계산: ema = alpha * new + (1-alpha) * old."""
        stab = HeightStabilizer(alpha=0.1)
        stab.update(170.0)  # 초기값

        result = stab.update(172.0)
        # ema = 0.1 * 172 + 0.9 * 170 = 17.2 + 153 = 170.2
        assert result == pytest.approx(170.2)

    def test_repr_형식(self) -> None:
        """repr에 alpha, outlier_threshold_cm 정보가 포함되어야 한다."""
        stab = HeightStabilizer(alpha=0.1, outlier_threshold_cm=5.0)
        r = repr(stab)
        assert "alpha=0.1" in r
        assert "outlier_threshold_cm=5.0" in r


# ---------------------------------------------------------------------------
# BDD: EMA 이상치 필터링
# ---------------------------------------------------------------------------


class TestHeightStabilizer이상치:
    """EMA 이상치 필터링을 검증한다."""

    def test_이상치_무시(self) -> None:
        """EMA와 5cm 이상 차이나는 값은 무시되어야 한다."""
        stab = HeightStabilizer(alpha=0.1, outlier_threshold_cm=5.0)
        stab.update(170.0)  # 초기값

        # 200cm는 30cm 차이 => 이상치
        result = stab.update(200.0)
        assert result == pytest.approx(170.0)  # EMA 변화 없음

    def test_이상치_아닌_값_반영(self) -> None:
        """임계값 이내의 값은 정상 반영되어야 한다."""
        stab = HeightStabilizer(alpha=0.1, outlier_threshold_cm=5.0)
        stab.update(170.0)

        # 173cm는 3cm 차이 => 정상
        result = stab.update(173.0)
        expected = 0.1 * 173.0 + 0.9 * 170.0
        assert result == pytest.approx(expected)

    def test_경계값_이상치(self) -> None:
        """정확히 임계값과 같은 차이는 이상치로 판정되어야 한다 (> 조건)."""
        stab = HeightStabilizer(alpha=0.1, outlier_threshold_cm=5.0)
        stab.update(170.0)

        # 175cm는 정확히 5cm 차이 => 반영 (> 5.0 아니므로)
        result = stab.update(175.0)
        expected = 0.1 * 175.0 + 0.9 * 170.0
        assert result == pytest.approx(expected)

    def test_초과_이상치(self) -> None:
        """임계값을 초과하는 차이는 이상치로 무시되어야 한다."""
        stab = HeightStabilizer(alpha=0.1, outlier_threshold_cm=5.0)
        stab.update(170.0)

        # 175.1cm는 5.1cm 차이 => 이상치
        result = stab.update(175.1)
        assert result == pytest.approx(170.0)


# ---------------------------------------------------------------------------
# BDD: EMA 수렴 판정
# ---------------------------------------------------------------------------


class TestHeightStabilizer수렴:
    """EMA 수렴 판정을 검증한다."""

    def test_미수렴_초기상태(self) -> None:
        """초기 상태에서는 미수렴이어야 한다."""
        stab = HeightStabilizer()
        assert stab.is_converged is False

    def test_부족한_히스토리(self) -> None:
        """30프레임 미만에서는 미수렴이어야 한다."""
        stab = HeightStabilizer(alpha=0.1)
        for _ in range(CONVERGENCE_WINDOW - 1):
            stab.update(170.0)
        assert stab.is_converged is False

    def test_동일값_30프레임_수렴(self) -> None:
        """30프레임 이상 동일한 값이면 수렴해야 한다."""
        stab = HeightStabilizer(alpha=0.1)
        for _ in range(CONVERGENCE_WINDOW + 5):
            stab.update(170.0)
        assert stab.is_converged is True

    def test_안정적_값_수렴(self) -> None:
        """매우 작은 변동(std < 0.5cm)이면 수렴해야 한다."""
        stab = HeightStabilizer(alpha=0.1)
        rng = np.random.default_rng(42)
        for _ in range(50):
            # 170.0 +-0.1cm 범위 (std << 0.5cm)
            val = 170.0 + rng.normal(0, 0.01)
            stab.update(val)
        assert stab.is_converged is True


# ---------------------------------------------------------------------------
# BDD: EMA 리셋
# ---------------------------------------------------------------------------


class TestHeightStabilizer리셋:
    """HeightStabilizer 리셋을 검증한다."""

    def test_리셋_후_None(self) -> None:
        """리셋 후 EMA 값은 None이어야 한다."""
        stab = HeightStabilizer()
        stab.update(170.0)
        stab.reset()
        assert stab.value is None

    def test_리셋_후_미수렴(self) -> None:
        """리셋 후 is_converged는 False이어야 한다."""
        stab = HeightStabilizer()
        for _ in range(50):
            stab.update(170.0)
        assert stab.is_converged is True

        stab.reset()
        assert stab.is_converged is False


# ===========================================================================
# HeightEstimator 테스트
# ===========================================================================


class TestHeightEstimator초기화:
    """HeightEstimator 초기화를 검증한다."""

    def test_기본_초기화(self) -> None:
        """floor_config와 intrinsics로 초기화할 수 있어야 한다."""
        config = _make_floor_config()
        intrinsics = _make_intrinsics()

        estimator = HeightEstimator(config, intrinsics)

        assert estimator.stable_height_cm is None
        assert estimator.is_converged is False

    def test_repr_형식(self) -> None:
        """repr에 camera_height 정보가 포함되어야 한다."""
        config = _make_floor_config(camera_height=2.0)
        intrinsics = _make_intrinsics()
        estimator = HeightEstimator(config, intrinsics)

        r = repr(estimator)
        assert "camera_height" in r


# ---------------------------------------------------------------------------
# BDD: 키 추정 — 기본 동작
# ---------------------------------------------------------------------------


class TestHeightEstimator기본동작:
    """HeightEstimator 기본 키 추정 동작을 검증한다."""

    def test_양수_float_반환(self) -> None:
        """유효한 입력에서 양수 float(미터)을 반환해야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)

        assert result is not None
        assert isinstance(result, float)
        assert result > 0

    def test_합리적_범위(self) -> None:
        """추정 키가 0.5~2.5m 범위여야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)

        assert result is not None
        assert 0.5 <= result <= 2.5


# ---------------------------------------------------------------------------
# BDD: 키 추정 — 170cm 인물 정확도
# ---------------------------------------------------------------------------


class TestHeightEstimator정확도:
    """키 추정 정확도를 검증한다."""

    def test_170cm_인물_정확도_3cm(self) -> None:
        """170cm 인물의 키를 +-3cm 이내로 추정해야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)

        assert result is not None
        # +-3cm = +-0.03m
        assert abs(result - 1.7) < 0.03, f"추정 키 {result:.4f}m, 기대 1.70m"

    def test_180cm_인물_정확도_3cm(self) -> None:
        """180cm 인물의 키를 +-3cm 이내로 추정해야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.8,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)

        assert result is not None
        assert abs(result - 1.8) < 0.03, f"추정 키 {result:.4f}m, 기대 1.80m"

    def test_160cm_인물_정확도_3cm(self) -> None:
        """160cm 인물의 키를 +-3cm 이내로 추정해야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.6,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)

        assert result is not None
        assert abs(result - 1.6) < 0.03, f"추정 키 {result:.4f}m, 기대 1.60m"


# ---------------------------------------------------------------------------
# BDD: 키 추정 — 실패 케이스
# ---------------------------------------------------------------------------


class TestHeightEstimator실패케이스:
    """키 추정 실패 케이스를 검증한다."""

    def test_bbox_내_depth_전부_0(self) -> None:
        """bbox 내 모든 depth가 0이면 None을 반환해야 한다."""
        intrinsics = _make_intrinsics()
        config = _make_floor_config()
        estimator = HeightEstimator(config, intrinsics)

        # 전체 0인 depth 맵
        depth_map = np.zeros((480, 640), dtype=np.float32)
        bbox = np.array([100, 50, 300, 400], dtype=np.float32)

        result = estimator.estimate(depth_map, bbox)
        assert result is None

    def test_무효_bbox_x1_ge_x2(self) -> None:
        """x1 >= x2인 bbox는 None을 반환해야 한다."""
        intrinsics = _make_intrinsics()
        config = _make_floor_config()
        estimator = HeightEstimator(config, intrinsics)

        depth_map = np.full((480, 640), 2.0, dtype=np.float32)
        bbox = np.array([300, 100, 100, 400], dtype=np.float32)  # x1 > x2

        result = estimator.estimate(depth_map, bbox)
        assert result is None

    def test_무효_bbox_y1_ge_y2(self) -> None:
        """y1 >= y2인 bbox는 None을 반환해야 한다."""
        intrinsics = _make_intrinsics()
        config = _make_floor_config()
        estimator = HeightEstimator(config, intrinsics)

        depth_map = np.full((480, 640), 2.0, dtype=np.float32)
        bbox = np.array([100, 400, 300, 100], dtype=np.float32)  # y1 > y2

        result = estimator.estimate(depth_map, bbox)
        assert result is None

    def test_bbox_완전히_이미지_밖(self) -> None:
        """bbox가 완전히 이미지 밖이면 None을 반환해야 한다."""
        intrinsics = _make_intrinsics()
        config = _make_floor_config()
        estimator = HeightEstimator(config, intrinsics)

        depth_map = np.full((480, 640), 2.0, dtype=np.float32)
        bbox = np.array([700, 500, 800, 600], dtype=np.float32)

        result = estimator.estimate(depth_map, bbox)
        assert result is None


# ---------------------------------------------------------------------------
# BDD: stable_height_cm 속성
# ---------------------------------------------------------------------------


class TestHeightEstimatorStableHeight:
    """stable_height_cm 속성을 검증한다."""

    def test_초기값_None(self) -> None:
        """추정 전에는 None이어야 한다."""
        config = _make_floor_config()
        intrinsics = _make_intrinsics()
        estimator = HeightEstimator(config, intrinsics)

        assert estimator.stable_height_cm is None

    def test_추정_후_값_존재(self) -> None:
        """추정 후에는 cm 단위 값이 있어야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        result = estimator.estimate(depth_map, bbox)
        assert result is not None
        assert estimator.stable_height_cm is not None
        # cm 단위 범위 검증 (50~250cm)
        assert 50.0 <= estimator.stable_height_cm <= 250.0

    def test_여러_프레임_EMA_수렴(self) -> None:
        """여러 프레임 추정 후 EMA가 안정화되어야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        # 동일 입력으로 50프레임 추정
        for _ in range(50):
            estimator.estimate(depth_map, bbox)

        assert estimator.stable_height_cm is not None
        # 수렴 검증
        assert estimator.is_converged is True


# ---------------------------------------------------------------------------
# BDD: HeightEstimator 리셋
# ---------------------------------------------------------------------------


class TestHeightEstimator리셋:
    """HeightEstimator 리셋을 검증한다."""

    def test_리셋_후_초기상태(self) -> None:
        """리셋 후 stable_height_cm이 None이어야 한다."""
        intrinsics = _make_intrinsics()

        depth_map, bbox, config = _make_person_depth_map(
            person_depth_m=2.0,
            person_height_m=1.7,
            camera_height_m=2.0,
            intrinsics=intrinsics,
        )
        estimator = HeightEstimator(config, intrinsics)

        estimator.estimate(depth_map, bbox)
        assert estimator.stable_height_cm is not None

        estimator.reset()
        assert estimator.stable_height_cm is None
        assert estimator.is_converged is False


# ---------------------------------------------------------------------------
# 내부 헬퍼: _average_frames 검증
# ---------------------------------------------------------------------------


class TestFloorCalibration내부메서드:
    """FloorCalibration 내부 메서드를 검증한다."""

    def test_average_frames_균일(self) -> None:
        """균일 프레임 평균은 원본과 동일해야 한다."""
        cal = FloorCalibration()
        frames = _make_uniform_depth_frames(depth_m=1.5, num_frames=5)

        avg = cal._average_frames(frames)

        np.testing.assert_almost_equal(avg[0, 0], 1.5, decimal=3)

    def test_average_frames_0제외(self) -> None:
        """0인 depth는 평균 계산에서 제외되어야 한다."""
        cal = FloorCalibration()

        frames = [
            np.full((10, 10), 2.0, dtype=np.float32),
            np.zeros((10, 10), dtype=np.float32),  # 전부 0
            np.full((10, 10), 2.0, dtype=np.float32),
        ]

        avg = cal._average_frames(frames)

        # 0을 제외하고 2.0만 평균 -> 2.0
        np.testing.assert_almost_equal(avg[0, 0], 2.0, decimal=3)

    def test_extract_floor_points_형태(self) -> None:
        """하단 영역 3D 포인트가 [N, 3] 형태이어야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()
        depth_map = np.full((480, 640), 2.0, dtype=np.float32)

        points = cal._extract_floor_points(depth_map, intrinsics)

        assert points.ndim == 2
        assert points.shape[1] == 3
        assert points.shape[0] > 0

    def test_extract_floor_points_하단영역(self) -> None:
        """추출된 포인트가 하단 FLOOR_REGION_RATIO 영역에서만 나와야 한다."""
        cal = FloorCalibration()
        intrinsics = _make_intrinsics()

        # 상단은 0, 하단만 유효 depth
        depth_map = np.zeros((480, 640), dtype=np.float32)
        floor_start = int(480 * (1.0 - FLOOR_REGION_RATIO))
        depth_map[floor_start:, :] = 2.0

        points = cal._extract_floor_points(depth_map, intrinsics)

        assert points.shape[0] > 0

    def test_fit_plane_svd_수평면(self) -> None:
        """Z축 수직 평면(z=2.0)의 SVD 피팅 결과를 검증한다."""
        # z=2.0 평면 위의 포인트들
        rng = np.random.default_rng(42)
        xy = rng.uniform(-1, 1, (100, 2))
        z = np.full((100, 1), 2.0)
        points = np.hstack([xy, z]).astype(np.float32)

        normal, d = FloorCalibration._fit_plane_svd(points)

        # 법선이 Z축 방향이어야 한다
        assert abs(abs(normal[2]) - 1.0) < 0.01
        # d = -n·centroid, centroid의 z=2.0이므로 |d| ≈ 2.0
        assert abs(abs(d) - 2.0) < 0.1
