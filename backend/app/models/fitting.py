"""피팅 세션 및 이벤트 ORM 모델.

ERD v1.1 §4.7~4.8 기준. ForeignKeyConstraint와 Partial UNIQUE Index를 활용하여
복합 FK 및 단일 활성 세션 제약을 DB 레벨에서 강제한다.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.store import Device, Store


class FittingSession(Base):
    """피팅 세션 엔티티.

    고객이 스마트 미러 앞에서 진행하는 가상 피팅 세션을 나타낸다.
    하나의 디바이스에서 동시에 활성화된 세션은 1개로 제한된다(Partial UNIQUE Index).
    """

    __tablename__ = "fitting_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # 성능 지표
    avg_fps: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    p95_latency_ms: Mapped[float | None] = mapped_column(Numeric(7, 2), nullable=True)
    error_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    # 관계
    store: Mapped[Store] = relationship(back_populates="fitting_sessions")
    device: Mapped[Device] = relationship(back_populates="fitting_sessions")
    events: Mapped[list[FittingEvent]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # 복합 FK: (store_id, device_id) → devices(store_id, id) — 매장-디바이스 정합성 보장
        ForeignKeyConstraint(
            ["store_id", "device_id"],
            ["devices.store_id", "devices.id"],
            ondelete="RESTRICT",
            name="fk_fitting_sessions_device",
        ),
        # store_id 단독 FK — stores 테이블 직접 참조
        ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            ondelete="RESTRICT",
            name="fk_fitting_sessions_store",
        ),
        CheckConstraint(
            "ended_at IS NULL OR ended_at > started_at",
            name="chk_fitting_sessions_time_range",
        ),
        CheckConstraint("avg_fps IS NULL OR avg_fps > 0", name="chk_fitting_sessions_avg_fps"),
        CheckConstraint(
            "p95_latency_ms IS NULL OR p95_latency_ms > 0",
            name="chk_fitting_sessions_p95_latency_ms",
        ),
        CheckConstraint("error_count >= 0", name="chk_fitting_sessions_error_count"),
        Index("idx_fitting_sessions_store_id", "store_id"),
        Index("idx_fitting_sessions_device_id", "device_id"),
        Index("idx_fitting_sessions_started_at", "started_at"),
        Index("idx_fitting_sessions_store_started", "store_id", "started_at"),
        # Partial UNIQUE Index: 디바이스당 활성 세션(ended_at IS NULL)은 1개만 허용
        Index(
            "uq_fitting_sessions_device_active",
            "device_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )


class FittingEvent(Base):
    """피팅 이벤트 엔티티.

    세션 중 발생하는 개별 의류 피팅 시도를 기록한다.
    핏 점수, 신체 측정치, 추천 사이즈 등 AI 분석 결과를 JSONB로 저장한다.
    """

    __tablename__ = "fitting_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    garment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    selected_size: Mapped[str] = mapped_column(String(8), nullable=False)
    fit_class: Mapped[str] = mapped_column(String(16), nullable=False)
    # AI 분석 결과 — JSONB 타입 사용
    fit_scores: Mapped[dict] = mapped_column(JSONB, nullable=False)
    body_measurements: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3), nullable=True)
    recommendation: Mapped[str | None] = mapped_column(String(8), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    # 관계
    session: Mapped[FittingSession] = relationship(back_populates="events")

    __table_args__ = (
        # session_id FK
        ForeignKeyConstraint(
            ["session_id"],
            ["fitting_sessions.id"],
            ondelete="CASCADE",
            name="fk_fitting_events_session",
        ),
        # 복합 FK: (garment_id, selected_size) → garment_sizes(garment_id, size_label)
        ForeignKeyConstraint(
            ["garment_id", "selected_size"],
            ["garment_sizes.garment_id", "garment_sizes.size_label"],
            ondelete="RESTRICT",
            name="fk_fitting_events_garment_size",
        ),
        # 복합 FK: (garment_id, recommendation) → garment_sizes(garment_id, size_label)
        # recommendation이 NULL일 때는 FK 체크가 자동으로 스킵됨
        ForeignKeyConstraint(
            ["garment_id", "recommendation"],
            ["garment_sizes.garment_id", "garment_sizes.size_label"],
            ondelete="RESTRICT",
            name="fk_fitting_events_garment_recommendation",
        ),
        CheckConstraint(
            "selected_size IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_fitting_events_selected_size",
        ),
        CheckConstraint(
            "fit_class IN ('tight', 'slim', 'regular', 'relaxed', 'oversized')",
            name="chk_fitting_events_fit_class",
        ),
        # fit_scores JSONB 구조 검증: object 타입이며 chest/shoulder/waist/sleeve 키가 존재해야 함
        CheckConstraint(
            "jsonb_typeof(fit_scores) = 'object' "
            "AND (fit_scores ? 'chest') "
            "AND (fit_scores ? 'shoulder') "
            "AND (fit_scores ? 'waist') "
            "AND (fit_scores ? 'sleeve') "
            "AND (fit_scores->>'chest')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'shoulder')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'waist')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'sleeve')::numeric BETWEEN 0 AND 1",
            name="chk_fitting_events_fit_scores",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="chk_fitting_events_confidence",
        ),
        CheckConstraint(
            "recommendation IS NULL OR recommendation IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_fitting_events_recommendation",
        ),
        Index("idx_fitting_events_session_id", "session_id"),
        Index("idx_fitting_events_garment_id", "garment_id"),
        Index("idx_fitting_events_timestamp", "timestamp"),
        Index("idx_fitting_events_fit_class", "fit_class"),
    )
