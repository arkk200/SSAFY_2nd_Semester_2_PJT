"""의류 3D 메쉬 다운로드 스크립트 테스트.

실제 다운로드 없이 스크립트의 구조와 로직을 검증한다.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from scripts.download_garments import GARMENTS, GARMENTS_DIR, download_all

# ---------------------------------------------------------------------------
# 메쉬 정의 검증
# ---------------------------------------------------------------------------


class TestGarments정의:
    """의류 메쉬 정의 상수의 유효성을 검증한다."""

    def test_메쉬_3개_정의(self) -> None:
        """상반신 3종 (티셔츠, 셔츠, 재킷)이 정의되어야 한다."""
        assert len(GARMENTS) == 3

    def test_모든_메쉬에_필수_필드_존재(self) -> None:
        """각 메쉬에 name, filename, url 필드가 있어야 한다."""
        for garment in GARMENTS:
            assert "name" in garment, f"name 누락: {garment}"
            assert "filename" in garment, f"filename 누락: {garment}"
            assert "url" in garment, f"url 누락: {garment}"

    def test_파일명이_obj_또는_glb(self) -> None:
        """파일명이 .obj 또는 .glb 확장자여야 한다."""
        for garment in GARMENTS:
            ext = Path(garment["filename"]).suffix
            assert ext in (".obj", ".glb"), f"잘못된 확장자: {garment['filename']}"

    def test_url이_https(self) -> None:
        """모든 URL이 https://로 시작해야 한다."""
        for garment in GARMENTS:
            assert garment["url"].startswith("https://"), (
                f"비보안 URL: {garment['url']}"
            )

    def test_티셔츠_포함(self) -> None:
        """티셔츠 메쉬가 포함되어야 한다."""
        filenames = [g["filename"] for g in GARMENTS]
        assert any("tshirt" in f for f in filenames)

    def test_셔츠_포함(self) -> None:
        """셔츠 메쉬가 포함되어야 한다."""
        filenames = [g["filename"] for g in GARMENTS]
        assert any("shirt" in f and "tshirt" not in f for f in filenames)

    def test_재킷_포함(self) -> None:
        """재킷 메쉬가 포함되어야 한다."""
        filenames = [g["filename"] for g in GARMENTS]
        assert any("jacket" in f for f in filenames)


# ---------------------------------------------------------------------------
# 디렉토리 설정 검증
# ---------------------------------------------------------------------------


class TestGarments디렉토리:
    """메쉬 저장 디렉토리 설정을 검증한다."""

    def test_GARMENTS_DIR이_garment_meshes_경로(self) -> None:
        """GARMENTS_DIR이 data/garment_meshes/ 경로여야 한다."""
        assert GARMENTS_DIR.name == "garment_meshes"
        assert GARMENTS_DIR.parent.name == "data"

    def test_gitkeep_파일_존재(self) -> None:
        """data/garment_meshes/.gitkeep 파일이 존재해야 한다."""
        gitkeep = GARMENTS_DIR / ".gitkeep"
        assert gitkeep.exists()


# ---------------------------------------------------------------------------
# 다운로드 로직 (목 기반)
# ---------------------------------------------------------------------------


class TestDownloadAll:
    """download_all() 함수의 로직을 검증한다."""

    def test_이미_존재하는_파일_건너뜀(self, tmp_path: Path) -> None:
        """기존 파일이 있으면 다운로드를 건너뛰어야 한다."""
        for garment in GARMENTS:
            (tmp_path / garment["filename"]).write_bytes(b"fake mesh data")

        with patch("scripts.download_garments.GARMENTS_DIR", tmp_path):
            failures = download_all(force=False)

        assert failures == 0

    def test_force_옵션으로_덮어쓰기_시도(self, tmp_path: Path) -> None:
        """force=True이면 기존 파일을 덮어쓰기 시도해야 한다."""
        for garment in GARMENTS:
            (tmp_path / garment["filename"]).write_bytes(b"old data")

        with (
            patch("scripts.download_garments.GARMENTS_DIR", tmp_path),
            patch("scripts.download_garments._download_file", return_value=True),
        ):
            failures = download_all(force=True)

        assert failures == 0
