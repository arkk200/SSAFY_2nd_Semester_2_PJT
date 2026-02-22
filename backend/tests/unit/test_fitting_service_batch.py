"""피팅 서비스 배치 입력 단위 테스트."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.schemas.fitting import FitScoresDTO, FittingEventCreateRequest
from app.services.fitting_service import FittingService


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
