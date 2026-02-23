"""의류 메쉬 간소화(Decimation) 스크립트.

Open3D를 사용하여 고해상도 OBJ 메쉬를 500-1000 vertex로 간소화한다.
간소화된 메쉬는 Warp XPBD 물리 시뮬레이션에 적합한 수준이다.

대상:
    - tshirt_base.obj → tshirt_lowpoly.obj
    - shirt_base.obj  → shirt_lowpoly.obj
    - jacket_base.obj → jacket_lowpoly.obj

사용법:
    cd data && python scripts/decimate_mesh.py
    cd data && python scripts/decimate_mesh.py --target 800
    cd data && python scripts/decimate_mesh.py --force

필요 패키지:
    pip install open3d
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("decimate_mesh")

# Open3D 조건부 import
try:
    import open3d as o3d

    _HAS_OPEN3D = True
except ImportError:
    _HAS_OPEN3D = False

# ---------------------------------------------------------------------------
# 간소화 대상 정의
# ---------------------------------------------------------------------------

# 타겟 정점 수 (기본값)
DEFAULT_TARGET_VERTICES = 800

# 간소화 대상 메쉬
DECIMATE_TARGETS: list[dict[str, str | int]] = [
    {
        "name": "티셔츠",
        "input": "tshirt_base.obj",
        "output": "tshirt_lowpoly.obj",
        "target_vertices": DEFAULT_TARGET_VERTICES,
    },
    {
        "name": "셔츠",
        "input": "shirt_base.obj",
        "output": "shirt_lowpoly.obj",
        "target_vertices": DEFAULT_TARGET_VERTICES,
    },
    {
        "name": "재킷",
        "input": "jacket_base.obj",
        "output": "jacket_lowpoly.obj",
        "target_vertices": DEFAULT_TARGET_VERTICES,
    },
]

# 메쉬 저장 디렉토리
MESHES_DIR = Path(__file__).resolve().parent.parent / "garment_meshes"


# ---------------------------------------------------------------------------
# 간소화 함수
# ---------------------------------------------------------------------------


def simplify_mesh(
    input_path: Path,
    output_path: Path,
    target_vertices: int = DEFAULT_TARGET_VERTICES,
) -> bool:
    """OBJ 메쉬를 간소화한다.

    Open3D의 simplify_quadric_decimation을 사용하여
    타겟 정점 수 이하로 메쉬를 간소화한다.

    Args:
        input_path: 입력 OBJ 파일 경로
        output_path: 출력 OBJ 파일 경로
        target_vertices: 타겟 정점 수

    Returns:
        성공 여부
    """
    if not _HAS_OPEN3D:
        logger.error("Open3D 미설치 — 메쉬 간소화 불가 (pip install open3d)")
        return False

    if not input_path.exists():
        logger.error("입력 파일 없음: %s", input_path)
        return False

    try:
        # 메쉬 로드
        mesh = o3d.io.read_triangle_mesh(str(input_path))
        original_vertices = len(mesh.vertices)
        original_triangles = len(mesh.triangles)

        logger.info(
            "원본 메쉬: %s (정점: %d, 삼각형: %d)",
            input_path.name,
            original_vertices,
            original_triangles,
        )

        # 이미 타겟 이하이면 그대로 복사
        if original_vertices <= target_vertices:
            logger.info(
                "이미 타겟 이하 (%d ≤ %d) — 복사",
                original_vertices,
                target_vertices,
            )
            o3d.io.write_triangle_mesh(str(output_path), mesh)
            return True

        # 타겟 삼각형 수 추정 (정점 수 비율로 계산)
        ratio = target_vertices / original_vertices
        target_triangles = max(int(original_triangles * ratio), 100)

        # Quadric decimation 수행
        simplified = mesh.simplify_quadric_decimation(
            target_number_of_triangles=target_triangles
        )

        # 법선 재계산
        simplified.compute_vertex_normals()

        # 저장
        o3d.io.write_triangle_mesh(str(output_path), simplified)

        result_vertices = len(simplified.vertices)
        result_triangles = len(simplified.triangles)

        logger.info(
            "간소화 완료: %s (정점: %d→%d, 삼각형: %d→%d)",
            output_path.name,
            original_vertices,
            result_vertices,
            original_triangles,
            result_triangles,
        )

        return True

    except Exception as e:
        logger.error("간소화 실패: %s — %s", input_path.name, e)
        return False


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------


def decimate_all(
    force: bool = False,
    target_vertices: int = DEFAULT_TARGET_VERTICES,
) -> int:
    """모든 대상 메쉬를 간소화한다.

    Args:
        force: True이면 기존 출력 파일을 덮어씀
        target_vertices: 타겟 정점 수

    Returns:
        실패한 메쉬 수
    """
    failures = 0

    for target in DECIMATE_TARGETS:
        input_path = MESHES_DIR / str(target["input"])
        output_path = MESHES_DIR / str(target["output"])
        tv = target_vertices or int(target["target_vertices"])

        if output_path.exists() and not force:
            logger.info("이미 존재: %s", output_path.name)
            continue

        if not _HAS_OPEN3D:
            logger.error("Open3D 미설치 — %s 간소화 불가", target["name"])
            failures += 1
            continue

        if not input_path.exists():
            logger.warning("입력 파일 없음: %s (DATA-003 실행 필요)", input_path.name)
            failures += 1
            continue

        if not simplify_mesh(input_path, output_path, tv):
            failures += 1

    return failures


def main() -> int:
    """메인 진입점."""
    logger.info("=" * 60)
    logger.info("AutoFit 의류 메쉬 간소화")
    logger.info("  메쉬 디렉토리: %s", MESHES_DIR)
    logger.info("=" * 60)

    force = "--force" in sys.argv

    # --target 옵션 파싱
    target = DEFAULT_TARGET_VERTICES
    for i, arg in enumerate(sys.argv):
        if arg == "--target" and i + 1 < len(sys.argv):
            target = int(sys.argv[i + 1])

    failures = decimate_all(force=force, target_vertices=target)

    if failures:
        logger.error("%d개 메쉬 간소화 실패", failures)
        return 1

    logger.info("모든 메쉬 간소화 완료")
    logger.info("다음 단계: DATA-010 (Warp XPBD 기초 실험)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
