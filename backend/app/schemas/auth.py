"""인증 관련 Pydantic 스키마.

DTO 명세서 v1.1 §2 기준.
로그인, 토큰 갱신, 사용자 프로필 DTO를 정의한다.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import AutoFitBaseModel


class LoginRequest(AutoFitBaseModel):
    """로그인 요청."""

    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginResponse(AutoFitBaseModel):
    """로그인 응답 — JWT 토큰 쌍."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # 초 단위


class TokenRefreshRequest(AutoFitBaseModel):
    """토큰 갱신 요청."""

    refresh_token: str


class TokenRefreshResponse(AutoFitBaseModel):
    """토큰 갱신 응답."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserProfile(AutoFitBaseModel):
    """인증된 사용자 프로필."""

    id: UUID
    email: str
    full_name: str
    role: Literal["admin", "store_manager", "viewer"]
    store_id: UUID | None = None
    is_active: bool
    created_at: datetime
