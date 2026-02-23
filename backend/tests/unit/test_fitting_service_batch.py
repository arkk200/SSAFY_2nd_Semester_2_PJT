"""피팅 서비스 배치 입력 단위 테스트."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.schemas.fitting import FitScoresDTO, FittingEventCreateRequest
from app.services.fitting_service import FittingService, SessionNotFoundError


def _build_event_request(session_id, garment_id) -> FittingEventCreateRequest:
    """유효한 이벤트 요청 DTO를 생성한다."""
    return FittingEventCreateRequest(
        session_id=session_id,
        garment_id=garment_id,
        selected_size="M",
        fit_class="regular",
        fit_scores=FitScoresDTO(
            chest=0.82,
            shoulder=0.88,
            waist=0.79,
            sleeve=0.9,
        ),
        confidence=0.91,
        recommendation="M",
    )


@pytest.mark.asyncio
async def test_소비자_경로는_누락_종료_세션을_이벤트별_실패로_처리해야_한다() -> None:
    """Given 누락/종료 세션이 섞인 배치가 들어오면
    When create_events_batch를 잠금 세션 없이 호출할 때
    Then 예외 없이 개별 실패 결과를 반환해야 한다
    """
    db = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    closed_session_id = uuid4()
    missing_session_id = uuid4()
    garment_id = uuid4()
    closed_session = SimpleNamespace(
        id=closed_session_id,
        ended_at=datetime.now(UTC),
    )

    service = FittingService(db)
    service._get_sessions_for_event_ingest = AsyncMock(  # type: ignore[method-assign]
        return_value={closed_session_id: closed_session}
    )
    service._get_existing_garment_ids = AsyncMock(  # type: ignore[method-assign]
        return_value={garment_id}
    )

    result = await service.create_events_batch(
        events=[
            _build_event_request(missing_session_id, garment_id),
            _build_event_request(closed_session_id, garment_id),
        ],
        locked_sessions=None,
    )

    assert result["created_count"] == 0
    assert result["failed_count"] == 2
    assert [row["reason"] for row in result["results"]] == [
        "session_not_found",
        "session_closed",
    ]

    service._get_sessions_for_event_ingest.assert_awaited_once()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_권한_사전검사용_세션_조회는_누락_세션을_예외로_처리해야_한다() -> None:
    """사전 세션 조회에서 누락 ID가 있으면 SessionNotFoundError를 발생해야 한다."""
    db = AsyncMock()

    existing_session_id = uuid4()
    missing_session_id = uuid4()
    session = SimpleNamespace(id=existing_session_id)

    service = FittingService(db)
    service._get_sessions_for_event_ingest = AsyncMock(  # type: ignore[method-assign]
        return_value={existing_session_id: session}
    )

    with pytest.raises(SessionNotFoundError):
        await service.get_sessions_for_event_ingest({existing_session_id, missing_session_id})


@pytest.mark.asyncio
async def test_권한_사전검사용_세션_조회는_정상_세션맵을_반환해야_한다() -> None:
    """모든 세션이 존재하면 사전 조회는 세션 맵을 그대로 반환해야 한다."""
    db = AsyncMock()

    session_id = uuid4()
    session = SimpleNamespace(id=session_id)

    service = FittingService(db)
    service._get_sessions_for_event_ingest = AsyncMock(  # type: ignore[method-assign]
        return_value={session_id: session}
    )

    result = await service.get_sessions_for_event_ingest({session_id})

    assert result == {session_id: session}
    service._get_sessions_for_event_ingest.assert_awaited_once_with(
        {session_id},
        lock_rows=False,
    )
