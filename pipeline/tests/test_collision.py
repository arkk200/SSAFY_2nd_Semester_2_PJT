"""Body SDF 충돌 처리 단위 테스트.

BDD 시나리오(pipeline/tests/features/collision.feature)를 일반 pytest로 구현한다.
BodySDF 타원체 모델 초기화, SDF 쿼리, 그래디언트 계산, CollisionHandler 충돌 해결을
검증한다.

numpy 기반 CPU 구현이므로 GPU 없이 모든 테스트가 통과해야 한다.
"""

from __future__ import annotations

import numpy as np
import pytest

from physics.collision import (
    DEFAULT_COLLISION_MARGIN,
    NUM_BODY_PARTS,
    BodySDF,
    CollisionHandler,
)

# ---------------------------------------------------------------------------
# 테스트 픽스처: COCO 17 키포인트 (직립 자세)
# ---------------------------------------------------------------------------

# 직립 자세의 COCO 17 키포인트 (미터 단위)
# 키포인트 순서: 코, 왼눈, 오른눈, 왼귀, 오른귀,
#               왼어깨, 오른어깨, 왼팔꿈치, 오른팔꿈치, 왼손목, 오른손목,
#               왼엉덩이, 오른엉덩이, 왼무릎, 오른무릎, 왼발목, 오른발목
STANDING_JOINTS = np.array(
    [
        [0.00, 1.70, 0.00],  # 0: 코
        [-0.03, 1.72, 0.00],  # 1: 왼눈
        [0.03, 1.72, 0.00],  # 2: 오른눈
        [-0.08, 1.70, -0.02],  # 3: 왼귀
        [0.08, 1.70, -0.02],  # 4: 오른귀
        [-0.20, 1.45, 0.00],  # 5: 왼어깨
        [0.20, 1.45, 0.00],  # 6: 오른어깨
        [-0.28, 1.15, 0.00],  # 7: 왼팔꿈치
        [0.28, 1.15, 0.00],  # 8: 오른팔꿈치
        [-0.30, 0.85, 0.00],  # 9: 왼손목
        [0.30, 0.85, 0.00],  # 10: 오른손목
        [-0.10, 1.00, 0.00],  # 11: 왼엉덩이
        [0.10, 1.00, 0.00],  # 12: 오른엉덩이
        [-0.10, 0.55, 0.00],  # 13: 왼무릎
        [0.10, 0.55, 0.00],  # 14: 오른무릎
        [-0.10, 0.05, 0.00],  # 15: 왼발목
        [0.10, 0.05, 0.00],  # 16: 오른발목
    ],
    dtype=np.float32,
)


@pytest.fixture()
def standing_joints() -> np.ndarray:
    """직립 자세 COCO 17 키포인트를 반환한다."""
    return STANDING_JOINTS.copy()


@pytest.fixture()
def body_sdf(standing_joints: np.ndarray) -> BodySDF:
    """관절 위치가 설정된 BodySDF를 반환한다."""
    sdf = BodySDF()
    sdf.update(standing_joints)
    return sdf


@pytest.fixture()
def collision_handler(body_sdf: BodySDF) -> CollisionHandler:
    """기본 CollisionHandler를 반환한다."""
    return CollisionHandler(body_sdf, margin=DEFAULT_COLLISION_MARGIN)


# ---------------------------------------------------------------------------
# 유틸리티: 의류 메쉬 생성
# ---------------------------------------------------------------------------


def _create_clothing_around_body(
    joints: np.ndarray,
    offset: float = 0.03,
    num_points: int = 200,
) -> np.ndarray:
    """신체 주변에 의류 정점을 생성한다.

    몸통과 팔/다리 주변에 약간의 오프셋을 두고 점을 배치한다.

    Args:
        joints: COCO 17 키포인트 [17, 3]
        offset: 표면으로부터의 오프셋 (미터)
        num_points: 생성할 점 수

    Returns:
        의류 정점 배열 [num_points, 3]
    """
    rng = np.random.default_rng(42)
    points = []

    # 몸통 주변 점
    shoulder_mid = (joints[5] + joints[6]) / 2.0
    hip_mid = (joints[11] + joints[12]) / 2.0

    for _ in range(num_points):
        # 몸통 중심 근처에서 랜덤 점 생성
        t = rng.uniform(0, 1)
        base = shoulder_mid * (1 - t) + hip_mid * t
        # 옆으로 오프셋
        angle = rng.uniform(0, 2 * np.pi)
        r = offset + rng.uniform(0.0, 0.05)
        dx = r * np.cos(angle)
        dz = r * np.sin(angle)
        points.append([base[0] + dx, base[1], base[2] + dz])

    return np.array(points, dtype=np.float32)


