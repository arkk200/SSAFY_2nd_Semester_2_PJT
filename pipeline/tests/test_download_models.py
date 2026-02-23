"""RTMPose 모델 다운로드 스크립트 테스트.

실제 다운로드 없이 스크립트의 구조와 로직을 검증한다.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from scripts.download_models import MODELS, MODELS_DIR, download_all

# ---------------------------------------------------------------------------
# 모델 정의 검증
# ---------------------------------------------------------------------------


class TestModels정의:
    """모델 정의 상수의 유효성을 검증한다."""

    def test_모델_2개_정의(self) -> None:
        """RTMDet + RTMPose 2개 모델이 정의되어야 한다."""
        assert len(MODELS) == 2

    def test_모든_모델에_필수_필드_존재(self) -> None:
        """각 모델에 name, filename, url 필드가 있어야 한다."""
        for model in MODELS:
            assert "name" in model, f"name 누락: {model}"
            assert "filename" in model, f"filename 누락: {model}"
            assert "url" in model, f"url 누락: {model}"

    def test_파일명이_onnx_또는_zip(self) -> None:
        """파일명이 .onnx 또는 .zip 확장자여야 한다."""
        for model in MODELS:
            ext = Path(model["filename"]).suffix
            assert ext in (".onnx", ".zip"), f"잘못된 확장자: {model['filename']}"

    def test_url이_https(self) -> None:
        """모든 URL이 https://로 시작해야 한다."""
        for model in MODELS:
            assert model["url"].startswith("https://"), f"비보안 URL: {model['url']}"

    def test_대체_url_존재(self) -> None:
        """모든 모델에 대체 URL이 있어야 한다."""
        for model in MODELS:
            assert "alt_url" in model, f"alt_url 누락: {model['name']}"

    def test_RTMDet_모델_포함(self) -> None:
        """RTMDet 인물 검출 모델이 포함되어야 한다."""
        names = [m["name"] for m in MODELS]
        assert any("RTMDet" in n for n in names)

    def test_RTMPose_모델_포함(self) -> None:
        """RTMPose 포즈 추정 모델이 포함되어야 한다."""
        names = [m["name"] for m in MODELS]
        assert any("RTMPose" in n for n in names)


# ---------------------------------------------------------------------------
# 디렉토리 설정 검증
# ---------------------------------------------------------------------------


class TestModels디렉토리:
    """모델 저장 디렉토리 설정을 검증한다."""

    def test_MODELS_DIR이_pipeline_models_경로(self) -> None:
        """MODELS_DIR이 pipeline/models/ 경로여야 한다."""
        assert MODELS_DIR.name == "models"
        assert MODELS_DIR.parent.name == "pipeline"

    def test_gitkeep_파일_존재(self) -> None:
        """pipeline/models/.gitkeep 파일이 존재해야 한다."""
        gitkeep = MODELS_DIR / ".gitkeep"
        assert gitkeep.exists()


# ---------------------------------------------------------------------------
# 다운로드 로직 (목 기반)
# ---------------------------------------------------------------------------


class TestDownloadAll:
    """download_all() 함수의 로직을 검증한다."""

    def test_이미_존재하는_파일_건너뜀(self, tmp_path: Path) -> None:
        """기존 파일이 있으면 다운로드를 건너뛰어야 한다."""
        # 가짜 모델 파일 생성
        for model in MODELS:
            (tmp_path / model["filename"]).write_bytes(b"fake model data")

        with patch("scripts.download_models.MODELS_DIR", tmp_path):
            failures = download_all(force=False)

        assert failures == 0

    def test_force_옵션으로_덮어쓰기_시도(self, tmp_path: Path) -> None:
        """force=True이면 기존 파일을 덮어쓰기 시도해야 한다."""
        for model in MODELS:
            (tmp_path / model["filename"]).write_bytes(b"old data")

        with (
            patch("scripts.download_models.MODELS_DIR", tmp_path),
            patch("scripts.download_models._download_file", return_value=True),
            patch("scripts.download_models._verify_onnx", return_value=True),
        ):
            failures = download_all(force=True)

        assert failures == 0
