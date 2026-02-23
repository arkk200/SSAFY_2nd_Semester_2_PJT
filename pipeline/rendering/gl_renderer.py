"""OpenGL 메쉬 렌더러.

moderngl 기반으로 의류 메쉬를 Phong 조명과 함께 렌더링한다.
물리 엔진(Warp XPBD)의 출력을 받아 실시간으로 변형된 메쉬를 표시한다.

DATA-027 (CUDA-GL Interop) 구현 시 GPU 버퍼를 직접 공유하여
CPU 경유 업로드를 제거한다.

사용법:
    renderer = GLRenderer()
    renderer.initialize(ctx)  # moderngl Context
    renderer.upload_mesh(vertices, normals, uvs, indices)
    renderer.render(mvp_matrix, camera_pos, light_pos)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

try:
    import moderngl

    _HAS_MODERNGL = True
except ImportError:
    _HAS_MODERNGL = False

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 셰이더 소스코드
# ---------------------------------------------------------------------------

VERTEX_SHADER = """
#version 330 core

layout(location = 0) in vec3 in_position;
layout(location = 1) in vec3 in_normal;
layout(location = 2) in vec2 in_uv;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform mat3 u_normal_matrix;

out vec3 v_world_pos;
out vec3 v_normal;
out vec2 v_uv;

