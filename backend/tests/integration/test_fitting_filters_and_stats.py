"""피팅 세션 필터 및 당일 이벤트 통합 테스트."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.fitting import FittingEvent, FittingSession
from app.models.garment import Garment, GarmentSize
from app.models.store import Device, Store


def _auth_headers(token: str) -> dict[str, str]:
    """Bearer 인증 헤더를 생성한다."""
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_세션_상태_필터는_서버에서_페이지네이션과_함께_적용되어야_한다(
    db_session,
    db_async_client,
    admin_token,
) -> None:
    """status 쿼리 파라미터로 active/ended 필터링을 적용해야 한다."""
    now = datetime.now(UTC)

    store = Store(name="세션 필터 매장", location="서울", status="active")
    db_session.add(store)
    await db_session.flush()

    device = Device(store_id=store.id, device_code="MIRROR-FILTER-001", status="online")
    db_session.add(device)
    await db_session.flush()

    active_session = FittingSession(
        store_id=store.id,
        device_id=device.id,
        started_at=now - timedelta(minutes=10),
        ended_at=None,
    )
    ended_session = FittingSession(
        store_id=store.id,
        device_id=device.id,
        started_at=now - timedelta(hours=1),
        ended_at=now - timedelta(minutes=30),
    )
    db_session.add_all([active_session, ended_session])
    await db_session.flush()

    active_response = await db_async_client.get(
        "/api/v1/fitting/sessions",
        params={"status": "active", "limit": 20, "offset": 0},
        headers=_auth_headers(admin_token),
    )
    assert active_response.status_code == 200
    active_data = active_response.json()
    assert active_data["total"] == 1
    assert len(active_data["items"]) == 1
    assert active_data["items"][0]["ended_at"] is None

    ended_response = await db_async_client.get(
        "/api/v1/fitting/sessions",
        params={"status": "ended", "limit": 20, "offset": 0},
        headers=_auth_headers(admin_token),
    )
    assert ended_response.status_code == 200
    ended_data = ended_response.json()
    assert ended_data["total"] == 1
    assert len(ended_data["items"]) == 1
    assert ended_data["items"][0]["ended_at"] is not None


@pytest.mark.asyncio
async def test_오늘_이벤트_집계는_세션시작시각이_아닌_이벤트시각_기준이어야_한다(
    db_session,
    db_async_client,
    admin_token,
) -> None:
    """전날 시작 세션의 오늘 이벤트도 당일 집계에 포함해야 한다."""
    now = datetime.now(UTC)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    store = Store(name="이벤트 집계 매장", location="부산", status="active")
    db_session.add(store)
    await db_session.flush()

    device = Device(store_id=store.id, device_code="MIRROR-STATS-001", status="online")
    db_session.add(device)
    await db_session.flush()

    garment = Garment(
        sku_code="STATS-001",
        brand="AUTOFIT",
        category="tshirt",
        name="집계 테스트 의류",
        status="active",
    )
    db_session.add(garment)
    await db_session.flush()

    garment_size = GarmentSize(
        garment_id=garment.id,
        size_label="M",
        chest_cm=100,
        shoulder_cm=45,
        waist_cm=90,
        sleeve_cm=60,
        length_cm=70,
    )
    db_session.add(garment_size)
    await db_session.flush()

    session = FittingSession(
        store_id=store.id,
        device_id=device.id,
        started_at=today_start - timedelta(hours=1),
        ended_at=None,
    )
    db_session.add(session)
    await db_session.flush()

    yesterday_event = FittingEvent(
        session_id=session.id,
        garment_id=garment.id,
        selected_size="M",
        fit_class="regular",
        fit_scores={"chest": 0.8, "shoulder": 0.8, "waist": 0.8, "sleeve": 0.8},
        confidence=0.9,
        recommendation="M",
        timestamp=today_start - timedelta(minutes=1),
    )
    today_event = FittingEvent(
        session_id=session.id,
        garment_id=garment.id,
        selected_size="M",
        fit_class="regular",
        fit_scores={"chest": 0.9, "shoulder": 0.9, "waist": 0.9, "sleeve": 0.9},
        confidence=0.95,
        recommendation="M",
        timestamp=today_start + timedelta(minutes=30),
    )
    db_session.add_all([yesterday_event, today_event])
    await db_session.flush()

    response = await db_async_client.get(
        "/api/v1/fitting/events/stats/today",
        headers=_auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["total_events_today"] == 1