# ===========================================================================
# Scenario: 타원체 모델 초기화
# ===========================================================================


class TestEllipsoidInit:
    """타원체 모델 초기화 시나리오 테스트."""

    def test_10개_타원체가_초기화되어야_한다(self) -> None:
        """Given COCO 17 키포인트가 준비되어 있다
        When BodySDF를 생성한다
        Then 10개의 신체 부위 타원체가 초기화되어야 한다
        """
        sdf = BodySDF()
        assert sdf.num_parts == NUM_BODY_PARTS
        assert len(sdf.ellipsoids) == NUM_BODY_PARTS

    def test_초기_타원체_기본값이_유효하다(self) -> None:
        """초기화 직후 타원체의 기본값이 유효해야 한다."""
        sdf = BodySDF()
        for ell in sdf.ellipsoids:
            assert ell.center.shape == (3,)
            assert ell.radii.shape == (3,)
            assert ell.rotation.shape == (3, 3)
            assert np.all(ell.radii > 0), "반지름은 양수여야 합니다"


# ===========================================================================
# Scenario: 관절 위치 기반 타원체 갱신
# ===========================================================================


class TestEllipsoidUpdate:
    """관절 위치 기반 타원체 갱신 시나리오 테스트."""

    def test_갱신_후_중심과_반지름이_관절에_맞게_변경되어야_한다(
        self,
        standing_joints: np.ndarray,
    ) -> None:
        """Given BodySDF가 생성되어 있다
        When 관절 위치를 업데이트한다
        Then 각 타원체의 중심과 반지름이 관절 위치에 맞게 갱신되어야 한다
        """
        sdf = BodySDF()
        # 갱신 전 초기 상태 기록
        initial_centers = [ell.center.copy() for ell in sdf.ellipsoids]

        sdf.update(standing_joints)

        # 갱신 후 최소 하나 이상의 타원체가 변경되어야 한다
        changed = False
        for i, ell in enumerate(sdf.ellipsoids):
            if not np.allclose(ell.center, initial_centers[i]):
                changed = True
                break
        assert changed, "갱신 후 타원체 중심이 변경되어야 합니다"

    def test_초기화_플래그가_설정되어야_한다(
        self,
        standing_joints: np.ndarray,
    ) -> None:
        """갱신 후 is_initialized가 True여야 한다."""
        sdf = BodySDF()
        assert not sdf.is_initialized
        sdf.update(standing_joints)
        assert sdf.is_initialized

    def test_잘못된_shape_시_ValueError(self) -> None:
        """관절 위치 배열의 shape이 올바르지 않으면 ValueError가 발생해야 한다."""
        sdf = BodySDF()
        bad_joints = np.zeros((10, 3), dtype=np.float32)
        with pytest.raises(ValueError, match="관절 위치 배열"):
            sdf.update(bad_joints)

    def test_몸통_타원체가_어깨와_엉덩이_사이에_위치해야_한다(
        self,
        body_sdf: BodySDF,
        standing_joints: np.ndarray,
    ) -> None:
        """몸통 타원체의 중심이 어깨와 엉덩이 사이에 있어야 한다."""
        torso = body_sdf.ellipsoids[0]
        shoulder_y = (standing_joints[5][1] + standing_joints[6][1]) / 2.0
        hip_y = (standing_joints[11][1] + standing_joints[12][1]) / 2.0
        min_y, max_y = min(shoulder_y, hip_y), max(shoulder_y, hip_y)

        assert min_y <= torso.center[1] <= max_y, (
            f"몸통 중심 y({torso.center[1]:.3f})가 "
            f"어깨({shoulder_y:.3f})와 엉덩이({hip_y:.3f}) 사이여야 합니다"
        )

    def test_반지름이_모두_양수여야_한다(self, body_sdf: BodySDF) -> None:
        """모든 타원체의 반지름이 양수여야 한다."""
        for i, ell in enumerate(body_sdf.ellipsoids):
            assert np.all(ell.radii > 0), f"타원체 {i}의 반지름이 양수여야 합니다: {ell.radii}"


