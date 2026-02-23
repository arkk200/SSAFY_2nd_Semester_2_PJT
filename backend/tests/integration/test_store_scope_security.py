"""매장 스코프 권한 통합 테스트."""

import pytest

from app.core.security import create_access_token, get_password_hash
from app.models.fitting import FittingSession
from app.models.garment import Garment
from app.models.store import Device, Store
from app.models.user import User


async def _create_store_manager(db_session, own_store_id):
    """지정 매장에 소속된 store_manager 계정을 생성한다."""
    manager = User(
        email="store-manager@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="매장 관리자",
        role="store_manager",
        store_id=own_store_id,
        is_active=True,
    )
    db_session.add(manager)
    await db_session.flush()
    return manager


@pytest.mark.asyncio
async def test_store_manager는_자신의_매장만_목록에서_조회해야_한다(
    db_session,
    db_async_client,
) -> None:
    """store_manager는 본인 매장만 목록으로 조회할 수 있어야 한다."""
    store_a = Store(name="강남점", location="서울", status="active")
    store_b = Store(name="해운대점", location="부산", status="active")
    db_session.add_all([store_a, store_b])
    await db_session.flush()

    manager = await _create_store_manager(db_session, own_store_id=store_a.id)
    token = create_access_token(subject=str(manager.id), role=manager.role)

    response = await db_async_client.get(
        "/api/v1/stores",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == str(store_a.id)


@pytest.mark.asyncio
async def test_store_manager는_다른_매장_상세_조회가_거부되어야_한다(
    db_session,
    db_async_client,
) -> None:
    """store_manager가 타 매장 상세 조회를 시도하면 403이어야 한다."""
    own_store = Store(name="잠실점", location="서울", status="active")
    other_store = Store(name="센텀점", location="부산", status="active")
    db_session.add_all([own_store, other_store])
    await db_session.flush()

    manager = await _create_store_manager(db_session, own_store_id=own_store.id)
    token = create_access_token(subject=str(manager.id), role=manager.role)

    response = await db_async_client.get(
        f"/api/v1/stores/{other_store.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert data["error_code"] == "HTTP_403"


@pytest.mark.asyncio
async def test_store_manager는_다른_매장_디바이스_등록이_거부되어야_한다(
    db_session,
    db_async_client,
) -> None:
    """store_manager가 타 매장 디바이스를 등록하려 하면 403이어야 한다."""
    own_store = Store(name="서면점", location="부산", status="active")
    other_store = Store(name="홍대점", location="서울", status="active")
    db_session.add_all([own_store, other_store])
    await db_session.flush()

    manager = await _create_store_manager(db_session, own_store_id=own_store.id)
    token = create_access_token(subject=str(manager.id), role=manager.role)

    response = await db_async_client.post(
        f"/api/v1/stores/{other_store.id}/devices",
        json={"device_code": "MIRROR-SEC-001", "gpu_model": "RTX 4060"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert data["error_code"] == "HTTP_403"


@pytest.mark.asyncio
async def test_store_manager는_다른_매장_세션으로_이벤트_등록이_거부되어야_한다(
    db_session,
    db_async_client,
) -> None:
    """store_manager가 타 매장 세션 이벤트를 등록하려 하면 403이어야 한다."""
    own_store = Store(name="대전점", location="대전", status="active")
    other_store = Store(name="광주점", location="광주", status="active")
    db_session.add_all([own_store, other_store])
    await db_session.flush()

    other_device = Device(
        store_id=other_store.id,
        device_code="MIRROR-SEC-002",
        status="online",
    )
    db_session.add(other_device)
    await db_session.flush()

    other_session = FittingSession(
        store_id=other_store.id,
        device_id=other_device.id,
    )
    db_session.add(other_session)

    garment = Garment(
        sku_code="SEC-GARMENT-001",
        brand="AUTOFIT",
        category="tshirt",
        name="권한 검증용 의류",
        status="active",
    )
    db_session.add(garment)
    await db_session.flush()

    manager = await _create_store_manager(db_session, own_store_id=own_store.id)
    token = create_access_token(subject=str(manager.id), role=manager.role)

    response = await db_async_client.post(
        "/api/v1/fitting/events",
        json={
            "events": [
                {
                    "session_id": str(other_session.id),
                    "garment_id": str(garment.id),
                    "selected_size": "M",
                    "fit_class": "regular",
                    "fit_scores": {
                        "chest": 0.85,
                        "shoulder": 0.88,
                        "waist": 0.81,
                        "sleeve": 0.86,
                    },
                    "confidence": 0.9,
                    "recommendation": "M",
                }
            ]
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert data["error_code"] == "HTTP_403"
