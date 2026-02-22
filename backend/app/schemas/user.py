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

    email: EmailStr = Field(
        max_length=255, description="사용자 이메일 주소", examples=["manager@store.com"]
    )
    password: str = Field(
        min_length=8, max_length=128, description="비밀번호 (8~128자)", examples=["secureP@ss123"]
    )
    full_name: str = Field(
        min_length=1, max_length=100, description="사용자 이름", examples=["김매니저"]
    )
    role: UserRole = Field(
        description=(
            "사용자 역할 (admin: 전체 관리자, store_manager: 매장 관리자, viewer: 조회 전용)"
        )
    )
    store_id: UUID | None = Field(
        default=None,
        description="소속 매장 ID (매장 관리자인 경우 필수)",
        examples=["550e8400-e29b-41d4-a716-446655440100"],
    )


class UserUpdateRequest(AutoFitBaseModel):
    """사용자 수정 요청."""

    full_name: str | None = Field(
        default=None, min_length=1, max_length=100, description="사용자 이름"
    )
    role: UserRole | None = Field(default=None, description="사용자 역할")
    store_id: UUID | None = Field(default=None, description="소속 매장 ID")
    is_active: bool | None = Field(default=None, description="계정 활성 여부")


class UserDTO(AutoFitBaseModel):
    """사용자 응답."""

    id: UUID = Field(
        description="사용자 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440000"]
    )
    email: str = Field(description="사용자 이메일 주소", examples=["manager@store.com"])
    full_name: str = Field(description="사용자 이름", examples=["김매니저"])
    role: UserRole = Field(description="사용자 역할 (admin, store_manager, viewer)")
    store_id: UUID | None = Field(
        default=None, description="소속 매장 ID", examples=["550e8400-e29b-41d4-a716-446655440100"]
    )
    is_active: bool = Field(description="계정 활성 여부", examples=[True])
    created_at: datetime = Field(description="계정 생성 시각", examples=["2026-01-10T09:00:00Z"])
    updated_at: datetime = Field(description="최종 수정 시각", examples=["2026-01-15T14:30:00Z"])
