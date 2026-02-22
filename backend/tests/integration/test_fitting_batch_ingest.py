"""피팅 이벤트 배치 입력 통합 테스트.

소비자 경로(create_events_batch 단독 호출)에서
누락/종료 세션이 섞여도 유효 이벤트는 저장되고 배치가 중단되지 않아야 한다.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fitting import FittingEvent, FittingSession
from app.models.garment import Garment, GarmentSize
from app.models.store import Device, Store
from app.schemas.fitting import FitScoresDTO, FittingEventCreateRequest
from app.services.fitting_service import FittingService


async def _prepare_batch_fixture(db_session: AsyncSession) -> tuple[UUID, UUID, UUID]:
    """배치 입력 테스트에 필요한 세션/의류 데이터를 준비한다."""
    now = datetime.now(UTC)

    store = Store(name="배치 입력 테스트 매장", location="서울", status="active")
    db_session.add(store)
    await db_session.flush()

    device = Device(
        store_id=store.id,
        device_code=f"BATCH-DEVICE-{uuid4().hex[:8]}",
        status="online",
    )
    db_session.add(device)
    await db_session.flush()

    active_session = FittingSession(
        store_id=store.id,
        device_id=device.id,
        started_at=now - timedelta(minutes=5),
    )
    closed_session = FittingSession(
        store_id=store.id,
        device_id=device.id,
        started_at=now - timedelta(minutes=30),
        ended_at=now - timedelta(minutes=20),
    )
    db_session.add(active_session)
    db_session.add(closed_session)

    garment = Garment(
        sku_code=f"BATCH-GARMENT-{uuid4().hex[:8]}",
        brand="AUTOFIT",
        category="tshirt",
        name="배치 테스트 의류",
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

    return active_session.id, closed_session.id, garment.id


def _build_event_request(
    session_id: UUID,
    garment_id: UUID,
) -> FittingEventCreateRequest:
    """유효한 이벤트 요청 DTO를 생성한다."""
    return FittingEventCreateRequest(
        session_id=session_id,
        garment_id=garment_id,
        selected_size="M",
        fit_class="regular",
        fit_scores=FitScoresDTO(
            chest=0.8,
            shoulder=0.9,
            waist=0.7,
            sleeve=0.85,
        ),
        confidence=0.92,
        recommendation="M",
    )


@pytest.mark.asyncio
async def test_누락_세션이_섞여도_유효_이벤트는_저장되어야_한다(
    db_session: AsyncSession,
) -> None:
    """배치 내 누락 세션은 개별 실패 처리하고 전체 저장은 계속되어야 한다."""
    active_session_id, _closed_session_id, garment_id = await _prepare_batch_fixture(db_session)
    service = FittingService(db_session)

    result = await service.create_events_batch(
        [
            _build_event_request(active_session_id, garment_id),
            _build_event_request(uuid4(), garment_id),
        ],
        locked_sessions=None,
    )

    assert result["created_count"] == 1
    assert result["failed_count"] == 1
    assert result["results"][0]["status"] == "created"
    assert result["results"][1]["status"] == "failed"
    assert result["results"][1]["reason"] == "session_not_found"

    event_count_result = await db_session.execute(select(func.count(FittingEvent.id)))
    assert event_count_result.scalar_one() == 1


@pytest.mark.asyncio
async def test_종료_세션이_섞여도_배치가_중단되지_않아야_한다(
    db_session: AsyncSession,
) -> None:
    """종료 세션 이벤트는 실패 처리하고 다른 유효 이벤트는 저장되어야 한다."""
    active_session_id, closed_session_id, garment_id = await _prepare_batch_fixture(db_session)
    service = FittingService(db_session)

    result = await service.create_events_batch(
        [
            _build_event_request(closed_session_id, garment_id),
            _build_event_request(active_session_id, garment_id),
        ],
        locked_sessions=None,
    )

    assert result["created_count"] == 1
    assert result["failed_count"] == 1
    assert result["results"][0]["status"] == "failed"
    assert result["results"][0]["reason"] == "session_closed"
    assert result["results"][1]["status"] == "created"

    event_count_result = await db_session.execute(select(func.count(FittingEvent.id)))
    assert event_count_result.scalar_one() == 1
