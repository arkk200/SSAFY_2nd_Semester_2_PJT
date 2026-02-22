"""사용자 관리 Pydantic 스키마.

DTO 명세서 v1.1 기준.
User의 생성, 수정, 응답 DTO를 정의한다.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import AutoFitBaseModel

UserRole = Literal["admin", "store_manager", "viewer"]


class UserCreateRequest(AutoFitBaseModel):
    """사용자 생성 요청."""

    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=100)
    role: UserRole
    store_id: UUID | None = None


class UserUpdateRequest(AutoFitBaseModel):
    """사용자 수정 요청."""

    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    role: UserRole | None = None
    store_id: UUID | None = None
    is_active: bool | None = None


class UserDTO(AutoFitBaseModel):
    """사용자 응답."""

    id: UUID
    email: str
    full_name: str
    role: UserRole
    store_id: UUID | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
