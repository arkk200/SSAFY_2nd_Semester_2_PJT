"""Body SDF 충돌 처리 모듈.

COCO 17 키포인트 기반 간이 타원체 모델로 신체 형태를 SDF(Signed Distance Field)로
표현하고, XPBD 호환 위치 기반 투영으로 의류 메쉬-신체 충돌을 처리한다.

핵심 기능:
- 10개 신체 부위 타원체 (몸통, 상박x2, 하박x2, 상다리x2, 하다리x2, 머리)
- 타원체 → 단위 구 변환 SDF 계산
- Union SDF (min 연산)
- 수치 그래디언트 기반 표면 법선
- position-based projection 충돌 해결 (XPBD 호환)

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# COCO 17 키포인트 인덱스 상수
# ---------------------------------------------------------------------------
COCO_NOSE = 0
COCO_LEFT_EYE = 1
COCO_RIGHT_EYE = 2
COCO_LEFT_EAR = 3
COCO_RIGHT_EAR = 4
COCO_LEFT_SHOULDER = 5
COCO_RIGHT_SHOULDER = 6
COCO_LEFT_ELBOW = 7
COCO_RIGHT_ELBOW = 8
COCO_LEFT_WRIST = 9
COCO_RIGHT_WRIST = 10
COCO_LEFT_HIP = 11
COCO_RIGHT_HIP = 12
COCO_LEFT_KNEE = 13
COCO_RIGHT_KNEE = 14
COCO_LEFT_ANKLE = 15
COCO_RIGHT_ANKLE = 16

# 수치 그래디언트 계산용 입실론
_GRAD_EPS: float = 1e-4

# 기본 충돌 마진 (5mm)
DEFAULT_COLLISION_MARGIN: float = 0.005

# 타원체 부위 수
NUM_BODY_PARTS: int = 10


# ---------------------------------------------------------------------------
# 타원체 데이터 구조
# ---------------------------------------------------------------------------
@dataclass
class Ellipsoid:
    """단일 타원체 파라미터.

    Attributes:
        center: 타원체 중심 좌표 [3]
        radii: 타원체 반지름 [3] (x, y, z 축)
        rotation: 회전 행렬 [3, 3] (로컬→월드)
    """

    center: np.ndarray = field(default_factory=lambda: np.zeros(3, dtype=np.float32))
    radii: np.ndarray = field(default_factory=lambda: np.ones(3, dtype=np.float32) * 0.05)
    rotation: np.ndarray = field(default_factory=lambda: np.eye(3, dtype=np.float32))


# ---------------------------------------------------------------------------
# BodySDF 클래스
# ---------------------------------------------------------------------------
class BodySDF:
    """신체 형태를 SDF(Signed Distance Field)로 표현.

    COCO 17 키포인트 기반으로 10개 신체 부위를 타원체로 모델링하고,
    각 타원체의 SDF 합집합(Union)으로 전체 신체 SDF를 구성한다.

    부위 목록:
        0: 몸통 (어깨-엉덩이)
        1: 왼쪽 상박 (어깨-팔꿈치)
        2: 오른쪽 상박 (어깨-팔꿈치)
        3: 왼쪽 하박 (팔꿈치-손목)
        4: 오른쪽 하박 (팔꿈치-손목)
        5: 왼쪽 상다리 (엉덩이-무릎)
        6: 오른쪽 상다리 (엉덩이-무릎)
        7: 왼쪽 하다리 (무릎-발목)
        8: 오른쪽 하다리 (무릎-발목)
        9: 머리 (코-귀 기반)

    사용 예시::

        body_sdf = BodySDF()
        body_sdf.update(joint_positions)  # [17, 3] 관절 위치
        distances = body_sdf.query(points)  # [N] SDF 값
        normals = body_sdf.gradient(points)  # [N, 3] 그래디언트
    """

    def __init__(self) -> None:
        """간이 타원체 모델을 초기화한다."""
        self._ellipsoids: list[Ellipsoid] = [Ellipsoid() for _ in range(NUM_BODY_PARTS)]
        self._initialized: bool = False

        logger.debug("BodySDF 초기화 완료", num_parts=NUM_BODY_PARTS)

    # ---------------------------------------------------------------------------
    # 공개 메서드
    # ---------------------------------------------------------------------------

    @property
    def ellipsoids(self) -> list[Ellipsoid]:
        """내부 타원체 목록을 반환한다."""
        return self._ellipsoids

    @property
    def num_parts(self) -> int:
        """신체 부위 수를 반환한다."""
        return NUM_BODY_PARTS

    @property
    def is_initialized(self) -> bool:
        """관절 위치 기반 초기화 여부를 반환한다."""
        return self._initialized

    def update(self, joint_positions: np.ndarray) -> None:
        """관절 위치 기반으로 타원체 파라미터를 갱신한다.

        COCO 17 키포인트 좌표로부터 10개 부위 타원체의 중심, 반지름,
        회전 행렬을 계산한다.

        Args:
            joint_positions: 관절 위치 배열 [17, 3], float32 (미터 단위)

        Raises:
            ValueError: 관절 위치 배열의 shape이 올바르지 않을 때
        """
        joints = np.asarray(joint_positions, dtype=np.float32)
        if joints.shape != (17, 3):
            msg = f"관절 위치 배열의 shape이 (17, 3)이어야 합니다. 현재: {joints.shape}"
            raise ValueError(msg)

        # 0: 몸통 — 양 어깨/양 엉덩이 중점, 어깨 폭·엉덩이 폭·길이 기반
        self._update_torso(joints)

        # 1-2: 상박 (좌/우)
        self._update_limb(
            idx=1,
            joint_a=joints[COCO_LEFT_SHOULDER],
            joint_b=joints[COCO_LEFT_ELBOW],
            thickness_scale=0.45,
        )
        self._update_limb(
            idx=2,
            joint_a=joints[COCO_RIGHT_SHOULDER],
            joint_b=joints[COCO_RIGHT_ELBOW],
            thickness_scale=0.45,
        )

        # 3-4: 하박 (좌/우)
        self._update_limb(
            idx=3,
            joint_a=joints[COCO_LEFT_ELBOW],
            joint_b=joints[COCO_LEFT_WRIST],
            thickness_scale=0.35,
        )
        self._update_limb(
            idx=4,
            joint_a=joints[COCO_RIGHT_ELBOW],
            joint_b=joints[COCO_RIGHT_WRIST],
            thickness_scale=0.35,
        )

        # 5-6: 상다리 (좌/우)
        self._update_limb(
            idx=5,
            joint_a=joints[COCO_LEFT_HIP],
            joint_b=joints[COCO_LEFT_KNEE],
            thickness_scale=0.50,
        )
        self._update_limb(
            idx=6,
            joint_a=joints[COCO_RIGHT_HIP],
            joint_b=joints[COCO_RIGHT_KNEE],
            thickness_scale=0.50,
        )

        # 7-8: 하다리 (좌/우)
        self._update_limb(
            idx=7,
            joint_a=joints[COCO_LEFT_KNEE],
            joint_b=joints[COCO_LEFT_ANKLE],
            thickness_scale=0.35,
        )
        self._update_limb(
            idx=8,
            joint_a=joints[COCO_RIGHT_KNEE],
            joint_b=joints[COCO_RIGHT_ANKLE],
            thickness_scale=0.35,
        )

        # 9: 머리 — 코, 눈, 귀 키포인트 기반
        self._update_head(joints)

        self._initialized = True
        logger.debug("타원체 갱신 완료")

    def query(self, points: np.ndarray) -> np.ndarray:
        """정점들의 SDF 값을 계산한다.

        각 타원체에 대한 SDF를 계산하고, 최솟값(Union)을 반환한다.
        음수 = 신체 내부, 양수 = 신체 외부.

        Args:
            points: 정점 좌표 배열 [N, 3]

        Returns:
            SDF 값 배열 [N] (음수=내부, 양수=외부)
        """
        pts = np.asarray(points, dtype=np.float32)
        if pts.ndim == 1:
            pts = pts.reshape(1, 3)

        num_points = pts.shape[0]

        # 모든 타원체에 대한 SDF를 한꺼번에 계산한 뒤 min 취하기
        all_sdf = np.full((NUM_BODY_PARTS, num_points), np.inf, dtype=np.float32)

        for i, ell in enumerate(self._ellipsoids):
            all_sdf[i] = self._ellipsoid_sdf(pts, ell)

        # Union: 각 점에서 모든 타원체 SDF의 최솟값
        return np.min(all_sdf, axis=0)

    def gradient(self, points: np.ndarray) -> np.ndarray:
        """SDF 그래디언트(표면 법선 방향)를 수치적으로 계산한다.

        중앙차분법으로 SDF 그래디언트를 구한다.
        결과는 정규화되어 단위 벡터에 가까운 값을 반환한다.

        Args:
            points: 정점 좌표 배열 [N, 3]

        Returns:
            그래디언트 배열 [N, 3] (대략 단위 벡터)
        """
        pts = np.asarray(points, dtype=np.float32)
        if pts.ndim == 1:
            pts = pts.reshape(1, 3)

        grad = np.zeros_like(pts)

        for axis in range(3):
            pts_plus = pts.copy()
            pts_minus = pts.copy()
            pts_plus[:, axis] += _GRAD_EPS
            pts_minus[:, axis] -= _GRAD_EPS

            sdf_plus = self.query(pts_plus)
            sdf_minus = self.query(pts_minus)

            grad[:, axis] = (sdf_plus - sdf_minus) / (2.0 * _GRAD_EPS)

        # 정규화 (0벡터 방지)
        norms = np.linalg.norm(grad, axis=1, keepdims=True)
        norms = np.maximum(norms, 1e-8)
        grad = grad / norms

        return grad

    # ---------------------------------------------------------------------------
    # 내부: 타원체 SDF 계산
    # ---------------------------------------------------------------------------

    @staticmethod
    def _ellipsoid_sdf(points: np.ndarray, ell: Ellipsoid) -> np.ndarray:
        """단일 타원체에 대한 SDF를 계산한다.

        점들을 타원체의 로컬 좌표로 변환한 뒤 단위 구 변환하여
        거리를 계산한다. 방향별 반지름으로 스케일링하여
        보다 정확한 거리 근사를 제공한다.

        Args:
            points: 정점 좌표 배열 [N, 3]
            ell: 타원체 파라미터

        Returns:
            SDF 값 배열 [N]
        """
        # 월드 → 타원체 로컬 좌표
        # rotation 행렬의 행이 로컬 축이므로 R @ v = 월드→로컬
        local = (points - ell.center) @ ell.rotation.T  # [N, 3]

        # 타원체 → 단위 구 변환 (반지름으로 나누기)
        safe_radii = np.maximum(ell.radii, 1e-8)
        scaled = local / safe_radii  # [N, 3]

        # 단위 구에서의 거리
        dist_unit = np.linalg.norm(scaled, axis=1)  # [N]

        # 방향별 유효 반지름으로 스케일링 (보다 정확한 근사)
        # 중심(dist_unit ≈ 0)과 일반 점을 분리 처리
        at_center = dist_unit < 1e-6
        sdf = np.empty_like(dist_unit)

        # 중심에 있는 점: SDF = -min(radii) (가장 가까운 표면까지 거리)
        if np.any(at_center):
            sdf[at_center] = -np.min(safe_radii)

        # 일반 점: 방향별 유효 반지름 사용
        not_center = ~at_center
        if np.any(not_center):
            direction = scaled[not_center] / dist_unit[not_center, np.newaxis]

            # 해당 방향의 유효 반지름: 1 / |direction / radii|
            inv_radii_dir = direction / safe_radii
            effective_radius = 1.0 / np.maximum(np.linalg.norm(inv_radii_dir, axis=1), 1e-8)

            sdf[not_center] = (dist_unit[not_center] - 1.0) * effective_radius

        return sdf

    # ---------------------------------------------------------------------------
    # 내부: 부위별 타원체 갱신
    # ---------------------------------------------------------------------------

    def _update_torso(self, joints: np.ndarray) -> None:
        """몸통 타원체를 갱신한다.

        양 어깨와 양 엉덩이의 중점을 중심으로, 어깨 폭/엉덩이 폭/
        어깨-엉덩이 길이를 기반으로 타원체를 구성한다.

        Args:
            joints: 관절 위치 배열 [17, 3]
        """
        left_shoulder = joints[COCO_LEFT_SHOULDER]
        right_shoulder = joints[COCO_RIGHT_SHOULDER]
        left_hip = joints[COCO_LEFT_HIP]
        right_hip = joints[COCO_RIGHT_HIP]

        # 중심: 4개 키포인트의 중점
        center = (left_shoulder + right_shoulder + left_hip + right_hip) / 4.0

        # 어깨 폭, 엉덩이 폭
        shoulder_width = np.linalg.norm(left_shoulder - right_shoulder)
        hip_width = np.linalg.norm(left_hip - right_hip)
        torso_width = max(float(shoulder_width), float(hip_width))

        # 몸통 길이 (어깨 중점 → 엉덩이 중점)
        shoulder_mid = (left_shoulder + right_shoulder) / 2.0
        hip_mid = (left_hip + right_hip) / 2.0
        torso_length = float(np.linalg.norm(shoulder_mid - hip_mid))

        # 몸통 깊이 (어깨 폭의 약 60%)
        torso_depth = torso_width * 0.6

        # 반지름: (폭/2, 길이/2, 깊이/2)
        radii = np.array(
            [
                max(torso_width / 2.0, 0.01),
                max(torso_length / 2.0, 0.01),
                max(torso_depth / 2.0, 0.01),
            ],
            dtype=np.float32,
        )

        # 회전: 몸통 축 방향 계산
        rotation = self._compute_limb_rotation(shoulder_mid, hip_mid)

        ell = self._ellipsoids[0]
        ell.center = center.astype(np.float32)
        ell.radii = radii
        ell.rotation = rotation

    def _update_limb(
        self,
        idx: int,
        joint_a: np.ndarray,
        joint_b: np.ndarray,
        thickness_scale: float = 0.4,
    ) -> None:
        """사지(팔/다리) 타원체를 갱신한다.

        두 관절 사이의 중점을 중심으로, 길이와 두께 비율에 기반한
        타원체를 구성한다.

        Args:
            idx: 타원체 인덱스
            joint_a: 근위 관절 위치 [3]
            joint_b: 원위 관절 위치 [3]
            thickness_scale: 길이 대비 두께 비율
        """
        center = (joint_a + joint_b) / 2.0
        length = float(np.linalg.norm(joint_b - joint_a))
        half_length = max(length / 2.0, 0.01)
        thickness = max(half_length * thickness_scale, 0.01)

        # 반지름: (두께, 길이/2, 두께) — y축이 사지 길이 방향
        radii = np.array([thickness, half_length, thickness], dtype=np.float32)

        rotation = self._compute_limb_rotation(joint_a, joint_b)

        ell = self._ellipsoids[idx]
        ell.center = center.astype(np.float32)
        ell.radii = radii
        ell.rotation = rotation

    def _update_head(self, joints: np.ndarray) -> None:
        """머리 타원체를 갱신한다.

        코, 눈, 귀 키포인트 기반으로 머리의 위치와 크기를 추정한다.

        Args:
            joints: 관절 위치 배열 [17, 3]
        """
        nose = joints[COCO_NOSE]
        left_ear = joints[COCO_LEFT_EAR]
        right_ear = joints[COCO_RIGHT_EAR]
        left_eye = joints[COCO_LEFT_EYE]
        right_eye = joints[COCO_RIGHT_EYE]

        # 중심: 5개 얼굴 키포인트 평균에서 약간 뒤로
        face_center = (nose + left_ear + right_ear + left_eye + right_eye) / 5.0
        # 귀 중점을 기준으로 머리 뒤쪽까지의 오프셋 추정
        ear_mid = (left_ear + right_ear) / 2.0
        face_to_ear = ear_mid - nose
        center = face_center + face_to_ear * 0.3

        # 크기 추정
        ear_width = float(np.linalg.norm(left_ear - right_ear))
        head_radius_x = max(ear_width / 2.0, 0.05)
        head_radius_y = head_radius_x * 1.2  # 머리는 세로가 약간 더 긴 타원
        head_radius_z = head_radius_x * 0.9  # 앞뒤 깊이

        radii = np.array(
            [head_radius_x, head_radius_y, head_radius_z],
            dtype=np.float32,
        )

        ell = self._ellipsoids[9]
        ell.center = center.astype(np.float32)
        ell.radii = radii
        ell.rotation = np.eye(3, dtype=np.float32)

    @staticmethod
    def _compute_limb_rotation(joint_a: np.ndarray, joint_b: np.ndarray) -> np.ndarray:
        """두 관절 사이의 방향으로 회전 행렬을 계산한다.

        y축이 joint_a → joint_b 방향을 가리키도록 회전 행렬을 구성한다.

        Args:
            joint_a: 시작 관절 위치 [3]
            joint_b: 끝 관절 위치 [3]

        Returns:
            회전 행렬 [3, 3] (로컬 → 월드의 전치, 즉 월드 → 로컬)
        """
        direction = joint_b - joint_a
        length = np.linalg.norm(direction)
        if length < 1e-8:
            return np.eye(3, dtype=np.float32)

        # y축: 사지 방향
        y_axis = direction / length

        # x축: y와 직교하는 임의 벡터 (world up과 외적)
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        if abs(np.dot(y_axis, world_up)) > 0.99:
            # y축이 world up과 거의 평행하면 다른 축 사용
            world_up = np.array([1.0, 0.0, 0.0], dtype=np.float32)

        x_axis = np.cross(y_axis, world_up)
        x_len = np.linalg.norm(x_axis)
        if x_len < 1e-8:
            return np.eye(3, dtype=np.float32)
        x_axis = x_axis / x_len

        # z축: x와 y의 외적
        z_axis = np.cross(x_axis, y_axis)
        z_axis = z_axis / np.linalg.norm(z_axis)

        # 회전 행렬: 월드 → 로컬 (R^T = [x_axis, y_axis, z_axis])
        rotation = np.stack([x_axis, y_axis, z_axis], axis=0).astype(np.float32)
        return rotation


# ---------------------------------------------------------------------------
# CollisionHandler 클래스
# ---------------------------------------------------------------------------
class CollisionHandler:
    """XPBD 기반 의류-신체 충돌 처리.

    BodySDF를 사용하여 의류 메쉬 정점의 신체 관통을 감지하고,
    position-based projection으로 관통을 해결한다.

    penalty force 대신 직접 위치를 투영하므로 XPBD 솔버와 호환된다.

    사용 예시::

        body_sdf = BodySDF()
        body_sdf.update(joint_positions)
        handler = CollisionHandler(body_sdf, margin=0.005)
        corrected_verts, ratio = handler.resolve(garment_vertices)

    Attributes:
        body_sdf: 신체 SDF 인스턴스
        margin: 충돌 마진 (미터, 기본 5mm)
    """

    def __init__(self, body_sdf: BodySDF, margin: float = DEFAULT_COLLISION_MARGIN) -> None:
        """충돌 핸들러를 초기화한다.

        Args:
            body_sdf: 신체 SDF 인스턴스
            margin: 충돌 마진 (미터, 기본 0.005)
        """
        self.body_sdf = body_sdf
        self.margin = margin
        self._penetration_ratio: float = 0.0

        logger.debug("CollisionHandler 초기화 완료", margin=margin)

    @property
    def penetration_ratio(self) -> float:
        """마지막 resolve 호출의 관통률을 반환한다.

        Returns:
            관통률 (0.0 ~ 1.0)
        """
        return self._penetration_ratio

    def resolve(
        self,
        vertices: np.ndarray,
        max_iterations: int = 5,
    ) -> tuple[np.ndarray, float]:
        """관통 정점을 표면 + margin 위치로 투영한다.

        SDF < margin 인 정점을 감지하여 표면 바깥(margin 거리)으로
        반복 투영한다. 비관통 정점은 변경하지 않는다.

        깊이 관통된 점은 SDF 근사 오차로 한 번에 투영되지 않을 수 있으므로
        최대 max_iterations 회 반복하여 수렴시킨다.

        Args:
            vertices: 의류 메쉬 정점 배열 [N, 3]
            max_iterations: 최대 반복 횟수 (기본 5)

        Returns:
            (보정된 정점 배열 [N, 3], 관통률 float) 튜플
        """
        verts = np.asarray(vertices, dtype=np.float32)

        # 빈 배열 처리
        if verts.size == 0:
            self._penetration_ratio = 0.0
            return verts.copy(), 0.0

        if verts.ndim == 1:
            verts = verts.reshape(1, 3)

        num_vertices = verts.shape[0]
        result = verts.copy()

        # 초기 관통 감지 (관통률 계산용)
        initial_sdf = self.body_sdf.query(result)
        initial_penetrating = initial_sdf < self.margin
        num_penetrating = int(np.sum(initial_penetrating))
        self._penetration_ratio = num_penetrating / max(num_vertices, 1)

        if num_penetrating == 0:
            return result, self._penetration_ratio

        # 반복 투영: SDF 근사 오차를 수렴시킨다
        for _ in range(max_iterations):
            sdf_values = self.body_sdf.query(result)
            penetrating = sdf_values < self.margin

            if not np.any(penetrating):
                break

            # 그래디언트 계산 (관통 정점만)
            penetrating_points = result[penetrating]
            gradients = self.body_sdf.gradient(penetrating_points)
            penetrating_sdf = sdf_values[penetrating]

            # 투영: 표면 + margin 위치로 이동
            displacement = (self.margin - penetrating_sdf)[:, np.newaxis] * gradients
            result[penetrating] += displacement

        logger.debug(
            "충돌 해결 완료",
            total=num_vertices,
            penetrating=num_penetrating,
            ratio=f"{self._penetration_ratio:.4f}",
        )

        return result, self._penetration_ratio
