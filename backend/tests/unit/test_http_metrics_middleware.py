"""HTTP 메트릭 미들웨어 테스트.

라우트 경로 라벨링과 메트릭 제외 경로 규칙을 검증한다.
"""

from types import SimpleNamespace

import pytest

from app.core import middleware


class _DummyRequest:
    """경로 추출 테스트용 최소 Request 대역 객체."""

    def __init__(self, *, route_path: str | None, url_path: str) -> None:
        self.scope: dict[str, object] = {}
        if route_path is not None:
            self.scope["route"] = SimpleNamespace(path=route_path)
        self.url = SimpleNamespace(path=url_path)


def test_extract_route_path_매칭_라우트일때_템플릿_경로를_반환해야_한다() -> None:
    """Given 라우트 템플릿 정보가 있을 때
    When 경로 라벨을 추출하면
    Then 템플릿 경로를 반환해야 한다
    """
    request = _DummyRequest(
        route_path="/api/v1/garments/{sku}",
        url_path="/api/v1/garments/TSHIRT-001",
    )

    path = middleware._extract_route_path(request)  # noqa: SLF001

    assert path == "/api/v1/garments/{sku}"


def test_extract_route_path_미매칭_라우트일때_unmatched_라벨을_반환해야_한다() -> None:
    """Given 라우트 매칭 정보가 없을 때
    When 경로 라벨을 추출하면
    Then 고정 unmatched 라벨을 반환해야 한다
    """
    request = _DummyRequest(route_path=None, url_path="/api/v1/random-not-found")

    path = middleware._extract_route_path(request)  # noqa: SLF001

    assert path == "__unmatched__"


@pytest.mark.asyncio
async def test_metrics_미들웨어가_metrics_엔드포인트를_계측에서_제외해야_한다(
    stateless_client,
    monkeypatch,
) -> None:
    """Given 메트릭 기록 함수가 패치된 상태에서
    When health, metrics, 미매칭 경로를 순서대로 호출하면
    Then metrics 경로는 제외되고 나머지 경로만 기록되어야 한다
    """
    captured_calls: list[dict[str, object]] = []

    def _fake_record_http_request(
        *,
        method: str,
        path: str,
        status_code: int,
        duration_seconds: float,
    ) -> None:
        captured_calls.append(
            {
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_seconds": duration_seconds,
            }
        )

    monkeypatch.setattr(
        middleware,
        "record_http_request",
        _fake_record_http_request,
    )

    await stateless_client.get("/api/v1/health")
    await stateless_client.get("/api/v1/metrics")
    await stateless_client.get("/api/v1/random-not-found")

    assert [call["path"] for call in captured_calls] == [
        "/api/v1/health",
        "__unmatched__",
    ]
    assert [call["status_code"] for call in captured_calls] == [200, 404]


def test_cors_운영환경_대소문자를_정규화해_운영_분기를_선택해야_한다(monkeypatch) -> None:
    """Given APP_ENV가 대문자 production 값일 때
    When CORS 허용 오리진 목록을 조회하면
    Then 운영 환경 분기를 사용해야 한다
    """
    monkeypatch.setattr(middleware.settings, "app_env", "PRODUCTION")
    monkeypatch.setattr(
        middleware.settings,
        "cors_allowed_origins",
        ["https://admin.autofit.example"],
    )

    origins = middleware._resolve_cors_origins()  # noqa: SLF001

    assert origins == ["https://admin.autofit.example"]


def test_cors_운영환경_앞뒤_공백을_정규화해야_한다(monkeypatch) -> None:
    """Given APP_ENV 값에 공백이 포함된 production일 때
    When CORS 허용 오리진 목록을 조회하면
    Then 개발용 localhost 오리진이 노출되면 안 된다
    """
    monkeypatch.setattr(middleware.settings, "app_env", " Production ")
    monkeypatch.setattr(middleware.settings, "cors_allowed_origins", [])

    origins = middleware._resolve_cors_origins()  # noqa: SLF001

    assert origins == []
