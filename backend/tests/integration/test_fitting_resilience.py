"""피팅 API 복원력 통합 테스트.

동시성 경쟁, 지연 상황, 비정상 입력을 검증한다.
"""

import asyncio
from datetime import datetime

import pytest

from app.core.security import create_access_token, get_password_hash
from app.models.garment import Garment, GarmentSize
from app.models.store import Device, Store
from app.models.user import User


def _parse_iso_datetime(raw_value: str) -> datetime:
    """ISO 8601 문자열을 datetime으로 변환한다."""
    return datetime.fromisoformat(raw_value.replace("Z", "+00:00"))


async def _prepare_fitting_fixture(db_session) -> tuple[str, str, str, str]:
    """세션 시작에 필요한 관리자/매장/디바이스/의류 데이터를 생성한다."""
    store = Store(name="복원력 테스트 매장", location="서울", status="active")
    db_session.add(store)
    await db_session.flush()

    device = Device(store_id=store.id, device_code="MIRROR-RESILIENCE-01", status="online")
    db_session.add(device)

    garment = Garment(
        sku_code="RESILIENCE-001",
        brand="AUTOFIT",
        category="tshirt",
        name="복원력 테스트 의류",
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

    admin = User(
        email="resilience-admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="복원력 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()

    token = create_access_token(subject=str(admin.id), role="admin")
    return str(store.id), str(device.id), str(garment.id), token


async def _start_session(db_async_client, store_id: str, device_id: str, token: str) -> str:
    """테스트용 피팅 세션을 시작한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={"store_id": store_id, "device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _build_event_payload(session_id: str, garment_id: str) -> dict:
    """유효한 이벤트 요청 본문을 생성한다."""
    return {
        "session_id": session_id,
        "garment_id": garment_id,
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


@pytest.mark.asyncio
async def test_비정상_이벤트_입력은_422로_차단되어야_한다(db_session, db_async_client) -> None:
    """유효하지 않은 입력은 피팅 이벤트 저장 이전에 검증 오류로 차단해야 한다."""
    store_id, device_id, garment_id, token = await _prepare_fitting_fixture(db_session)
    session_id = await _start_session(db_async_client, store_id, device_id, token)

    malicious_payload = _build_event_payload(session_id, garment_id)
    malicious_payload["fit_class"] = "regular; DROP TABLE fitting_events;"
    malicious_payload["fit_scores"] = {
        "chest": "1 OR 1=1",
        "shoulder": 0.92,
        "waist": 0.78,
        "sleeve": 0.88,
    }

    response = await db_async_client.post(
        "/api/v1/fitting/events",
        json={"events": [malicious_payload]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_지연된_이벤트_요청도_정상_처리되어야_한다(
    db_session,
    db_async_client,
    monkeypatch,
) -> None:
    """처리 지연이 발생해도 이벤트 배치 요청이 안정적으로 완료되어야 한다."""
    from app.services.fitting_service import FittingService

    store_id, device_id, garment_id, token = await _prepare_fitting_fixture(db_session)
    session_id = await _start_session(db_async_client, store_id, device_id, token)

    original_method = FittingService.create_events_batch

    async def delayed_create_events_batch(self, events, locked_sessions=None):
        await asyncio.sleep(0.05)
        return await original_method(self, events, locked_sessions)

    monkeypatch.setattr(FittingService, "create_events_batch", delayed_create_events_batch)

    response = await db_async_client.post(
        "/api/v1/fitting/events",
        json={"events": [_build_event_payload(session_id, garment_id)]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["created_count"] == 1
    assert data["failed_count"] == 0


@pytest.mark.asyncio
async def test_세션_종료와_이벤트_등록_경쟁시_종료시각_이후_이벤트가_없어야_한다(
    db_session,
    db_async_client,
) -> None:
    """동시성 경쟁 상황에서도 종료 이후 이벤트 유입이 없어야 한다."""
    store_id, device_id, garment_id, token = await _prepare_fitting_fixture(db_session)
    session_id = await _start_session(db_async_client, store_id, device_id, token)

    async def create_single_event():
        return await db_async_client.post(
            "/api/v1/fitting/events",
            json={"events": [_build_event_payload(session_id, garment_id)]},
            headers={"Authorization": f"Bearer {token}"},
        )

    async def close_session():
        await asyncio.sleep(0.01)
        return await db_async_client.post(
            f"/api/v1/fitting/sessions/{session_id}/close",
            json={"avg_fps": 28.2, "p95_latency_ms": 40.5, "error_count": 0},
            headers={"Authorization": f"Bearer {token}"},
        )

    close_task = asyncio.create_task(close_session())
    event_tasks = [asyncio.create_task(create_single_event()) for _ in range(20)]

    event_responses = await asyncio.gather(*event_tasks)
    close_response = await close_task

    assert close_response.status_code == 200
    for response in event_responses:
        assert response.status_code in {201, 409}

    session_response = await db_async_client.get(
        f"/api/v1/fitting/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert session_response.status_code == 200
    ended_at_raw = session_response.json()["ended_at"]
    assert ended_at_raw is not None
    ended_at = _parse_iso_datetime(ended_at_raw)

    events_response = await db_async_client.get(
        f"/api/v1/fitting/sessions/{session_id}/events",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert events_response.status_code == 200
    events = events_response.json()
    for event in events:
        assert _parse_iso_datetime(event["timestamp"]) <= ended_at
