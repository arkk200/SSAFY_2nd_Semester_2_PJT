"""사용자(관리자) ORM 모델.

ERD v1.1 §4.3 기준. 이메일 형식, 소문자 강제, 역할-매장 매핑 규칙을
모두 DB 레벨의 CHECK 제약으로 강제한다.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.store import Store


class User(Base):
    """사용자 엔티티.

    관리 대시보드에 접근하는 관리자/매장 매니저/뷰어 계정을 관리한다.
    역할에 따라 매장 소속 여부가 제약된다:
      - admin: store_id 반드시 NULL (전체 관리자)
      - store_manager: store_id 반드시 NOT NULL (매장 소속 필수)
      - viewer: store_id 제약 없음
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    store_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()"), onupdate=datetime.utcnow
    )

    # 관계
    store: Mapped[Store | None] = relationship(back_populates="users")

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'store_manager', 'viewer')",
            name="chk_users_role",
        ),
        # 이메일 형식 정규식 검증
        CheckConstraint(
            "email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$'",
            name="chk_users_email_format",
        ),
        # 이메일은 항상 소문자로 저장
        CheckConstraint(
            "email = lower(email)",
            name="chk_users_email_lowercase",
        ),
        # 역할-매장 매핑 규칙:
        #   store_manager는 반드시 매장이 있어야 하고, admin은 매장이 없어야 함
        CheckConstraint(
            "(role <> 'store_manager' OR store_id IS NOT NULL) "
            "AND (role <> 'admin' OR store_id IS NULL)",
            name="chk_users_role_store_mapping",
        ),
        Index("idx_users_store_id", "store_id"),
        Index("idx_users_role", "role"),
    )
