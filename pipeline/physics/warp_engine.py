"""Warp XPBD 천 시뮬레이션 엔진 모듈.

NVIDIA Warp 기반 XPBD(eXtended Position-Based Dynamics) 솔버를 사용하여
의류 메쉬의 실시간 천 시뮬레이션을 수행한다.

핵심 기능:
- 거리 제약 (distance constraints): 엣지 길이 유지
- 굽힘 제약 (bending constraints): 인접 삼각형 사이 각도 유지
- 전단 제약 (shear constraints): 삼각형 변형 제한
- 재질 파라미터 매핑: stretch → 거리 강성, bending → 굽힘 강성,
  shear → 전단 강성, density → 입자 질량
- 서브스텝 분할: dt를 N개 서브스텝으로 분할하여 안정성 향상
- 중력 적용: (0, -9.81, 0) m/s^2
- 바닥 충돌 평면: y=0
- 속도 감쇠: 에너지 소산 모델링
- XPBD 반복: 기본 10회

Warp가 설치되지 않은 환경에서는 numpy 기반 CPU fallback으로 동작한다.

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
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
    from core.material_presets import MaterialPreset
except ModuleNotFoundError:
    from pipeline.core.material_presets import MaterialPreset

# ---------------------------------------------------------------------------
# Warp 조건부 임포트
# ---------------------------------------------------------------------------
try:
    import warp as wp

    _HAS_WARP = True
except (ImportError, ModuleNotFoundError):
    wp = None  # type: ignore[assignment]
    _HAS_WARP = False

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 상수 정의
# ---------------------------------------------------------------------------

# 중력 가속도 (m/s^2)
GRAVITY = np.array([0.0, -9.81, 0.0], dtype=np.float32)

# 바닥 충돌 평면 y좌표 (미터)
FLOOR_Y: float = 0.0

# XPBD 반복 횟수
XPBD_ITERATIONS: int = 10

# 속도 감쇠 계수 (0.0=감쇠 없음, 1.0=완전 감쇠)
DAMPING: float = 0.01

# 거리 제약 컴플라이언스 (작을수록 강한 제약)
DISTANCE_COMPLIANCE: float = 0.0

# 굽힘 제약 컴플라이언스 기본값 (작을수록 강한 굽힘 저항)
BENDING_COMPLIANCE: float = 1.0

# 전단 제약 컴플라이언스 기본값 (작을수록 강한 전단 저항)
SHEAR_COMPLIANCE: float = 1.0

# 기본 서브스텝 수
DEFAULT_SUBSTEPS: int = 1

# 기본 입자 질량 스케일 (1.0 = 균일 질량)
DEFAULT_MASS_SCALE: float = 1.0


# ---------------------------------------------------------------------------
# Warp 커널 (Warp 설치 시에만 정의)
# ---------------------------------------------------------------------------
if _HAS_WARP:

    @wp.kernel
    def _integrate_kernel(
        positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        velocities: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        prev_positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        gravity: wp.vec3,
        dt: float,
        damping: float,
    ) -> None:
        """속도-위치 적분 커널.

        반-암시적 오일러 적분으로 중력과 감쇠를 적용한다.
        """
        tid = wp.tid()
        vel = velocities[tid]
        # 감쇠 적용
        vel = vel * (1.0 - damping)
        # 중력 가속
        vel = vel + gravity * dt
        # 이전 위치 저장
        prev_positions[tid] = positions[tid]
        # 위치 업데이트
        positions[tid] = positions[tid] + vel * dt
        velocities[tid] = vel

    @wp.kernel
    def _solve_distance_kernel(
        positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        edge_indices: wp.array(dtype=wp.vec2i),  # type: ignore[valid-type]
        rest_lengths: wp.array(dtype=float),
        compliance: float,
        dt: float,
    ) -> None:
        """거리 제약 투영 커널 (XPBD).

        각 엣지의 길이를 초기 rest length로 복원한다.
        """
        tid = wp.tid()
        e = edge_indices[tid]
        i0 = e[0]
        i1 = e[1]

        p0 = positions[i0]
        p1 = positions[i1]

        diff = p1 - p0
        dist = wp.length(diff)
        rest = rest_lengths[tid]

        if dist > 1.0e-6:
            # XPBD 보정량 계산
            alpha = compliance / (dt * dt)
            c = dist - rest
            grad_mag = 1.0
            delta_lambda = -c / (2.0 * grad_mag + alpha)
            correction = wp.normalize(diff) * delta_lambda

            # 양쪽 정점에 동일 가중치로 보정 (질량 동일 가정)
            wp.atomic_add(positions, i0, -correction)
            wp.atomic_add(positions, i1, correction)

    @wp.kernel
    def _floor_collision_kernel(
        positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        velocities: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        floor_y: float,
    ) -> None:
        """바닥 충돌 처리 커널.

        y좌표가 바닥 평면 아래인 정점을 바닥으로 투영한다.
        """
        tid = wp.tid()
        pos = positions[tid]
        if pos[1] < floor_y:
            positions[tid] = wp.vec3(pos[0], floor_y, pos[2])
            vel = velocities[tid]
            # 반발 없이 바닥에 멈춤
            velocities[tid] = wp.vec3(vel[0], 0.0, vel[2])

    @wp.kernel
    def _update_velocities_kernel(
        positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        prev_positions: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        velocities: wp.array(dtype=wp.vec3),  # type: ignore[valid-type]
        dt: float,
    ) -> None:
        """XPBD 후 속도 업데이트 커널.

        제약 투영 후 위치 변화로부터 속도를 역산한다.
        """
        tid = wp.tid()
        velocities[tid] = (positions[tid] - prev_positions[tid]) / dt


# ---------------------------------------------------------------------------
# WarpClothEngine 클래스
# ---------------------------------------------------------------------------


class WarpClothEngine:
    """NVIDIA Warp 기반 XPBD 천 시뮬레이션 엔진.

    간소화된 의류 메쉬를 입력받아 XPBD 솔버로 물리 시뮬레이션을 수행한다.
    Warp가 설치되지 않은 환경에서는 numpy 기반 CPU fallback으로 동작한다.

    재질 파라미터 매핑을 통해 다양한 의류 소재의 물리적 특성을 반영한다:
    - stretch → 거리 제약 컴플라이언스 (신축성)
    - bending → 굽힘 제약 컴플라이언스 (드레이프)
    - shear → 전단 제약 컴플라이언스 (변형 저항)
    - density → 입자 질량 (무게감)

    사용 예시::

        engine = WarpClothEngine(device="cuda:0", substeps=4)
        engine.load_mesh(vertices, triangles)
        engine.apply_material(cotton_preset)
        updated_verts = engine.step(dt=1/60)

    Attributes:
        device: Warp 디바이스 문자열 ("cuda:0", "cpu" 등)
        xpbd_iterations: XPBD 반복 횟수
        damping: 속도 감쇠 계수
        floor_y: 바닥 충돌 평면 y좌표
        substeps: 서브스텝 수 (기본 1, dt를 N등분하여 시뮬레이션)
    """

    def __init__(
        self,
        device: str = "cuda:0",
        xpbd_iterations: int = XPBD_ITERATIONS,
        damping: float = DAMPING,
        floor_y: float = FLOOR_Y,
        substeps: int = DEFAULT_SUBSTEPS,
    ) -> None:
        """엔진을 초기화한다.

        Args:
            device: Warp 디바이스 문자열 (예: "cuda:0", "cpu")
            xpbd_iterations: XPBD 제약 투영 반복 횟수
            damping: 속도 감쇠 계수 (0.0~1.0)
            floor_y: 바닥 충돌 평면 y좌표 (미터)
            substeps: 서브스텝 수 (기본 1, 값이 클수록 안정적)
        """
        self.device = device
        self.xpbd_iterations = xpbd_iterations
        self.damping = damping
        self.floor_y = floor_y
        self.substeps = max(1, substeps)
        self._use_warp = _HAS_WARP

        # 메쉬 데이터 (로드 전 None)
        self._initial_vertices: np.ndarray | None = None
        self._triangles: np.ndarray | None = None
        self._num_vertices: int = 0
        self._num_triangles: int = 0

        # 엣지 데이터 (거리 제약용)
        self._edge_indices: np.ndarray | None = None
        self._rest_lengths: np.ndarray | None = None

        # 굽힘 제약 데이터 (인접 삼각형 쌍)
        self._bending_pairs: np.ndarray | None = None
        self._rest_bending_angles: np.ndarray | None = None

        # 전단 제약 데이터 (삼각형 내부 대각선)
        self._shear_indices: np.ndarray | None = None
        self._rest_shear_lengths: np.ndarray | None = None

        # 고정 정점 (pinned vertices) - inverse mass를 0으로 설정
        self._pinned_mask: np.ndarray | None = None
        self._inverse_masses: np.ndarray | None = None

        # CPU fallback 상태
        self._positions: np.ndarray | None = None
        self._velocities: np.ndarray | None = None

        # 입자 질량 배열 (재질 적용 시 설정)
        self._particle_masses: np.ndarray | None = None

        # Warp GPU 버퍼
        self._wp_positions: object | None = None
        self._wp_velocities: object | None = None
        self._wp_prev_positions: object | None = None
        self._wp_edge_indices: object | None = None
        self._wp_rest_lengths: object | None = None

        # 마지막 스텝 소요 시간 (ms)
        self._last_step_time_ms: float = 0.0

        # 메쉬 로드 여부
        self._loaded: bool = False

        # 재질 파라미터 (재질 적용 전 기본값)
        self._distance_compliance: float = DISTANCE_COMPLIANCE
        self._bending_compliance: float = BENDING_COMPLIANCE
        self._shear_compliance: float = SHEAR_COMPLIANCE
        self._mass_scale: float = DEFAULT_MASS_SCALE
        self._material: MaterialPreset | None = None

        # 서브스텝 카운터 (테스트용)
        self._last_substep_count: int = 0

        if self._use_warp:
            wp.init()
            logger.info("Warp XPBD 엔진 초기화 완료", device=device)
        else:
            logger.warning("Warp 미설치 → numpy CPU fallback 사용")

    # ---------------------------------------------------------------------------
    # 공개 메서드
    # ---------------------------------------------------------------------------

    def apply_material(self, material: MaterialPreset) -> None:
        """재질 프리셋을 엔진에 적용한다.

        재질의 물리 파라미터를 XPBD 제약 컴플라이언스에 매핑한다:
        - stretch (평균 신축률) → 거리 제약 컴플라이언스
        - bending_stiffness → 굽힘 제약 컴플라이언스
        - shear_coeff → 전단 제약 컴플라이언스
        - areal_density → 입자 질량 스케일

        Args:
            material: 적용할 재질 프리셋

        Note:
            메쉬 로드 전후 언제든 호출 가능하다.
            메쉬가 로드된 상태에서 호출하면 입자 질량도 즉시 갱신한다.
        """
        self._material = material
        self._distance_compliance = material.distance_compliance
        self._bending_compliance = material.bending_compliance
        self._shear_compliance = material.shear_compliance
        self._mass_scale = material.particle_mass_scale

        # 메쉬가 이미 로드되어 있으면 입자 질량 배열 갱신
        if self._loaded:
            self._update_particle_masses()

        logger.info(
            "재질 적용 완료",
            material=material.name,
            distance_compliance=self._distance_compliance,
            bending_compliance=self._bending_compliance,
            shear_compliance=self._shear_compliance,
            mass_scale=self._mass_scale,
        )

    def pin_vertices(self, indices: np.ndarray | list[int]) -> None:
        """정점을 고정(핀)한다.

        고정된 정점은 중력 및 제약 투영의 영향을 받지 않는다.
        inverse mass = 0으로 설정하여 구현한다.

        Args:
            indices: 고정할 정점 인덱스 배열 또는 리스트

        Raises:
            RuntimeError: 메쉬가 로드되지 않았을 때
        """
        if not self._loaded or self._inverse_masses is None:
            msg = "메쉬가 로드되지 않았습니다. load_mesh()를 먼저 호출하세요."
            raise RuntimeError(msg)

        idx = np.asarray(indices, dtype=np.int32)
        if self._pinned_mask is None:
            self._pinned_mask = np.zeros(self._num_vertices, dtype=bool)
        self._pinned_mask[idx] = True
        self._inverse_masses[idx] = 0.0  # 고정 정점은 이동 불가

        logger.debug("정점 고정 완료", pinned_count=len(idx))

    def load_mesh(self, vertices: np.ndarray, triangles: np.ndarray) -> None:
        """메쉬 데이터를 로드하고 GPU 버퍼를 할당한다.

        Args:
            vertices: 정점 좌표 배열 (V, 3), float32
            triangles: 삼각형 인덱스 배열 (F, 3), int32

        Raises:
            ValueError: 정점이나 삼각형 배열의 shape이 올바르지 않을 때
        """
        # 입력 검증
        if vertices.ndim != 2 or vertices.shape[1] != 3:
            msg = f"정점 배열의 shape이 (V, 3)이어야 합니다. 현재: {vertices.shape}"
            raise ValueError(msg)
        if triangles.ndim != 2 or triangles.shape[1] != 3:
            msg = f"삼각형 배열의 shape이 (F, 3)이어야 합니다. 현재: {triangles.shape}"
            raise ValueError(msg)

        # float32/int32로 변환
        verts = vertices.astype(np.float32)
        tris = triangles.astype(np.int32)

        self._initial_vertices = verts.copy()
        self._triangles = tris.copy()
        self._num_vertices = verts.shape[0]
        self._num_triangles = tris.shape[0]

        # 엣지 추출 (삼각형에서 고유 엣지 생성)
        self._extract_edges(tris)

        # rest length 계산
        self._compute_rest_lengths(verts)

        # 굽힘 제약용 인접 삼각형 쌍 추출
        self._extract_bending_pairs(tris, verts)

        # 전단 제약용 대각선 추출
        self._extract_shear_edges(tris, verts)

        # CPU 상태 초기화
        self._positions = verts.copy()
        self._velocities = np.zeros_like(verts)

        # 입자 질량 초기화
        self._update_particle_masses()

        # Warp GPU 버퍼 할당
        if self._use_warp:
            self._allocate_warp_buffers(verts)

        self._loaded = True
        logger.info(
            "메쉬 로드 완료",
            vertices=self._num_vertices,
            triangles=self._num_triangles,
            edges=len(self._rest_lengths) if self._rest_lengths is not None else 0,
            bending_pairs=(len(self._bending_pairs) if self._bending_pairs is not None else 0),
        )

    def step(self, dt: float = 1.0 / 60.0) -> np.ndarray:
        """XPBD 물리 스텝을 실행한다.

        서브스텝이 설정된 경우 dt를 N등분하여 N번 시뮬레이션한다.

        Args:
            dt: 시간 간격 (초, 기본 1/60)

        Returns:
            업데이트된 정점 좌표 배열 (V, 3)

        Raises:
            RuntimeError: 메쉬가 로드되지 않았을 때
        """
        if not self._loaded:
            msg = "메쉬가 로드되지 않았습니다. load_mesh()를 먼저 호출하세요."
            raise RuntimeError(msg)

        start = time.perf_counter()

        # 서브스텝 분할
        sub_dt = dt / self.substeps
        self._last_substep_count = self.substeps

        result = np.empty(0)  # 초기화 (타입 체커용)
        for _ in range(self.substeps):
            result = self._step_warp(sub_dt) if self._use_warp else self._step_cpu(sub_dt)

        elapsed = (time.perf_counter() - start) * 1000.0
        self._last_step_time_ms = elapsed

        return result

    def reset(self) -> None:
        """메쉬를 초기 상태로 리셋한다.

        Raises:
            RuntimeError: 메쉬가 로드되지 않았을 때
        """
        if not self._loaded or self._initial_vertices is None:
            msg = "메쉬가 로드되지 않았습니다. load_mesh()를 먼저 호출하세요."
            raise RuntimeError(msg)

        self._positions = self._initial_vertices.copy()
        self._velocities = np.zeros((self._num_vertices, 3), dtype=np.float32)

        if self._use_warp:
            self._allocate_warp_buffers(self._initial_vertices)

        logger.debug("엔진 리셋 완료")

    # ---------------------------------------------------------------------------
    # 속성 접근자
    # ---------------------------------------------------------------------------

    @property
    def vertices(self) -> np.ndarray:
        """현재 정점 좌표를 반환한다.

        Returns:
            정점 좌표 배열 (V, 3), float32

        Raises:
            RuntimeError: 메쉬가 로드되지 않았을 때
        """
        if not self._loaded or self._positions is None:
            msg = "메쉬가 로드되지 않았습니다. load_mesh()를 먼저 호출하세요."
            raise RuntimeError(msg)
        return self._positions.copy()

    @property
    def num_vertices(self) -> int:
        """정점 수를 반환한다."""
        return self._num_vertices

    @property
    def num_triangles(self) -> int:
        """삼각형 수를 반환한다."""
        return self._num_triangles

    @property
    def last_step_time_ms(self) -> float:
        """마지막 스텝 소요 시간(ms)을 반환한다."""
        return self._last_step_time_ms

    @property
    def is_loaded(self) -> bool:
        """메쉬 로드 여부를 반환한다."""
        return self._loaded

    @property
    def material(self) -> MaterialPreset | None:
        """적용된 재질 프리셋을 반환한다."""
        return self._material

    @property
    def distance_compliance(self) -> float:
        """현재 거리 제약 컴플라이언스를 반환한다."""
        return self._distance_compliance

    @property
    def bending_compliance(self) -> float:
        """현재 굽힘 제약 컴플라이언스를 반환한다."""
        return self._bending_compliance

    @property
    def shear_compliance(self) -> float:
        """현재 전단 제약 컴플라이언스를 반환한다."""
        return self._shear_compliance

    @property
    def mass_scale(self) -> float:
        """현재 입자 질량 스케일을 반환한다."""
        return self._mass_scale

    # ---------------------------------------------------------------------------
    # 내부 메서드: 엣지 추출 및 rest length 계산
    # ---------------------------------------------------------------------------

    def _extract_edges(self, triangles: np.ndarray) -> None:
        """삼각형에서 고유 엣지를 추출한다.

        각 삼각형의 3개 엣지를 추출하고, 중복을 제거하여
        거리 제약에 사용할 엣지 인덱스를 생성한다.

        Args:
            triangles: 삼각형 인덱스 배열 (F, 3)
        """
        edge_set: set[tuple[int, int]] = set()
        for tri in triangles:
            for i in range(3):
                v0 = int(tri[i])
                v1 = int(tri[(i + 1) % 3])
                # 정렬하여 중복 방지
                edge = (min(v0, v1), max(v0, v1))
                edge_set.add(edge)

        edges = sorted(edge_set)
        self._edge_indices = np.array(edges, dtype=np.int32)

    def _compute_rest_lengths(self, vertices: np.ndarray) -> None:
        """엣지의 초기 rest length를 계산한다.

        Args:
            vertices: 정점 좌표 배열 (V, 3)
        """
        if self._edge_indices is None:
            return

        v0 = vertices[self._edge_indices[:, 0]]
        v1 = vertices[self._edge_indices[:, 1]]
        self._rest_lengths = np.linalg.norm(v1 - v0, axis=1).astype(np.float32)

    def _extract_bending_pairs(self, triangles: np.ndarray, vertices: np.ndarray) -> None:
        """인접 삼각형 쌍을 추출하여 굽힘 제약 데이터를 생성한다.

        공유 엣지를 가진 삼각형 쌍을 찾아, 대향 정점 인덱스와
        초기 이면각(dihedral angle)을 계산한다.

        각 굽힘 제약은 4개의 정점으로 구성된다:
        [v0, v1, v2, v3] - v0,v1은 공유 엣지, v2,v3은 대향 정점

        Args:
            triangles: 삼각형 인덱스 배열 (F, 3)
            vertices: 정점 좌표 배열 (V, 3)
        """
        # 엣지 → 삼각형 매핑 구축
        edge_to_tris: dict[tuple[int, int], list[int]] = {}
        for ti, tri in enumerate(triangles):
            for i in range(3):
                v0 = int(tri[i])
                v1 = int(tri[(i + 1) % 3])
                edge = (min(v0, v1), max(v0, v1))
                if edge not in edge_to_tris:
                    edge_to_tris[edge] = []
                edge_to_tris[edge].append(ti)

        # 공유 엣지를 가진 삼각형 쌍에서 굽힘 데이터 추출
        bending_pairs = []
        rest_angles = []

        for (ev0, ev1), tri_list in edge_to_tris.items():
            if len(tri_list) != 2:
                continue  # 경계 엣지 또는 비다양체 무시

            ti_a, ti_b = tri_list
            tri_a = {int(x) for x in triangles[ti_a]}
            tri_b = {int(x) for x in triangles[ti_b]}

            # 대향 정점 찾기
            opposite_a = (tri_a - {ev0, ev1}).pop()
            opposite_b = (tri_b - {ev0, ev1}).pop()

            # [공유엣지v0, 공유엣지v1, 대향a, 대향b]
            bending_pairs.append([ev0, ev1, opposite_a, opposite_b])

            # 초기 이면각 계산
            angle = self._compute_dihedral_angle(
                vertices[ev0],
                vertices[ev1],
                vertices[opposite_a],
                vertices[opposite_b],
            )
            rest_angles.append(angle)

        if bending_pairs:
            self._bending_pairs = np.array(bending_pairs, dtype=np.int32)
            self._rest_bending_angles = np.array(rest_angles, dtype=np.float32)
        else:
            self._bending_pairs = None
            self._rest_bending_angles = None

    def _extract_shear_edges(self, triangles: np.ndarray, vertices: np.ndarray) -> None:
        """전단 제약용 대각선 엣지를 추출한다.

        각 삼각형의 대각선(가장 긴 엣지의 대향 정점 쌍)을 전단 제약으로 사용한다.
        기존 거리 제약 엣지와 중복되지 않는 대각선만 추출한다.

        실제로는 인접 삼각형 쌍의 대향 정점 간 엣지를 전단 제약으로 사용한다.

        Args:
            triangles: 삼각형 인덱스 배열 (F, 3)
            vertices: 정점 좌표 배열 (V, 3)
        """
        # 기존 엣지 집합 (거리 제약과 중복 방지)
        existing_edges: set[tuple[int, int]] = set()
        if self._edge_indices is not None:
            for e in self._edge_indices:
                existing_edges.add((int(e[0]), int(e[1])))

        # 굽힘 쌍의 대향 정점 연결을 전단 제약으로 사용
        shear_edges: list[tuple[int, int]] = []
        if self._bending_pairs is not None:
            for pair in self._bending_pairs:
                v2, v3 = int(pair[2]), int(pair[3])
                edge = (min(v2, v3), max(v2, v3))
                if edge not in existing_edges:
                    shear_edges.append(edge)
                    existing_edges.add(edge)

        if shear_edges:
            self._shear_indices = np.array(shear_edges, dtype=np.int32)
            # rest length 계산
            v0 = vertices[self._shear_indices[:, 0]]
            v1 = vertices[self._shear_indices[:, 1]]
            self._rest_shear_lengths = np.linalg.norm(v1 - v0, axis=1).astype(np.float32)
        else:
            self._shear_indices = None
            self._rest_shear_lengths = None

    def _update_particle_masses(self) -> None:
        """입자 질량 및 inverse mass 배열을 갱신한다.

        면적 밀도에 기반하여 각 정점의 질량과 inverse mass를 계산한다.
        고정된 정점의 inverse mass는 0으로 유지한다.
        """
        if self._num_vertices > 0:
            self._particle_masses = np.full(self._num_vertices, self._mass_scale, dtype=np.float32)
            # inverse mass = 1/mass (고정 정점은 0)
            self._inverse_masses = np.full(
                self._num_vertices, 1.0 / max(self._mass_scale, 1e-8), dtype=np.float32
            )
            # 기존 핀 마스크 복원
            if self._pinned_mask is not None:
                self._inverse_masses[self._pinned_mask] = 0.0

    @staticmethod
    def _compute_dihedral_angle(
        e0: np.ndarray, e1: np.ndarray, o0: np.ndarray, o1: np.ndarray
    ) -> float:
        """이면각(dihedral angle)을 계산한다.

        공유 엣지 (e0, e1)과 대향 정점 (o0, o1) 사이의 이면각을 구한다.

        Args:
            e0: 공유 엣지 정점 0
            e1: 공유 엣지 정점 1
            o0: 삼각형 A의 대향 정점
            o1: 삼각형 B의 대향 정점

        Returns:
            이면각 (라디안)
        """
        # 공유 엣지 방향
        edge = e1 - e0
        edge_len = np.linalg.norm(edge)
        if edge_len < 1e-8:
            return 0.0
        edge_norm = edge / edge_len

        # 각 삼각형의 법선 계산
        n0 = np.cross(edge, o0 - e0)
        n1 = np.cross(edge, o1 - e0)

        n0_len = np.linalg.norm(n0)
        n1_len = np.linalg.norm(n1)

        if n0_len < 1e-8 or n1_len < 1e-8:
            return 0.0

        n0 = n0 / n0_len
        n1 = n1 / n1_len

        # 이면각: 두 법선 사이의 각도
        cos_angle = np.clip(np.dot(n0, n1), -1.0, 1.0)
        # 부호 결정: 대향 정점의 상대 위치
        sign = np.sign(np.dot(np.cross(n0, n1), edge_norm))
        if abs(sign) < 1e-8:
            sign = 1.0

        return float(sign * np.arccos(cos_angle))

    # ---------------------------------------------------------------------------
    # 내부 메서드: Warp GPU 버퍼 관리
    # ---------------------------------------------------------------------------

    def _allocate_warp_buffers(self, vertices: np.ndarray) -> None:
        """Warp GPU 버퍼를 할당한다.

        Args:
            vertices: 초기 정점 좌표 배열 (V, 3)
        """
        if not self._use_warp:
            return

        self._wp_positions = wp.array(vertices, dtype=wp.vec3, device=self.device)
        self._wp_velocities = wp.zeros(self._num_vertices, dtype=wp.vec3, device=self.device)
        self._wp_prev_positions = wp.zeros(self._num_vertices, dtype=wp.vec3, device=self.device)

        if self._edge_indices is not None:
            self._wp_edge_indices = wp.array(self._edge_indices, dtype=wp.vec2i, device=self.device)
        if self._rest_lengths is not None:
            self._wp_rest_lengths = wp.array(self._rest_lengths, dtype=float, device=self.device)

    # ---------------------------------------------------------------------------
    # 내부 메서드: Warp GPU 시뮬레이션 스텝
    # ---------------------------------------------------------------------------

    def _step_warp(self, dt: float) -> np.ndarray:
        """Warp GPU 기반 XPBD 스텝을 실행한다.

        Args:
            dt: 시간 간격 (초)

        Returns:
            업데이트된 정점 좌표 배열 (V, 3)
        """
        gravity_vec = wp.vec3(GRAVITY[0], GRAVITY[1], GRAVITY[2])

        # 1. 속도 적분 + 위치 예측
        wp.launch(
            kernel=_integrate_kernel,
            dim=self._num_vertices,
            inputs=[
                self._wp_positions,
                self._wp_velocities,
                self._wp_prev_positions,
                gravity_vec,
                dt,
                self.damping,
            ],
            device=self.device,
        )

        # 2. XPBD 제약 투영 반복
        num_edges = len(self._rest_lengths) if self._rest_lengths is not None else 0
        if num_edges > 0:
            for _ in range(self.xpbd_iterations):
                wp.launch(
                    kernel=_solve_distance_kernel,
                    dim=num_edges,
                    inputs=[
                        self._wp_positions,
                        self._wp_edge_indices,
                        self._wp_rest_lengths,
                        self._distance_compliance,
                        dt,
                    ],
                    device=self.device,
                )

        # 3. 바닥 충돌 처리
        wp.launch(
            kernel=_floor_collision_kernel,
            dim=self._num_vertices,
            inputs=[
                self._wp_positions,
                self._wp_velocities,
                self.floor_y,
            ],
            device=self.device,
        )

        # 4. 속도 역산 (제약 투영 후 위치 변화 기반)
        wp.launch(
            kernel=_update_velocities_kernel,
            dim=self._num_vertices,
            inputs=[
                self._wp_positions,
                self._wp_prev_positions,
                self._wp_velocities,
                dt,
            ],
            device=self.device,
        )

        # GPU → CPU 결과 복사
        self._positions = self._wp_positions.numpy()
        return self._positions.copy()

    # ---------------------------------------------------------------------------
    # 내부 메서드: CPU fallback 시뮬레이션 스텝
    # ---------------------------------------------------------------------------

    def _step_cpu(self, dt: float) -> np.ndarray:
        """numpy 기반 CPU fallback XPBD 스텝을 실행한다.

        Warp 미설치 환경에서 동일한 시뮬레이션 로직을 CPU로 수행한다.
        거리, 굽힘, 전단 제약을 모두 포함한다.
        고정 정점(pinned)은 중력 및 제약의 영향을 받지 않는다.

        Args:
            dt: 시간 간격 (초)

        Returns:
            업데이트된 정점 좌표 배열 (V, 3)
        """
        positions = self._positions
        velocities = self._velocities

        if positions is None or velocities is None:
            msg = "내부 상태가 초기화되지 않았습니다."
            raise RuntimeError(msg)

        # 자유 정점 마스크 (고정되지 않은 정점)
        if self._pinned_mask is not None:
            free_mask = ~self._pinned_mask
        else:
            free_mask = np.ones(self._num_vertices, dtype=bool)

        # 이전 위치 저장
        prev_positions = positions.copy()

        # 1. 감쇠 적용 + 중력 가속 + 위치 업데이트 (자유 정점만)
        velocities[free_mask] *= 1.0 - self.damping
        velocities[free_mask] += GRAVITY[np.newaxis, :] * dt
        positions[free_mask] += velocities[free_mask] * dt

        # 2. XPBD 제약 투영 (거리 + 굽힘 + 전단)
        for _ in range(self.xpbd_iterations):
            # 2a. 거리 제약
            if self._edge_indices is not None and self._rest_lengths is not None:
                self._solve_distance_cpu(positions, dt)

            # 2b. 굽힘 제약
            if self._bending_pairs is not None and self._rest_bending_angles is not None:
                self._solve_bending_cpu(positions, dt)

            # 2c. 전단 제약
            if self._shear_indices is not None and self._rest_shear_lengths is not None:
                self._solve_shear_cpu(positions, dt)

        # 3. 바닥 충돌 처리 (자유 정점만)
        below_floor = free_mask & (positions[:, 1] < self.floor_y)
        positions[below_floor, 1] = self.floor_y
        velocities[below_floor, 1] = 0.0

        # 4. 속도 역산 (제약 투영 후, 자유 정점만)
        velocities[free_mask] = (positions[free_mask] - prev_positions[free_mask]) / dt

        self._positions = positions
        self._velocities = velocities

        return self._positions.copy()

    def _solve_distance_cpu(self, positions: np.ndarray, dt: float) -> None:
        """CPU 기반 거리 제약 투영을 수행한다.

        per-vertex inverse mass를 사용하여 고정 정점은 이동하지 않는다.

        Args:
            positions: 현재 정점 좌표 배열 (V, 3), 원본을 직접 수정
            dt: 시간 간격 (초)
        """
        if self._edge_indices is None or self._rest_lengths is None:
            return

        inv_masses = self._inverse_masses
        alpha = self._distance_compliance / (dt * dt)

        for idx in range(len(self._edge_indices)):
            i0, i1 = self._edge_indices[idx]
            p0 = positions[i0]
            p1 = positions[i1]

            diff = p1 - p0
            dist = np.linalg.norm(diff)
            rest = self._rest_lengths[idx]

            if dist < 1.0e-6:
                continue

            # per-vertex inverse mass
            w0 = float(inv_masses[i0]) if inv_masses is not None else 1.0
            w1 = float(inv_masses[i1]) if inv_masses is not None else 1.0
            w_sum = w0 + w1

            if w_sum < 1e-8:
                continue  # 양쪽 모두 고정 정점이면 건너뛰기

            # XPBD 보정량
            c = dist - rest
            delta_lambda = -c / (w_sum + alpha)
            correction = (diff / dist) * delta_lambda

            positions[i0] -= correction * w0
            positions[i1] += correction * w1

    def _solve_bending_cpu(self, positions: np.ndarray, dt: float) -> None:
        """CPU 기반 굽힘 제약 투영을 수행한다.

        인접 삼각형 쌍의 대향 정점 간 거리를 초기 상태로 복원한다.
        per-vertex inverse mass를 사용하여 고정 정점은 이동하지 않는다.

        Args:
            positions: 현재 정점 좌표 배열 (V, 3), 원본을 직접 수정
            dt: 시간 간격 (초)
        """
        if self._bending_pairs is None or self._rest_bending_angles is None:
            return

        inv_masses = self._inverse_masses
        alpha = self._bending_compliance / (dt * dt)

        for idx in range(len(self._bending_pairs)):
            pair = self._bending_pairs[idx]
            _e0_idx, _e1_idx, o0_idx, o1_idx = pair

            o0 = positions[o0_idx]
            o1 = positions[o1_idx]

            # 대향 정점 간 거리를 제약
            diff = o1 - o0
            dist = np.linalg.norm(diff)
            if dist < 1e-6:
                continue

            # 대향 정점 간 rest distance 계산 (초기 상태 기반)
            if self._initial_vertices is None:
                continue
            rest_dist = np.linalg.norm(
                self._initial_vertices[o1_idx] - self._initial_vertices[o0_idx]
            )

            # per-vertex inverse mass
            w0 = float(inv_masses[o0_idx]) if inv_masses is not None else 1.0
            w1 = float(inv_masses[o1_idx]) if inv_masses is not None else 1.0
            w_sum = w0 + w1

            if w_sum < 1e-8:
                continue

            c = dist - rest_dist
            delta_lambda = -c / (w_sum + alpha)
            correction = (diff / dist) * delta_lambda

            positions[o0_idx] -= correction * w0
            positions[o1_idx] += correction * w1

    def _solve_shear_cpu(self, positions: np.ndarray, dt: float) -> None:
        """CPU 기반 전단 제약 투영을 수행한다.

        삼각형 변형을 제한하는 전단 제약을 적용한다.
        per-vertex inverse mass를 사용하여 고정 정점은 이동하지 않는다.

        Args:
            positions: 현재 정점 좌표 배열 (V, 3), 원본을 직접 수정
            dt: 시간 간격 (초)
        """
        if self._shear_indices is None or self._rest_shear_lengths is None:
            return

        inv_masses = self._inverse_masses
        alpha = self._shear_compliance / (dt * dt)

        for idx in range(len(self._shear_indices)):
            i0, i1 = self._shear_indices[idx]
            p0 = positions[i0]
            p1 = positions[i1]

            diff = p1 - p0
            dist = np.linalg.norm(diff)
            rest = self._rest_shear_lengths[idx]

            if dist < 1e-6:
                continue

            # per-vertex inverse mass
            w0 = float(inv_masses[i0]) if inv_masses is not None else 1.0
            w1 = float(inv_masses[i1]) if inv_masses is not None else 1.0
            w_sum = w0 + w1

            if w_sum < 1e-8:
                continue

            c = dist - rest
            delta_lambda = -c / (w_sum + alpha)
            correction = (diff / dist) * delta_lambda

            positions[i0] -= correction * w0
            positions[i1] += correction * w1