void main() {
    vec4 world_pos = u_model * vec4(in_position, 1.0);
    v_world_pos = world_pos.xyz;
    v_normal = normalize(u_normal_matrix * in_normal);
    v_uv = in_uv;
    gl_Position = u_mvp * vec4(in_position, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core

in vec3 v_world_pos;
in vec3 v_normal;
in vec2 v_uv;

uniform vec3 u_camera_pos;
uniform vec3 u_light_pos;
uniform vec3 u_light_color;
uniform vec3 u_ambient_color;
uniform float u_shininess;
uniform bool u_use_texture;
uniform sampler2D u_texture;

out vec4 frag_color;

void main() {
    // 기본 색상 (텍스처 또는 기본값)
    vec3 base_color;
    if (u_use_texture) {
        base_color = texture(u_texture, v_uv).rgb;
    } else {
        base_color = vec3(0.7, 0.7, 0.7);
    }

    // Phong 조명 모델
    vec3 normal = normalize(v_normal);
    vec3 light_dir = normalize(u_light_pos - v_world_pos);
    vec3 view_dir = normalize(u_camera_pos - v_world_pos);
    vec3 reflect_dir = reflect(-light_dir, normal);

    // Ambient
    vec3 ambient = u_ambient_color * base_color;

    // Diffuse
    float diff = max(dot(normal, light_dir), 0.0);
    vec3 diffuse = diff * u_light_color * base_color;

    // Specular
    float spec = pow(max(dot(view_dir, reflect_dir), 0.0), u_shininess);
    vec3 specular = spec * u_light_color * vec3(0.5);

    vec3 result = ambient + diffuse + specular;
    frag_color = vec4(result, 1.0);
}
"""


# ---------------------------------------------------------------------------
# 조명 파라미터 기본값
# ---------------------------------------------------------------------------


class LightParams:
    """조명 파라미터.

    Attributes:
        position: 광원 위치 [x, y, z]
        color: 광원 색상 [r, g, b]
        ambient: 환경광 색상 [r, g, b]
        shininess: 스페큘러 광택도
    """

    def __init__(
        self,
        position: tuple[float, float, float] = (2.0, 3.0, 2.0),
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        ambient: tuple[float, float, float] = (0.15, 0.15, 0.18),
        shininess: float = 32.0,
    ) -> None:
        self.position = position
        self.color = color
        self.ambient = ambient
        self.shininess = shininess


# ---------------------------------------------------------------------------
# 렌더러
# ---------------------------------------------------------------------------


class GLRenderer:
    """moderngl 기반 의류 메쉬 렌더러.

    Phong 조명 모델로 메쉬를 렌더링하고,
    물리 엔진의 동적 정점 업데이트를 지원한다.

    Attributes:
        light: 조명 파라미터
        vertex_count: 현재 메쉬 정점 수
    """

    def __init__(self, light: LightParams | None = None) -> None:
        """GLRenderer를 초기화한다.

        Args:
            light: 조명 파라미터 (None이면 기본값 사용)
        """
        self.light = light or LightParams()
        self._ctx: object | None = None  # moderngl.Context
        self._prog: object | None = None  # moderngl.Program
        self._vao: object | None = None  # moderngl.VertexArray
        self._vbo_position: object | None = None  # moderngl.Buffer
        self._vbo_normal: object | None = None
        self._vbo_uv: object | None = None
        self._ibo: object | None = None  # moderngl.Buffer (index)
        self._texture: object | None = None  # moderngl.Texture
        self._vertex_count: int = 0
        self._index_count: int = 0
        self._initialized: bool = False
        self._mesh_uploaded: bool = False

        logger.info("GLRenderer 생성 완료")

    def initialize(self, ctx: object) -> None:
        """moderngl 컨텍스트로 렌더러를 초기화한다.

        셰이더를 컴파일하고 유니폼 기본값을 설정한다.

        Args:
            ctx: moderngl.Context 인스턴스
        """
        if not _HAS_MODERNGL:
            logger.warning("moderngl 미설치 — 렌더러 초기화 건너뜀")
            return

        self._ctx = ctx
        self._prog = ctx.program(
            vertex_shader=VERTEX_SHADER,
            fragment_shader=FRAGMENT_SHADER,
        )

        # 유니폼 기본값 설정
        self._set_uniform("u_light_color", self.light.color)
        self._set_uniform("u_ambient_color", self.light.ambient)
        self._set_uniform("u_shininess", self.light.shininess)
        self._set_uniform("u_use_texture", False)

        self._initialized = True
        logger.info("GLRenderer 셰이더 컴파일 + 초기화 완료")

    def upload_mesh(
        self,
        vertices: np.ndarray,
        normals: np.ndarray,
        uvs: np.ndarray,
        indices: np.ndarray,
    ) -> None:
        """메쉬 데이터를 GPU에 업로드한다.

        Args:
            vertices: 정점 좌표 [V, 3] float32
            normals: 법선 벡터 [V, 3] float32
            uvs: UV 좌표 [V, 2] float32
            indices: 삼각형 인덱스 [F, 3] uint32
        """
        if not _HAS_MODERNGL or not self._initialized:
            # moderngl 없이 메타데이터만 저장
            self._vertex_count = len(vertices)
            self._index_count = len(indices) * 3 if indices.ndim > 1 else len(indices)
            self._mesh_uploaded = True
            return

        ctx = self._ctx

        # 기존 버퍼 해제
        self._release_buffers()

        # VBO 생성
        self._vbo_position = ctx.buffer(vertices.astype(np.float32).tobytes())
        self._vbo_normal = ctx.buffer(normals.astype(np.float32).tobytes())
        self._vbo_uv = ctx.buffer(uvs.astype(np.float32).tobytes())

        # IBO 생성
        flat_indices = indices.flatten().astype(np.uint32)
        self._ibo = ctx.buffer(flat_indices.tobytes())

        # VAO 생성
        self._vao = ctx.vertex_array(
            self._prog,
            [
                (self._vbo_position, "3f", "in_position"),
                (self._vbo_normal, "3f", "in_normal"),
                (self._vbo_uv, "2f", "in_uv"),
            ],
            index_buffer=self._ibo,
            index_element_size=4,
        )

        self._vertex_count = len(vertices)
        self._index_count = len(flat_indices)
        self._mesh_uploaded = True

        logger.info(
            "메쉬 업로드 완료",
            extra={"vertices": self._vertex_count, "triangles": self._index_count // 3},
        )

    def update_vertices(self, vertices: np.ndarray, normals: np.ndarray) -> None:
        """물리 엔진에서 변형된 정점/법선을 동적 업데이트한다.

        전체 재업로드 없이 서브데이터만 갱신한다.

        Args:
            vertices: 변형된 정점 [V, 3] float32
            normals: 변형된 법선 [V, 3] float32
        """
        if not _HAS_MODERNGL or not self._mesh_uploaded:
            return

        if self._vbo_position is not None:
            self._vbo_position.write(vertices.astype(np.float32).tobytes())
        if self._vbo_normal is not None:
            self._vbo_normal.write(normals.astype(np.float32).tobytes())

    def upload_texture(self, image: np.ndarray) -> None:
        """텍스처 이미지를 업로드한다.

        Args:
            image: RGB 이미지 [H, W, 3] uint8
        """
        if not _HAS_MODERNGL or not self._initialized:
            return

        h, w = image.shape[:2]
        if self._texture is not None:
            self._texture.release()

        self._texture = self._ctx.texture((w, h), 3, image.tobytes())
        self._texture.build_mipmaps()
        self._set_uniform("u_use_texture", True)

        logger.debug("텍스처 업로드: %dx%d", w, h)

    def render(
        self,
        mvp: np.ndarray,
        model: np.ndarray,
        camera_pos: tuple[float, float, float],
    ) -> None:
        """메쉬를 렌더링한다.

        Args:
            mvp: Model-View-Projection 행렬 [4, 4] float32
            model: Model 행렬 [4, 4] float32
            camera_pos: 카메라 위치 (x, y, z)
        """
        if not _HAS_MODERNGL or not self._initialized or not self._mesh_uploaded:
            return

        # 법선 변환 행렬 (Model 행렬의 역전치 3x3)
        normal_matrix = np.linalg.inv(model[:3, :3]).T

        self._set_uniform("u_mvp", mvp)
        self._set_uniform("u_model", model)
        self._set_uniform("u_normal_matrix", normal_matrix)
        self._set_uniform("u_camera_pos", camera_pos)
        self._set_uniform("u_light_pos", self.light.position)

        if self._texture is not None:
            self._texture.use(0)

        self._vao.render(moderngl.TRIANGLES)

    def release(self) -> None:
        """GPU 리소스를 해제한다."""
        self._release_buffers()
        if _HAS_MODERNGL:
            if self._texture is not None:
                self._texture.release()
                self._texture = None
            if self._prog is not None:
                self._prog.release()
                self._prog = None
        self._vertex_count = 0
        self._index_count = 0
        self._initialized = False
        self._mesh_uploaded = False
        logger.info("GLRenderer 리소스 해제 완료")

    def _release_buffers(self) -> None:
        """VBO/IBO/VAO를 해제한다."""
        if not _HAS_MODERNGL:
            return
        for buf in (self._vbo_position, self._vbo_normal, self._vbo_uv, self._ibo):
            if buf is not None:
                buf.release()
        if self._vao is not None:
            self._vao.release()
        self._vbo_position = None
        self._vbo_normal = None
        self._vbo_uv = None
        self._ibo = None
        self._vao = None

    def _set_uniform(self, name: str, value: object) -> None:
        """셰이더 유니폼 값을 설정한다."""
        if self._prog is None:
            return
        uniform = self._prog.get(name, None)
        if uniform is not None:
            uniform.value = value

    @property
    def vertex_count(self) -> int:
        """현재 메쉬 정점 수를 반환한다."""
        return self._vertex_count

    @property
    def index_count(self) -> int:
        """현재 메쉬 인덱스 수를 반환한다."""
        return self._index_count

    @property
    def is_initialized(self) -> bool:
        """렌더러 초기화 완료 여부."""
        return self._initialized

    @property
    def has_mesh(self) -> bool:
        """메쉬 업로드 여부."""
        return self._mesh_uploaded

    @property
    def has_texture(self) -> bool:
        """텍스처 업로드 여부."""
        return self._texture is not None
