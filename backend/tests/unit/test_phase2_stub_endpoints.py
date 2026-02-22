"""Phase 2 미구현 API 응답 테스트."""

import pytest


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url", "payload"),
    [
        ("post", "/api/v1/auth/login", {"email": "admin@example.com", "password": "password123"}),
        ("get", "/api/v1/garments", None),
        (
            "post",
            "/api/v1/fitting/sessions",
            {
                "store_id": "00000000-0000-0000-0000-000000000001",
                "device_id": "00000000-0000-0000-0000-000000000002",
            },
        ),
        ("get", "/api/v1/stores", None),
    ],
)
async def test_phase2_미구현_api는_501을_반환해야_한다(
    async_client, method: str, url: str, payload: dict | None
) -> None:
    """Phase 2 미구현 엔드포인트는 501을 반환해야 한다."""
    request = getattr(async_client, method)
    if payload is None:
        response = await request(url)
    else:
        response = await request(url, json=payload)

    assert response.status_code == 501
