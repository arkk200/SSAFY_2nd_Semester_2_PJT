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

    email: EmailStr = Field(
        max_length=255,
        description="로그인 이메일 주소",
        examples=["admin@autofit.com"],
    )
    password: str = Field(
        min_length=8,
        max_length=128,
        description="비밀번호 (8~128자)",
        examples=["secureP@ss123"],
    )


class LoginResponse(AutoFitBaseModel):
    """로그인 응답 — JWT 토큰 쌍."""

    access_token: str = Field(
        description="JWT 액세스 토큰",
        examples=["eyJhbGciOiJIUzI1NiIs..."],
    )
    refresh_token: str = Field(
        description="JWT 리프레시 토큰",
        examples=["eyJhbGciOiJIUzI1NiIs..."],
    )
    token_type: str = Field(
        default="bearer",
        description="토큰 타입 (항상 bearer)",
        examples=["bearer"],
    )
    expires_in: int = Field(
        description="액세스 토큰 만료까지 남은 시간 (초)",
        examples=[3600],
    )


class TokenRefreshRequest(AutoFitBaseModel):
    """토큰 갱신 요청."""

    refresh_token: str = Field(
        description="갱신에 사용할 리프레시 토큰",
        examples=["eyJhbGciOiJIUzI1NiIs..."],
    )


class TokenRefreshResponse(AutoFitBaseModel):
    """토큰 갱신 응답."""

    access_token: str = Field(
        description="새로 발급된 JWT 액세스 토큰",
        examples=["eyJhbGciOiJIUzI1NiIs..."],
    )
    refresh_token: str = Field(
        description="새로 발급된 JWT 리프레시 토큰",
        examples=["eyJhbGciOiJIUzI1NiIs..."],
    )
    token_type: str = Field(
        default="bearer",
        description="토큰 타입 (항상 bearer)",
        examples=["bearer"],
    )
    expires_in: int = Field(
        description="액세스 토큰 만료까지 남은 시간 (초)",
        examples=[3600],
    )


class UserProfile(AutoFitBaseModel):
    """인증된 사용자 프로필."""

    id: UUID = Field(
        description="사용자 고유 식별자",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    email: str = Field(
        description="사용자 이메일 주소",
        examples=["admin@autofit.com"],
    )
    full_name: str = Field(
        description="사용자 이름",
        examples=["김관리자"],
    )
    role: Literal["admin", "store_manager", "viewer"] = Field(
        description=(
            "사용자 역할 (admin: 전체 관리자, store_manager: 매장 관리자, viewer: 조회 전용)"
        ),
    )
    store_id: UUID | None = Field(
        default=None,
        description="소속 매장 ID (매장 관리자인 경우)",
        examples=["550e8400-e29b-41d4-a716-446655440001"],
    )
    is_active: bool = Field(
        description="계정 활성 여부",
        examples=[True],
    )
    created_at: datetime = Field(
        description="계정 생성 시각",
        examples=["2026-01-15T09:00:00Z"],
    )