# ===========================================================================
# Scenario: SDF 쿼리 — 신체 내부 점
# ===========================================================================


class TestSDFQueryInside:
    """SDF 쿼리 내부 점 시나리오 테스트."""

    def test_신체_내부_점의_SDF가_음수여야_한다(
        self,
        body_sdf: BodySDF,
        standing_joints: np.ndarray,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        When 신체 내부 점의 SDF를 쿼리한다
        Then SDF 값이 음수여야 한다
        """
        # 몸통 중심 (확실히 내부)
        torso_center = body_sdf.ellipsoids[0].center
        sdf_val = body_sdf.query(torso_center.reshape(1, 3))

        assert sdf_val[0] < 0, f"몸통 중심의 SDF({sdf_val[0]:.6f})가 음수여야 합니다"

    def test_여러_타원체_중심의_SDF가_음수여야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """모든 타원체의 중심은 SDF가 음수여야 한다."""
        centers = np.array([ell.center for ell in body_sdf.ellipsoids], dtype=np.float32)
        sdf_values = body_sdf.query(centers)

        for i, val in enumerate(sdf_values):
            assert val < 0, f"타원체 {i} 중심의 SDF({val:.6f})가 음수여야 합니다"


# ===========================================================================
# Scenario: SDF 쿼리 — 신체 외부 점
# ===========================================================================


class TestSDFQueryOutside:
    """SDF 쿼리 외부 점 시나리오 테스트."""

    def test_신체_외부_점의_SDF가_양수여야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        When 신체 외부 점의 SDF를 쿼리한다
        Then SDF 값이 양수여야 한다
        """
        # 충분히 먼 점
        far_points = np.array(
            [
                [5.0, 5.0, 5.0],
                [-5.0, 0.0, 0.0],
                [0.0, 10.0, 0.0],
            ],
            dtype=np.float32,
        )
        sdf_values = body_sdf.query(far_points)

        for i, val in enumerate(sdf_values):
            assert val > 0, f"외부 점 {i}의 SDF({val:.6f})가 양수여야 합니다"

    def test_먼_거리에서_SDF가_큰_양수여야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """신체에서 매우 먼 점의 SDF는 큰 양수여야 한다."""
        very_far = np.array([[100.0, 100.0, 100.0]], dtype=np.float32)
        sdf_val = body_sdf.query(very_far)
        assert sdf_val[0] > 1.0, f"매우 먼 점의 SDF({sdf_val[0]:.2f})가 1.0 이상이어야 합니다"


# ===========================================================================
# Scenario: SDF 그래디언트 방향
# ===========================================================================


class TestSDFGradientDirection:
    """SDF 그래디언트 방향 시나리오 테스트."""

    def test_그래디언트가_표면_법선_방향이어야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        When 표면 근처 점의 그래디언트를 계산한다
        Then 그래디언트는 표면 법선 방향(외향)이어야 한다
        """
        # 여러 타원체에 대해 중심에서 바깥 방향으로 벗어난 점의 그래디언트가
        # 중심→점 방향과 같은 방향(내적 > 0)이어야 한다
        for i, ell in enumerate(body_sdf.ellipsoids):
            # 중심에서 임의 월드 방향으로 이동 (y 방향 사용 — 사지 방향과 관계없이 유효)
            offset_dir = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            surface_point = ell.center + offset_dir * float(np.max(ell.radii)) * 1.5

            grad = body_sdf.gradient(surface_point.reshape(1, 3))
            center_to_point = surface_point - ell.center
            center_to_point = center_to_point / np.linalg.norm(center_to_point)

            dot_product = float(np.dot(grad[0], center_to_point))
            # 표면 바깥이므로 그래디언트(외향)가 중심→점 방향과 같아야 한다
            assert dot_product > 0, (
                f"타원체 {i}에서 그래디언트와 중심→점 방향의 내적({dot_product:.4f})이 "
                f"양수여야 합니다"
            )


# ===========================================================================
# Scenario: SDF 그래디언트 크기
# ===========================================================================


class TestSDFGradientMagnitude:
    """SDF 그래디언트 크기 시나리오 테스트."""

    def test_그래디언트_크기가_대략_1이어야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        When 임의 점의 그래디언트를 계산한다
        Then 그래디언트의 크기는 대략 1에 가까워야 한다
        """
        # 다양한 위치의 점들
        test_points = np.array(
            [
                [0.5, 1.5, 0.5],
                [-0.5, 1.0, 0.3],
                [0.0, 0.5, -0.5],
                [0.3, 1.8, 0.2],
            ],
            dtype=np.float32,
        )

        grads = body_sdf.gradient(test_points)
        magnitudes = np.linalg.norm(grads, axis=1)

        for i, mag in enumerate(magnitudes):
            assert pytest.approx(1.0, abs=0.1) == mag, (
                f"점 {i}의 그래디언트 크기({mag:.4f})가 약 1.0이어야 합니다"
            )


# ===========================================================================
# Scenario: 관통 정점 투영
# ===========================================================================


class TestPenetrationProjection:
    """관통 정점 투영 시나리오 테스트."""

    def test_관통_정점이_표면_외부로_투영되어야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        And CollisionHandler가 margin=0.005로 생성되어 있다
        When 신체를 관통하는 정점들을 resolve한다
        Then 관통 정점이 표면 + margin 위치로 투영되어야 한다
        """
        handler = CollisionHandler(body_sdf, margin=DEFAULT_COLLISION_MARGIN)

        # 표면 근처 약간 내부에 있는 관통 정점들 (중심이 아닌 표면 30% 안쪽)
        # 실제 의류 메쉬에서 발생하는 관통은 표면 근처이지 중심까지 관통하지 않는다
        penetrating_points = []
        for ell in body_sdf.ellipsoids:
            # 타원체 표면에서 30% 안쪽 지점 (z 방향으로 오프셋)
            offset = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            inner_point = ell.center + offset * float(np.min(ell.radii)) * 0.7
            penetrating_points.append(inner_point)

        penetrating_arr = np.array(penetrating_points, dtype=np.float32)

        resolved, ratio = handler.resolve(penetrating_arr)

        # resolve 후 SDF가 margin 근처 이상이어야 한다
        resolved_sdf = body_sdf.query(resolved)
        for i, val in enumerate(resolved_sdf):
            assert val >= DEFAULT_COLLISION_MARGIN - 1e-2, (
                f"투영 후 점 {i}의 SDF({val:.6f})가 margin({DEFAULT_COLLISION_MARGIN}) "
                f"근처 이상이어야 합니다"
            )


# ===========================================================================
# Scenario: 비관통 정점은 변경되지 않음
# ===========================================================================


class TestNonPenetratingVertices:
    """비관통 정점 시나리오 테스트."""

    def test_외부_정점이_변경되지_않아야_한다(
        self,
        collision_handler: CollisionHandler,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        And CollisionHandler가 생성되어 있다
        When 신체 외부의 충분히 먼 정점들을 resolve한다
        Then 정점 좌표가 변경되지 않아야 한다
        """
        far_points = np.array(
            [
                [5.0, 5.0, 5.0],
                [-5.0, 0.0, 0.0],
                [0.0, 10.0, 0.0],
            ],
            dtype=np.float32,
        )

        resolved, ratio = collision_handler.resolve(far_points)

        np.testing.assert_allclose(
            resolved,
            far_points,
            atol=1e-6,
            err_msg="외부 정점은 변경되지 않아야 합니다",
        )
        assert ratio == pytest.approx(0.0), f"관통률({ratio})이 0이어야 합니다"


# ===========================================================================
# Scenario: 관통률 계산
# ===========================================================================


class TestPenetrationRatio:
    """관통률 계산 시나리오 테스트."""

    def test_관통률이_0과_1_사이여야_한다(
        self,
        body_sdf: BodySDF,
        collision_handler: CollisionHandler,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        And CollisionHandler가 생성되어 있다
        When 일부 관통 정점이 포함된 메쉬를 resolve한다
        Then 관통률이 0과 1 사이여야 한다
        And penetration_ratio 속성으로 조회할 수 있어야 한다
        """
        # 내부 + 외부 점 혼합
        mixed_points = np.array(
            [
                body_sdf.ellipsoids[0].center,  # 내부
                [5.0, 5.0, 5.0],  # 외부
                body_sdf.ellipsoids[1].center,  # 내부
                [-5.0, -5.0, -5.0],  # 외부
            ],
            dtype=np.float32,
        )

        resolved, ratio = collision_handler.resolve(mixed_points)

        assert 0.0 <= ratio <= 1.0, f"관통률({ratio})이 0~1 범위여야 합니다"
        assert ratio == collision_handler.penetration_ratio
        # 4개 중 2개 관통 → 약 50%
        assert ratio > 0.0, "일부 관통 정점이 있으므로 관통률이 0보다 커야 합니다"
        assert ratio < 1.0, "일부 외부 정점이 있으므로 관통률이 1보다 작아야 합니다"


# ===========================================================================
# Scenario: 관통률 5% 이내 달성
# ===========================================================================


class TestPenetrationUnder5Percent:
    """관통률 5% 이내 시나리오 테스트."""

    def test_resolve_후_관통률이_5퍼센트_이내여야_한다(
        self,
        body_sdf: BodySDF,
        standing_joints: np.ndarray,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        And CollisionHandler가 생성되어 있다
        When 신체 주변 의류 메쉬를 resolve한다
        Then resolve 후 관통률이 5% 이내여야 한다
        """
        handler = CollisionHandler(body_sdf, margin=DEFAULT_COLLISION_MARGIN)

        # 신체 주변 의류 메쉬 생성
        clothing = _create_clothing_around_body(standing_joints, offset=0.03, num_points=200)

        resolved, _ = handler.resolve(clothing)

        # resolve 후 다시 SDF 검사
        final_sdf = body_sdf.query(resolved)
        num_still_penetrating = int(np.sum(final_sdf < DEFAULT_COLLISION_MARGIN))
        final_ratio = num_still_penetrating / len(resolved)

        assert final_ratio <= 0.05, (
            f"resolve 후 관통률({final_ratio:.2%})이 5%를 초과합니다. "
            f"관통 정점 수: {num_still_penetrating}/{len(resolved)}"
        )


# ===========================================================================
# Scenario: 빈 정점 배열 처리
# ===========================================================================


class TestEmptyVertices:
    """빈 정점 배열 처리 시나리오 테스트."""

    def test_빈_배열_시_빈_결과와_관통률_0_반환(
        self,
        collision_handler: CollisionHandler,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        And CollisionHandler가 생성되어 있다
        When 빈 정점 배열을 resolve한다
        Then 빈 배열과 관통률 0.0을 반환해야 한다
        """
        empty = np.empty((0, 3), dtype=np.float32)
        resolved, ratio = collision_handler.resolve(empty)

        assert resolved.size == 0
        assert ratio == pytest.approx(0.0)
        assert collision_handler.penetration_ratio == pytest.approx(0.0)


# ===========================================================================
# Scenario: 여러 타원체 Union SDF
# ===========================================================================


class TestUnionSDF:
    """Union SDF 시나리오 테스트."""

    def test_두_타원체_사이_SDF는_가장_가까운_거리여야_한다(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """Given BodySDF에 관절 위치가 설정되어 있다
        When 두 타원체 사이 점의 SDF를 쿼리한다
        Then SDF는 가장 가까운 타원체까지의 거리여야 한다
        """
        # 몸통과 왼쪽 상박 사이의 중간 점
        torso = body_sdf.ellipsoids[0]
        left_upper = body_sdf.ellipsoids[1]
        mid_point = ((torso.center + left_upper.center) / 2.0).reshape(1, 3)

        union_sdf = body_sdf.query(mid_point)

        # 개별 타원체 SDF
        torso_sdf = body_sdf._ellipsoid_sdf(mid_point, torso)
        upper_sdf = body_sdf._ellipsoid_sdf(mid_point, left_upper)

        # Union SDF = min(개별 SDF)
        expected_min = min(float(torso_sdf[0]), float(upper_sdf[0]))
        assert union_sdf[0] <= expected_min + 1e-6, (
            f"Union SDF({union_sdf[0]:.6f})가 "
            f"min(torso={torso_sdf[0]:.6f}, upper={upper_sdf[0]:.6f}) 이하여야 합니다"
        )


# ===========================================================================
# 추가 통합 테스트
# ===========================================================================


class TestIntegration:
    """통합 테스트."""

    def test_반복_update_안정성(self, standing_joints: np.ndarray) -> None:
        """관절 위치를 여러 번 갱신해도 NaN/Inf가 없어야 한다."""
        sdf = BodySDF()
        for _ in range(10):
            # 약간의 노이즈 추가
            noisy = standing_joints + np.random.randn(17, 3).astype(np.float32) * 0.01
            sdf.update(noisy)

            for ell in sdf.ellipsoids:
                assert not np.any(np.isnan(ell.center)), "NaN이 발생하면 안 됩니다"
                assert not np.any(np.isnan(ell.radii)), "NaN이 발생하면 안 됩니다"
                assert not np.any(np.isinf(ell.center)), "Inf가 발생하면 안 됩니다"
                assert not np.any(np.isinf(ell.radii)), "Inf가 발생하면 안 됩니다"

    def test_단일_점_쿼리(self, body_sdf: BodySDF) -> None:
        """1D 배열 입력 시에도 정상 동작해야 한다."""
        single_point = np.array([0.0, 1.3, 0.0], dtype=np.float32)
        sdf_val = body_sdf.query(single_point)
        assert sdf_val.shape == (1,)

        grad = body_sdf.gradient(single_point)
        assert grad.shape == (1, 3)

    def test_resolve_멱등성_근사(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """resolve를 두 번 적용하면 추가 변화가 작아야 한다."""
        handler = CollisionHandler(body_sdf, margin=DEFAULT_COLLISION_MARGIN)

        # 관통 정점
        center_points = np.array(
            [ell.center for ell in body_sdf.ellipsoids],
            dtype=np.float32,
        )

        first_resolved, _ = handler.resolve(center_points)
        second_resolved, _ = handler.resolve(first_resolved)

        diff = np.linalg.norm(second_resolved - first_resolved, axis=1)
        max_diff = float(np.max(diff))

        # 두 번째 resolve에서의 변화가 작아야 한다 (수렴)
        assert max_diff < 0.05, f"2차 resolve 최대 이동량({max_diff:.6f})이 50mm 미만이어야 합니다"

    def test_기본_margin_값(self) -> None:
        """기본 충돌 마진이 5mm(0.005m)인지 확인한다."""
        assert pytest.approx(0.005) == DEFAULT_COLLISION_MARGIN

    def test_CollisionHandler_커스텀_margin(self, body_sdf: BodySDF) -> None:
        """커스텀 margin으로 CollisionHandler를 생성할 수 있어야 한다."""
        handler = CollisionHandler(body_sdf, margin=0.01)
        assert handler.margin == pytest.approx(0.01)

    def test_대량_정점_성능(
        self,
        body_sdf: BodySDF,
    ) -> None:
        """1000개 정점에 대한 resolve가 합리적 시간 내에 완료되어야 한다."""
        import time

        handler = CollisionHandler(body_sdf, margin=DEFAULT_COLLISION_MARGIN)
        rng = np.random.default_rng(123)
        large_mesh = rng.uniform(-0.5, 0.5, size=(1000, 3)).astype(np.float32)
        large_mesh[:, 1] += 1.2  # 몸통 높이

        start = time.perf_counter()
        handler.resolve(large_mesh)
        elapsed_ms = (time.perf_counter() - start) * 1000

        # CPU 기반이므로 여유있게 2초
        assert elapsed_ms < 2000, f"1000 정점 resolve에 {elapsed_ms:.1f}ms 소요 (제한: 2000ms)"
