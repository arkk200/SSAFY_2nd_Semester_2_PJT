"""매장 및 디바이스 ORM 모델.

ERD v1.1 §4.1~4.2 기준. 모든 제약조건을 DB 레벨에서 강제한다.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.fitting import FittingSession
    from app.models.user import User


class Store(Base):
    """매장 엔티티.

    서비스가 배포된 리테일 매장 정보를 관리한다.
    모든 디바이스, 관리자, 피팅 세션은 특정 매장에 소속된다.
    """

    __tablename__ = "stores"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()"), onupdate=datetime.utcnow
    )

    # 관계
    devices: Mapped[list[Device]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )
    users: Mapped[list[User]] = relationship(back_populates="store")
    fitting_sessions: Mapped[list[FittingSession]] = relationship(
        back_populates="store"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'inactive', 'maintenance')",
            name="chk_stores_status",
        ),
        Index("idx_stores_status", "status"),
    )


class Device(Base):
    """디바이스(스마트 미러) 엔티티.

    매장에 설치된 미러 하드웨어 정보를 관리한다.
    GPU 모델, 온/오프라인 상태, 하트비트를 기록한다.
    """

    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    device_code: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False
    )
    gpu_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="offline"
    )
    api_key_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    api_key_issued_at: Mapped[datetime | None] = mapped_column(nullable=True)
    last_heartbeat: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()")
    )

    # 관계
    store: Mapped[Store] = relationship(back_populates="devices")
    fitting_sessions: Mapped[list[FittingSession]] = relationship(
        back_populates="device"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('online', 'offline', 'error')",
            name="chk_devices_status",
        ),
        CheckConstraint(
            "(api_key_hash IS NULL AND api_key_issued_at IS NULL) OR "
            "(api_key_hash IS NOT NULL AND api_key_issued_at IS NOT NULL)",
            name="chk_devices_api_key_pair",
        ),
        UniqueConstraint("store_id", "id", name="uq_devices_store_id_id"),
        Index("idx_devices_store_id", "store_id"),
        Index("idx_devices_status", "status"),
        Index("idx_devices_last_heartbeat", "last_heartbeat"),
        {"comment": "매장에 설치된 미러 하드웨어"},
    )
