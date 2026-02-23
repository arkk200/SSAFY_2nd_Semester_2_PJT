"""피팅 쓰기 엔드포인트 역할 권한 테스트."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.deps import get_current_user
from app.database import get_db
from app.main import app


@pytest.fixture
def viewer_auth_overrides():
    """viewer 사용자로 인증 의존성을 오버라이드한다."""

    async def _override_get_current_user() -> SimpleNamespace:
        return SimpleNamespace(
            id=uuid4(),
            role="viewer",
            store_id=None,
            is_active=True,
        )

    async def _override_get_db():
        yield AsyncMock()

    app.dependency_overrides[get_current_user] = _override_get_current_user
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_viewer는_피팅_세션_시작을_수행할_수_없어야_한다(
    stateless_client,
    viewer_auth_overrides,
) -> None:
    """viewer는 피팅 세션 시작 권한이 없어야 한다."""
    del viewer_auth_overrides

    response = await stateless_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(uuid4()),
            "device_id": str(uuid4()),
        },
    )

    assert response.status_code == 403
    assert response.json().get("error_code") == "HTTP_403"


@pytest.mark.asyncio
async def test_viewer는_피팅_세션_종료를_수행할_수_없어야_한다(
    stateless_client,
    viewer_auth_overrides,
) -> None:
    """viewer는 피팅 세션 종료 권한이 없어야 한다."""
    del viewer_auth_overrides

    response = await stateless_client.post(
        f"/api/v1/fitting/sessions/{uuid4()}/close",
        json={"avg_fps": 28.4, "p95_latency_ms": 43.2, "error_count": 0},
    )

    assert response.status_code == 403
    assert response.json().get("error_code") == "HTTP_403"


@pytest.mark.asyncio
async def test_viewer는_피팅_이벤트_등록을_수행할_수_없어야_한다(
    stateless_client,
    viewer_auth_overrides,
) -> None:
    """viewer는 피팅 이벤트 등록 권한이 없어야 한다."""
    del viewer_auth_overrides

    response = await stateless_client.post(
        "/api/v1/fitting/events",
        json={
            "events": [
                {
                    "session_id": str(uuid4()),
                    "garment_id": str(uuid4()),
                    "selected_size": "M",
                    "fit_class": "regular",
                    "fit_scores": {
                        "chest": 0.85,
                        "shoulder": 0.92,
                        "waist": 0.78,
                        "sleeve": 0.88,
                    },
                    "confidence": 0.9,
                    "recommendation": "M",
                }
            ]
        },
    )

    assert response.status_code == 403
    assert response.json().get("error_code") == "HTTP_403"
