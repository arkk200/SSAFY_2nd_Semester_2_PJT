"""OpenAPI 스키마 검증 테스트.

스키마 정상 생성, 태그 존재, 엔드포인트 summary 존재를 확인한다.
"""

import pytest

from app.main import app


@pytest.fixture()
def openapi_schema() -> dict:
    """OpenAPI 스키마를 반환한다."""
    return app.openapi()


class TestOpenAPISchema:
    """OpenAPI 스키마 검증 테스트 스위트."""

    def test_스키마가_정상적으로_생성되어야_한다(self, openapi_schema: dict) -> None:
        """스키마가 유효한 OpenAPI 3.x 형식이어야 한다."""
        assert "openapi" in openapi_schema
        assert openapi_schema["openapi"].startswith("3.")
        assert "info" in openapi_schema
        assert "paths" in openapi_schema

    def test_앱_메타데이터가_올바르게_설정되어야_한다(self, openapi_schema: dict) -> None:
        """title, version, description이 올바르게 설정되어야 한다."""
        info = openapi_schema["info"]
        assert info["title"] == "AutoFit API"
        assert info["version"] == "0.1.0"
        assert len(info["description"]) > 0

    def test_5개_태그가_존재해야_한다(self, openapi_schema: dict) -> None:
        """시스템, 인증, 의류, 피팅, 매장 5개 태그가 모두 존재해야 한다."""
        tags = openapi_schema.get("tags", [])
        tag_names = {tag["name"] for tag in tags}
        expected_tags = {"시스템", "인증", "의류", "피팅", "매장"}
        assert expected_tags == tag_names, f"누락된 태그: {expected_tags - tag_names}"

    def test_각_태그에_description이_있어야_한다(self, openapi_schema: dict) -> None:
        """각 태그에 description 필드가 존재해야 한다."""
        tags = openapi_schema.get("tags", [])
        for tag in tags:
            assert "description" in tag, f"태그 '{tag['name']}'에 description이 없습니다"
            assert len(tag["description"]) > 0

    def test_모든_엔드포인트에_summary가_있어야_한다(self, openapi_schema: dict) -> None:
        """모든 엔드포인트에 summary 필드가 존재해야 한다."""
        paths = openapi_schema.get("paths", {})
        missing = []
        for path, methods in paths.items():
            for method, operation in methods.items():
                if method in ("get", "post", "put", "patch", "delete") and (
                    "summary" not in operation or not operation["summary"]
                ):
                    missing.append(f"{method.upper()} {path}")
        assert not missing, f"summary가 없는 엔드포인트: {missing}"

    def test_인증_엔드포인트에_에러_응답이_정의되어야_한다(self, openapi_schema: dict) -> None:
        """로그인 엔드포인트에 401 에러 응답이 정의되어야 한다."""
        login_path = openapi_schema["paths"].get("/api/v1/auth/login", {})
        post_op = login_path.get("post", {})
        responses = post_op.get("responses", {})
        assert "401" in responses, "로그인 엔드포인트에 401 응답이 정의되지 않았습니다"
