"""의류 메쉬 간소화 스크립트 테스트.

data/scripts/decimate_mesh.py의 구조와 로직을 검증한다.
Open3D 미설치 환경에서도 실행 가능하도록 스크립트를 직접 import한다.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

# data/scripts/ 경로를 sys.path에 추가
_DATA_SCRIPTS_DIR = (
    Path(__file__).resolve().parent.parent.parent / "data" / "scripts"
)
if str(_DATA_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_DATA_SCRIPTS_DIR))

import decimate_mesh  # noqa: E402

# ---------------------------------------------------------------------------
# 간소화 대상 정의 검증
# ---------------------------------------------------------------------------


class TestDecimate정의:
    """간소화 대상 정의의 유효성을 검증한다."""

    def test_3종_대상_정의(self) -> None:
        """3종 간소화 대상이 정의되어야 한다."""
        assert len(decimate_mesh.DECIMATE_TARGETS) == 3

    def test_필수_필드_존재(self) -> None:
        """각 대상에 name, input, output, target_vertices가 있어야 한다."""
        for target in decimate_mesh.DECIMATE_TARGETS:
            assert "name" in target
            assert "input" in target
            assert "output" in target
            assert "target_vertices" in target

    def test_입력_파일_확장자_obj(self) -> None:
        """입력 파일이 .obj 확장자여야 한다."""
        for target in decimate_mesh.DECIMATE_TARGETS:
            ext = Path(str(target["input"])).suffix
            assert ext == ".obj", f"잘못된 확장자: {target['input']}"

    def test_출력_파일_확장자_obj(self) -> None:
        """출력 파일이 .obj 확장자여야 한다."""
        for target in decimate_mesh.DECIMATE_TARGETS:
            ext = Path(str(target["output"])).suffix
            assert ext == ".obj", f"잘못된 확장자: {target['output']}"

    def test_타겟_정점_500_1000_범위(self) -> None:
        """타겟 정점 수가 500-1000 범위여야 한다."""
        for target in decimate_mesh.DECIMATE_TARGETS:
            tv = int(target["target_vertices"])
            assert 500 <= tv <= 1000, f"범위 초과: {tv}"

    def test_티셔츠_포함(self) -> None:
        """티셔츠 간소화 대상이 포함되어야 한다."""
        outputs = [str(t["output"]) for t in decimate_mesh.DECIMATE_TARGETS]
        assert any("tshirt" in o for o in outputs)

    def test_셔츠_포함(self) -> None:
        """셔츠 간소화 대상이 포함되어야 한다."""
        outputs = [str(t["output"]) for t in decimate_mesh.DECIMATE_TARGETS]
        assert any("shirt" in o and "tshirt" not in o for o in outputs)

    def test_재킷_포함(self) -> None:
        """재킷 간소화 대상이 포함되어야 한다."""
        outputs = [str(t["output"]) for t in decimate_mesh.DECIMATE_TARGETS]
        assert any("jacket" in o for o in outputs)

    def test_기본_타겟_상수(self) -> None:
        """기본 타겟 정점 상수가 존재해야 한다."""
        assert decimate_mesh.DEFAULT_TARGET_VERTICES > 0


# ---------------------------------------------------------------------------
# 디렉토리 설정 검증
# ---------------------------------------------------------------------------


class TestDecimate디렉토리:
    """메쉬 디렉토리 설정을 검증한다."""

    def test_MESHES_DIR이_garment_meshes_경로(self) -> None:
        """MESHES_DIR이 data/garment_meshes/ 경로여야 한다."""
        assert decimate_mesh.MESHES_DIR.name == "garment_meshes"
        assert decimate_mesh.MESHES_DIR.parent.name == "data"


# ---------------------------------------------------------------------------
# Open3D 미설치 환경 테스트
# ---------------------------------------------------------------------------


class TestDecimateOpen3D미설치:
    """Open3D 미설치 환경에서의 동작을 검증한다."""

    def test_미설치_시_simplify_실패(self) -> None:
        """Open3D 미설치 시 simplify_mesh()가 False를 반환해야 한다."""
        with patch.object(decimate_mesh, "_HAS_OPEN3D", False):
            result = decimate_mesh.simplify_mesh(
                Path("fake.obj"), Path("out.obj"), 800
            )
            assert result is False

    def test_미설치_시_decimate_all_전체_실패(self) -> None:
        """Open3D 미설치 시 decimate_all()이 전체 실패를 반환해야 한다."""
        with patch.object(decimate_mesh, "_HAS_OPEN3D", False):
            failures = decimate_mesh.decimate_all()
            assert failures == len(decimate_mesh.DECIMATE_TARGETS)


# ---------------------------------------------------------------------------
# 다운로드 로직 (목 기반)
# ---------------------------------------------------------------------------


class TestDecimateAll:
    """decimate_all() 함수의 로직을 검증한다."""

    def test_이미_존재하는_출력_건너뜀(self, tmp_path: Path) -> None:
        """기존 출력 파일이 있으면 건너뛰어야 한다."""
        # 입력/출력 파일 모두 생성
        for target in decimate_mesh.DECIMATE_TARGETS:
            (tmp_path / str(target["input"])).write_bytes(b"input data")
            (tmp_path / str(target["output"])).write_bytes(b"output data")

        with patch.object(decimate_mesh, "MESHES_DIR", tmp_path):
            failures = decimate_mesh.decimate_all(force=False)

        assert failures == 0

    def test_입력_없으면_실패(self, tmp_path: Path) -> None:
        """입력 파일이 없으면 실패로 카운트해야 한다."""
        with (
            patch.object(decimate_mesh, "MESHES_DIR", tmp_path),
            patch.object(decimate_mesh, "_HAS_OPEN3D", True),
        ):
            failures = decimate_mesh.decimate_all()

        assert failures == len(decimate_mesh.DECIMATE_TARGETS)
