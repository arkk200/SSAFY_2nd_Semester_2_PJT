"""테스트 공통 픽스처 모듈.

테스트용 DB 세션, HTTP 클라이언트, 트랜잭션 격리를 제공한다.
"""

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """테스트용 비동기 HTTP 클라이언트를 제공한다.

    FastAPI 앱에 대해 실제 HTTP 요청 없이 ASGI 수준에서 테스트한다.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
