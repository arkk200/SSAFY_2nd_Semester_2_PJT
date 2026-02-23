"""피팅 세션 및 이벤트 서비스 모듈.

세션 생성/종료/조회, 이벤트 일괄 등록 비즈니스 로직을 담당한다.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.core.metrics import record_fitting_event, record_fitting_session
from app.models.fitting import FittingEvent, FittingSession
from app.models.garment import Garment
from app.models.store import Device
from app.schemas.fitting import (
    FittingEventCreateRequest,
    SessionCloseRequest,
    SessionStartRequest,
)

logger = get_logger(__name__)


class SessionNotFoundError(ValueError):
    """세션을 찾을 수 없을 때 발생한다."""


class SessionAlreadyClosedError(ValueError):
    """이미 종료된 세션에 작업을 수행할 때 발생한다."""


class FittingService:
    """피팅 세션/이벤트 비즈니스 로직을 처리한다."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # --- 세션 관리 ---

    async def create_session(self, request: SessionStartRequest) -> FittingSession:
        """피팅 세션을 시작한다.

        Args:
            request: 세션 시작 요청 DTO (store_id, device_id)

        Returns:
            생성된 FittingSession 엔티티

        Raises:
            ValueError: 디바이스가 존재하지 않거나 매장에 속하지 않을 때
            IntegrityError: 동일 디바이스에서 이미 활성 세션이 존재할 때
        """
        device = await self._get_device(request.device_id, request.store_id)
        if device is None:
            raise ValueError(
                f"매장(ID={request.store_id})에 속한 "
                f"디바이스(ID={request.device_id})를 찾을 수 없습니다."
            )

        session = FittingSession(
            store_id=request.store_id,
            device_id=request.device_id,
        )
        self.db.add(session)
        await self.db.flush()

        await self.db.commit()
        await self.db.refresh(session)

        record_fitting_session("started")
        logger.info(
            "피팅 세션이 시작되었습니다.",
            session_id=str(session.id),
            store_id=str(session.store_id),
            device_id=str(session.device_id),
        )
        return session

    async def close_session(self, session_id: UUID, request: SessionCloseRequest) -> FittingSession:
        """피팅 세션을 종료한다.

        Args:
            session_id: 종료할 세션 UUID
            request: 종료 요청 DTO (성능 메트릭)

        Returns:
            종료된 FittingSession 엔티티

        Raises:
            SessionNotFoundError: 세션이 존재하지 않는 경우
            SessionAlreadyClosedError: 세션이 이미 종료된 경우
        """
        session = await self._get_session_for_update(session_id)
        if session is None:
            raise SessionNotFoundError(f"세션(ID={session_id})을 찾을 수 없습니다.")

        if session.ended_at is not None:
            raise SessionAlreadyClosedError(f"세션(ID={session_id})은 이미 종료된 상태입니다.")

        session.ended_at = datetime.now(UTC)

        if request.avg_fps is not None:
            session.avg_fps = request.avg_fps
        if request.p95_latency_ms is not None:
            session.p95_latency_ms = request.p95_latency_ms
        if request.error_count is not None:
            session.error_count = request.error_count

        await self.db.commit()
        await self.db.refresh(session, attribute_names=["events"])

        record_fitting_session("closed")
        logger.info(
            "피팅 세션이 종료되었습니다.",
            session_id=str(session.id),
            store_id=str(session.store_id),
            device_id=str(session.device_id),
            error_count=session.error_count,
        )
        return session

    async def get_session(self, session_id: UUID) -> FittingSession | None:
        """세션을 상세 조회한다 (store, device, events 관계 포함).

        Args:
            session_id: 세션 UUID

        Returns:
            FittingSession 엔티티 또는 None
        """
        result = await self.db.execute(
            select(FittingSession)
            .where(FittingSession.id == session_id)
            .options(
                selectinload(FittingSession.store),
                selectinload(FittingSession.device),
                selectinload(FittingSession.events),
            )
        )
        return result.scalar_one_or_none()

    async def list_sessions(
        self,
        offset: int = 0,
        limit: int = 20,
        store_id: UUID | None = None,
        device_id: UUID | None = None,
        status_filter: str | None = None,
    ) -> tuple[list[FittingSession], int, dict[UUID, int]]:
        """세션 목록을 조회한다.

        Args:
            offset: 건너뛸 레코드 수
            limit: 반환할 최대 레코드 수
            store_id: 매장 ID 필터 (선택)
            device_id: 디바이스 ID 필터 (선택)
            status_filter: 세션 상태 필터 (active | ended)

        Returns:
            (세션 목록, 전체 개수, 세션별 이벤트 수) 튜플
        """
        query = select(FittingSession).options(
            selectinload(FittingSession.store),
            selectinload(FittingSession.device),
        )
        count_query = select(func.count(FittingSession.id))

        if store_id:
            query = query.where(FittingSession.store_id == store_id)
            count_query = count_query.where(FittingSession.store_id == store_id)

        if device_id:
            query = query.where(FittingSession.device_id == device_id)
            count_query = count_query.where(FittingSession.device_id == device_id)

        if status_filter == "active":
            query = query.where(FittingSession.ended_at.is_(None))
            count_query = count_query.where(FittingSession.ended_at.is_(None))
        elif status_filter == "ended":
            query = query.where(FittingSession.ended_at.is_not(None))
            count_query = count_query.where(FittingSession.ended_at.is_not(None))

        query = query.order_by(FittingSession.started_at.desc()).offset(offset).limit(limit)

        result = await self.db.execute(query)
        sessions = list(result.scalars().unique().all())

        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        event_counts = await self._get_event_counts([session.id for session in sessions])
        return sessions, total, event_counts

    # --- 이벤트 관리 ---

    async def get_sessions_for_event_ingest(
        self,
        session_ids: set[UUID],
    ) -> dict[UUID, FittingSession]:
        """이벤트 입력 대상 세션을 잠금 없이 조회한다.

        권한 검증을 먼저 수행하기 위한 사전 조회 용도이다.
        """
        session_map = await self._get_sessions_for_event_ingest(
            session_ids,
            lock_rows=False,
        )

        missing_ids = [
            session_id for session_id in sorted(session_ids) if session_id not in session_map
        ]
        if missing_ids:
            raise SessionNotFoundError(f"세션(ID={missing_ids[0]})을 찾을 수 없습니다.")

        return session_map

    async def lock_sessions_for_event_ingest(
        self,
        session_ids: set[UUID],
    ) -> dict[UUID, FittingSession]:
        """이벤트 입력 대상 세션을 잠그고 활성 상태를 검증한다."""
        session_map = await self._get_sessions_for_event_ingest(
            session_ids,
            lock_rows=True,
        )
        sessions = list(session_map.values())

        missing_ids = [
            session_id for session_id in sorted(session_ids) if session_id not in session_map
        ]
        if missing_ids:
            raise SessionNotFoundError(f"세션(ID={missing_ids[0]})을 찾을 수 없습니다.")

        closed_ids = [session.id for session in sessions if session.ended_at is not None]
        if closed_ids:
            raise SessionAlreadyClosedError(f"세션(ID={closed_ids[0]})은 이미 종료된 상태입니다.")

        return session_map

    async def create_events_batch(
        self,
        events: list[FittingEventCreateRequest],
        locked_sessions: dict[UUID, FittingSession] | None = None,
    ) -> dict:
        """피팅 이벤트를 일괄 등록한다.

        Args:
            events: 피팅 이벤트 생성 요청 목록
            locked_sessions: 잠금 검증이 완료된 세션 맵

        Returns:
            {created_count, failed_count, results: [{id, status, reason}]} 딕셔너리
        """
        if not events:
            return {
                "created_count": 0,
                "failed_count": 0,
                "results": [],
            }

        active_sessions = locked_sessions
        if active_sessions is None:
            # 소비자 경로에서는 누락/종료 세션으로 인해 배치 전체가 실패하지 않도록
            # 세션을 잠금 조회하되 개별 이벤트 단위로 실패 처리한다.
            active_sessions = await self._get_sessions_for_event_ingest(
                {event.session_id for event in events},
                lock_rows=True,
            )

        existing_garment_ids = await self._get_existing_garment_ids(
            {event.garment_id for event in events}
        )

        results: list[dict] = []
        created_count = 0
        failed_count = 0

        for event_req in events:
            session = active_sessions.get(event_req.session_id)
            if session is None:
                results.append({"id": None, "status": "failed", "reason": "session_not_found"})
                failed_count += 1
                continue

            if session.ended_at is not None:
                results.append({"id": None, "status": "failed", "reason": "session_closed"})
                failed_count += 1
                continue

            if event_req.garment_id not in existing_garment_ids:
                results.append({"id": None, "status": "failed", "reason": "garment_not_found"})
                failed_count += 1
                continue

            try:
                async with self.db.begin_nested():
                    event = FittingEvent(
                        session_id=event_req.session_id,
                        garment_id=event_req.garment_id,
                        selected_size=event_req.selected_size,
                        fit_class=event_req.fit_class,
                        fit_scores=event_req.fit_scores.model_dump(),
                        body_measurements=(
                            event_req.body_measurements.model_dump()
                            if event_req.body_measurements
                            else None
                        ),
                        confidence=event_req.confidence,
                        recommendation=event_req.recommendation,
                    )
                    self.db.add(event)
                    await self.db.flush()
            except IntegrityError:
                results.append({"id": None, "status": "failed", "reason": "integrity_error"})
                failed_count += 1
                continue

            results.append({"id": event.id, "status": "created", "reason": None})
            created_count += 1

        if created_count > 0:
            await self.db.commit()
        else:
            await self.db.rollback()

        record_fitting_event("created", created_count)
        record_fitting_event("failed", failed_count)
        logger.info(
            "피팅 이벤트 배치 처리가 완료되었습니다.",
            requested_count=len(events),
            created_count=created_count,
            failed_count=failed_count,
        )

        return {
            "created_count": created_count,
            "failed_count": failed_count,
            "results": results,
        }

    async def list_session_events(self, session_id: UUID) -> list[FittingEvent]:
        """세션의 피팅 이벤트 목록을 조회한다.

        Args:
            session_id: 세션 UUID

        Returns:
            FittingEvent 목록 (시간순 정렬)
        """
        result = await self.db.execute(
            select(FittingEvent)
            .where(FittingEvent.session_id == session_id)
            .order_by(FittingEvent.timestamp.asc())
        )
        return list(result.scalars().all())

    async def count_events_since(
        self,
        since: datetime,
        *,
        store_id: UUID | None = None,
    ) -> int:
        """지정 시각 이후 발생한 피팅 이벤트 수를 집계한다.

        Args:
            since: 집계 시작 시각(이상)
            store_id: 매장 ID 필터 (선택)

        Returns:
            집계된 이벤트 수
        """
        query = (
            select(func.count(FittingEvent.id))
            .select_from(FittingEvent)
            .join(FittingSession, FittingEvent.session_id == FittingSession.id)
            .where(FittingEvent.timestamp >= since)
        )

        if store_id is not None:
            query = query.where(FittingSession.store_id == store_id)

        result = await self.db.execute(query)
        return result.scalar_one()

    # --- 내부 헬퍼 ---

    async def _get_device(self, device_id: UUID, store_id: UUID) -> Device | None:
        """디바이스를 조회하고 매장 소속을 검증한다."""
        result = await self.db.execute(
            select(Device).where(
                Device.id == device_id,
                Device.store_id == store_id,
            )
        )
        return result.scalar_one_or_none()

    async def _get_session_for_update(self, session_id: UUID) -> FittingSession | None:
        """세션 레코드를 행 잠금으로 조회한다."""
        result = await self.db.execute(
            select(FittingSession).where(FittingSession.id == session_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def _get_existing_garment_ids(self, garment_ids: set[UUID]) -> set[UUID]:
        """존재하는 의류 ID 집합을 조회한다."""
        if not garment_ids:
            return set()

        result = await self.db.execute(select(Garment.id).where(Garment.id.in_(garment_ids)))
        return set(result.scalars().all())

    async def _get_sessions_for_event_ingest(
        self,
        session_ids: set[UUID],
        *,
        lock_rows: bool,
    ) -> dict[UUID, FittingSession]:
        """이벤트 입력 대상 세션을 조회한다.

        Args:
            session_ids: 조회할 세션 ID 집합
            lock_rows: True면 행 잠금을 획득한다

        Returns:
            {session_id: FittingSession} 딕셔너리
        """
        if not session_ids:
            return {}

        query = (
            select(FittingSession)
            .where(FittingSession.id.in_(session_ids))
            .order_by(FittingSession.id)
        )
        if lock_rows:
            query = query.with_for_update()

        result = await self.db.execute(query)
        sessions = list(result.scalars().all())
        return {session.id: session for session in sessions}

    async def _get_event_counts(self, session_ids: list[UUID]) -> dict[UUID, int]:
        """세션별 이벤트 수를 일괄 집계한다."""
        if not session_ids:
            return {}

        result = await self.db.execute(
            select(FittingEvent.session_id, func.count(FittingEvent.id))
            .where(FittingEvent.session_id.in_(session_ids))
            .group_by(FittingEvent.session_id)
        )
        return dict(result.all())
