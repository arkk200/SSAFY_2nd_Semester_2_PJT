"""Prometheus 메트릭 엔드포인트 테스트."""

import pytest


@pytest.mark.asyncio
async def test_metrics_엔드포인트가_prometheus_형식으로_노출되어야_한다(
    stateless_client,
) -> None:
    """Given API 요청이 발생한 상태에서
    When /api/v1/metrics를 조회하면
    Then Prometheus 텍스트 포맷과 핵심 메트릭이 노출되어야 한다
    """
    await stateless_client.get("/api/v1/health")

    response = await stateless_client.get("/api/v1/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain; version=")

    payload = response.text
    assert "autofit_http_request_total" in payload
    assert 'path="/api/v1/health"' in payload
    assert 'path="/api/v1/metrics"' not in payload
