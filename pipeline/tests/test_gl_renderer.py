"""OpenGL 메쉬 렌더러 테스트.

moderngl 미설치 환경에서도 실행 가능하도록
렌더러의 로직과 인터페이스를 검증한다.
셰이더 소스코드의 유효성과 메타데이터 관리를 테스트한다.
"""

from __future__ import annotations

import numpy as np

from rendering.gl_renderer import (
    FRAGMENT_SHADER,
    VERTEX_SHADER,
    GLRenderer,
    LightParams,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_cube_mesh() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """테스트용 큐브 메쉬 데이터를 생성한다.

    Returns:
        (vertices, normals, uvs, indices) 튜플
    """
    # 간단한 삼각형 메쉬 (4정점, 2삼각형)
    vertices = np.array(
        [
            [-0.5, -0.5, 0.0],
            [0.5, -0.5, 0.0],
            [0.5, 0.5, 0.0],
            [-0.5, 0.5, 0.0],
        ],
        dtype=np.float32,
    )
    normals = np.array(
        [
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    uvs = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ],
        dtype=np.float32,
    )
    indices = np.array(
        [
            [0, 1, 2],
            [0, 2, 3],
        ],
        dtype=np.uint32,
    )
    return vertices, normals, uvs, indices


def _make_garment_mesh(
    vertex_count: int = 500,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """의류급 메쉬 데이터를 생성한다 (500-1000 정점).

    Returns:
        (vertices, normals, uvs, indices) 튜플
    """
    vertices = np.random.randn(vertex_count, 3).astype(np.float32)
    normals = np.random.randn(vertex_count, 3).astype(np.float32)
    # 법선 정규화
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normals = normals / norms
    uvs = np.random.rand(vertex_count, 2).astype(np.float32)

    # 랜덤 삼각형 인덱스
    tri_count = vertex_count * 2
    indices = np.random.randint(0, vertex_count, (tri_count, 3), dtype=np.uint32)
    return vertices, normals, uvs, indices


# ---------------------------------------------------------------------------
# BDD: 셰이더 소스코드 검증
# ---------------------------------------------------------------------------


class TestGLRenderer셰이더:
    """셰이더 소스코드의 구조적 유효성을 검증한다."""

    def test_버텍스_셰이더_버전_선언(self) -> None:
        """버텍스 셰이더에 GLSL 버전 선언이 있어야 한다."""
        assert "#version 330 core" in VERTEX_SHADER

    def test_버텍스_셰이더_입력_속성(self) -> None:
        """버텍스 셰이더에 position, normal, uv 입력이 있어야 한다."""
        assert "in_position" in VERTEX_SHADER
        assert "in_normal" in VERTEX_SHADER
        assert "in_uv" in VERTEX_SHADER

    def test_버텍스_셰이더_MVP_유니폼(self) -> None:
        """버텍스 셰이더에 MVP 유니폼이 있어야 한다."""
        assert "u_mvp" in VERTEX_SHADER

    def test_프래그먼트_셰이더_Phong_조명(self) -> None:
        """프래그먼트 셰이더에 Phong 조명 3요소가 있어야 한다."""
        assert "ambient" in FRAGMENT_SHADER.lower()
        assert "diffuse" in FRAGMENT_SHADER.lower()
        assert "specular" in FRAGMENT_SHADER.lower()

    def test_프래그먼트_셰이더_텍스처_지원(self) -> None:
        """프래그먼트 셰이더에 텍스처 샘플러가 있어야 한다."""
        assert "u_texture" in FRAGMENT_SHADER
        assert "u_use_texture" in FRAGMENT_SHADER

    def test_프래그먼트_셰이더_카메라_위치(self) -> None:
        """프래그먼트 셰이더에 카메라 위치 유니폼이 있어야 한다."""
        assert "u_camera_pos" in FRAGMENT_SHADER

    def test_프래그먼트_셰이더_법선_행렬(self) -> None:
        """버텍스 셰이더에 법선 변환 행렬이 있어야 한다."""
        assert "u_normal_matrix" in VERTEX_SHADER


# ---------------------------------------------------------------------------
# BDD: 조명 파라미터
# ---------------------------------------------------------------------------


class TestLightParams:
    """조명 파라미터 데이터를 검증한다."""

    def test_기본값_설정(self) -> None:
        """기본 조명 파라미터가 유효해야 한다."""
        light = LightParams()
        assert len(light.position) == 3
        assert len(light.color) == 3
        assert len(light.ambient) == 3
        assert light.shininess > 0

    def test_커스텀_파라미터(self) -> None:
        """커스텀 조명 파라미터가 올바르게 설정되어야 한다."""
        light = LightParams(
            position=(1.0, 2.0, 3.0),
            color=(0.8, 0.8, 0.8),
            ambient=(0.2, 0.2, 0.2),
            shininess=64.0,
        )
        assert light.position == (1.0, 2.0, 3.0)
        assert light.shininess == 64.0


# ---------------------------------------------------------------------------
# BDD: GLRenderer 초기화 (moderngl 없는 환경)
# ---------------------------------------------------------------------------


class TestGLRenderer초기화:
    """moderngl 미설치 환경에서 GLRenderer 생성을 검증한다."""

    def test_생성_시_에러_없음(self) -> None:
        """moderngl 없이도 GLRenderer를 생성할 수 있어야 한다."""
        renderer = GLRenderer()
        assert renderer is not None

    def test_초기_상태(self) -> None:
        """초기 상태가 올바르게 설정되어야 한다."""
        renderer = GLRenderer()
        assert renderer.is_initialized is False
        assert renderer.has_mesh is False
        assert renderer.has_texture is False
        assert renderer.vertex_count == 0
        assert renderer.index_count == 0

    def test_기본_조명_파라미터(self) -> None:
        """기본 조명 파라미터가 설정되어야 한다."""
        renderer = GLRenderer()
        assert isinstance(renderer.light, LightParams)

    def test_커스텀_조명_파라미터(self) -> None:
        """커스텀 조명 파라미터를 전달할 수 있어야 한다."""
        custom_light = LightParams(shininess=128.0)
        renderer = GLRenderer(light=custom_light)
        assert renderer.light.shininess == 128.0


# ---------------------------------------------------------------------------
# BDD: 메쉬 업로드 (moderngl 없이 메타데이터 검증)
# ---------------------------------------------------------------------------


class TestGLRenderer메쉬업로드:
    """메쉬 업로드 시 메타데이터 관리를 검증한다."""

    def test_메쉬_업로드_시_vertex_count_갱신(self) -> None:
        """메쉬 업로드 후 vertex_count가 정확해야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_cube_mesh()

        renderer.upload_mesh(vertices, normals, uvs, indices)

        assert renderer.vertex_count == 4

    def test_메쉬_업로드_시_index_count_갱신(self) -> None:
        """메쉬 업로드 후 index_count가 정확해야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_cube_mesh()

        renderer.upload_mesh(vertices, normals, uvs, indices)

        # 2개 삼각형 × 3 = 6 인덱스
        assert renderer.index_count == 6

    def test_메쉬_업로드_후_has_mesh_True(self) -> None:
        """메쉬 업로드 후 has_mesh가 True여야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_cube_mesh()

        renderer.upload_mesh(vertices, normals, uvs, indices)

        assert renderer.has_mesh is True

    def test_의류급_메쉬_500정점(self) -> None:
        """500 정점 메쉬가 정상 업로드되어야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_garment_mesh(500)

        renderer.upload_mesh(vertices, normals, uvs, indices)

        assert renderer.vertex_count == 500
        assert renderer.has_mesh is True

    def test_의류급_메쉬_1000정점(self) -> None:
        """1000 정점 메쉬가 정상 업로드되어야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_garment_mesh(1000)

        renderer.upload_mesh(vertices, normals, uvs, indices)

        assert renderer.vertex_count == 1000


# ---------------------------------------------------------------------------
# BDD: 렌더링 안전성 (moderngl 없는 환경)
# ---------------------------------------------------------------------------


class TestGLRenderer렌더링안전:
    """moderngl 없는 환경에서 render() 호출 안전성을 검증한다."""

    def test_초기화_전_render_안전(self) -> None:
        """초기화 전 render() 호출이 예외 없이 동작해야 한다."""
        renderer = GLRenderer()
        mvp = np.eye(4, dtype=np.float32)
        model = np.eye(4, dtype=np.float32)
        renderer.render(mvp, model, (0.0, 0.0, 3.0))

    def test_메쉬_없이_render_안전(self) -> None:
        """메쉬 업로드 전 render() 호출이 예외 없이 동작해야 한다."""
        renderer = GLRenderer()
        mvp = np.eye(4, dtype=np.float32)
        model = np.eye(4, dtype=np.float32)
        renderer.render(mvp, model, (0.0, 0.0, 3.0))


# ---------------------------------------------------------------------------
# BDD: 리소스 해제
# ---------------------------------------------------------------------------


class TestGLRenderer리소스해제:
    """렌더러 리소스 해제를 검증한다."""

    def test_release_안전(self) -> None:
        """release() 호출이 예외 없이 동작해야 한다."""
        renderer = GLRenderer()
        renderer.release()
        assert renderer.is_initialized is False
        assert renderer.has_mesh is False

    def test_release_중복_호출_안전(self) -> None:
        """release()를 여러 번 호출해도 안전해야 한다."""
        renderer = GLRenderer()
        renderer.release()
        renderer.release()

    def test_release_후_메타데이터_초기화(self) -> None:
        """release() 후 모든 메타데이터가 초기화되어야 한다."""
        renderer = GLRenderer()
        vertices, normals, uvs, indices = _make_cube_mesh()
        renderer.upload_mesh(vertices, normals, uvs, indices)

        renderer.release()

        assert renderer.vertex_count == 0
        assert renderer.has_mesh is False
