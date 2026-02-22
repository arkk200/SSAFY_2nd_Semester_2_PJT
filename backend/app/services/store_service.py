"""매장 관리 서비스 모듈.

매장 CRUD, 통계 조회, 디바이스 관리 비즈니스 로직을 담당한다.
"""

from datetime import UTC
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.models.fitting import FittingSession
from app.models.store import Device, Store
from app.schemas.store import StoreCreateRequest, StoreUpdateRequest

logger = get_logger(__name__)


class StoreService:
    """매장 CRUD 비즈니스 로직을 처리한다."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_store(self, request: StoreCreateRequest) -> Store:
        """매장을 생성한다.

        Args:
            request: 매장 생성 요청 DTO

        Returns:
            생성된 Store 엔티티
        """
        store = Store(
            name=request.name,
            location=request.location,
            status=request.status or "active",
        )
        self.db.add(store)
        await self.db.commit()
        await self.db.refresh(store)
        return store

    async def get_store(self, store_id: UUID) -> Store | None:
        """ID로 매장을 조회한다 (디바이스 관계 포함).

        Args:
            store_id: 매장 UUID

        Returns:
            Store 엔티티 또는 None (devices 관계 로드됨)
        """
        result = await self.db.execute(
            select(Store).where(Store.id == store_id).options(selectinload(Store.devices))
        )
        return result.scalar_one_or_none()

    async def list_stores(
        self,
        offset: int = 0,
        limit: int = 20,
        store_id: UUID | None = None,
    ) -> tuple[list[Store], int]:
        """매장 목록을 조회한다.

        Args:
            offset: 건너뛸 레코드 수
            limit: 반환할 최대 레코드 수

        Returns:
            (매장 목록, 전체 개수) 튜플
        """
        query = (
            select(Store)
            .options(selectinload(Store.devices))
            .order_by(Store.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        count_query = select(func.count(Store.id))

        if store_id is not None:
            query = query.where(Store.id == store_id)
            count_query = count_query.where(Store.id == store_id)

        result = await self.db.execute(query)
        stores = list(result.scalars().unique().all())

        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        return stores, total

    async def get_active_session_counts(self, store_ids: list[UUID]) -> dict[UUID, int]:
        """매장별 활성 세션 수를 일괄 조회한다.

        Args:
            store_ids: 조회할 매장 ID 목록

        Returns:
            {store_id: 활성 세션 수} 딕셔너리
        """
        if not store_ids:
            return {}

        result = await self.db.execute(
            select(FittingSession.store_id, func.count(FittingSession.id))
            .where(
                FittingSession.store_id.in_(store_ids),
                FittingSession.ended_at.is_(None),
            )
            .group_by(FittingSession.store_id)
        )

        return dict(result.all())

    async def update_store(self, store_id: UUID, request: StoreUpdateRequest) -> Store | None:
        """매장 정보를 수정한다.

        Args:
            store_id: 수정할 매장 UUID
            request: 수정 요청 DTO

        Returns:
            수정된 Store 엔티티 또는 None
        """
        store = await self.get_store(store_id)
        if store is None:
            return None

        update_data = request.model_dump(exclude_unset=True, exclude_none=True)
        for field, value in update_data.items():
            setattr(store, field, value)

        await self.db.commit()
        await self.db.refresh(store)
        logger.info(
            "매장 정보가 수정되었습니다.",
            store_id=str(store.id),
            updated_fields=list(update_data),
        )
        return store

    async def get_store_stats(self, store_id: UUID) -> dict:
        """매장 통계를 조회한다.

        Args:
            store_id: 매장 UUID

        Returns:
            total_sessions, total_events, active_sessions, avg_fps_7d 포함 딕셔너리
        """
        from datetime import datetime, timedelta

        from app.models.fitting import FittingEvent

        # 전체 세션 수
        total_sessions_result = await self.db.execute(
            select(func.count(FittingSession.id)).where(FittingSession.store_id == store_id)
        )
        total_sessions = total_sessions_result.scalar_one()

        # 전체 이벤트 수
        total_events_result = await self.db.execute(
            select(func.count(FittingEvent.id))
            .join(FittingSession, FittingEvent.session_id == FittingSession.id)
            .where(FittingSession.store_id == store_id)
        )
        total_events = total_events_result.scalar_one()

        # 활성 세션 수
        active_sessions_result = await self.db.execute(
            select(func.count(FittingSession.id)).where(
                FittingSession.store_id == store_id,
                FittingSession.ended_at.is_(None),
            )
        )
        active_sessions = active_sessions_result.scalar_one()

        # 7일 평균 FPS
        seven_days_ago = datetime.now(UTC) - timedelta(days=7)
        avg_fps_result = await self.db.execute(
            select(func.avg(FittingSession.avg_fps)).where(
                FittingSession.store_id == store_id,
                FittingSession.started_at >= seven_days_ago,
                FittingSession.avg_fps.isnot(None),
            )
        )
        avg_fps_7d = avg_fps_result.scalar_one()

        return {
            "total_sessions": total_sessions,
            "total_events": total_events,
            "active_sessions": active_sessions,
            "avg_fps_7d": float(avg_fps_7d) if avg_fps_7d else None,
        }

    async def create_device(
        self,
        store_id: UUID,
        device_code: str,
        gpu_model: str | None = None,
    ) -> Device:
        """매장에 디바이스를 등록한다.

        Args:
            store_id: 소속 매장 UUID
            device_code: 디바이스 코드 (유니크)
            gpu_model: GPU 모델명 (선택)

        Returns:
            생성된 Device 엔티티
        """
        device = Device(
            store_id=store_id,
            device_code=device_code,
            gpu_model=gpu_model,
        )
        self.db.add(device)
        await self.db.commit()
        await self.db.refresh(device)
        logger.info(
            "디바이스가 등록되었습니다.",
            store_id=str(store_id),
            device_id=str(device.id),
            device_code=device_code,
        )
        return device
