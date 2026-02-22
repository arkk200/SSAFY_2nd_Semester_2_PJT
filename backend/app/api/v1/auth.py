"""인증 API 라우터.

로그인, 토큰 갱신, 현재 사용자 프로필 조회 엔드포인트를 제공한다.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    TokenRefreshRequest,
    TokenRefreshResponse,
    UserProfile,
)
from app.schemas.common import ErrorResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["인증"])


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="로그인",
    description="이메일/비밀번호로 로그인하여 JWT 토큰을 발급받는다.",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "인증 실패 — 이메일 또는 비밀번호가 올바르지 않음",
        },
        422: {"model": ErrorResponse, "description": "유효성 검증 실패"},
    },
)
async def login(
    request: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LoginResponse:
    """로그인하여 JWT 토큰을 발급받는다."""
    service = AuthService(db)
    try:
        user = await service.authenticate(request.email, request.password)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    tokens = service.create_tokens(user)
    return LoginResponse(**tokens)


@router.post(
    "/refresh",
    response_model=TokenRefreshResponse,
    summary="토큰 갱신",
    description="리프레시 토큰으로 새 액세스 토큰과 리프레시 토큰을 발급받는다.",
    responses={
        401: {"model": ErrorResponse, "description": "리프레시 토큰이 유효하지 않거나 만료됨"},
    },
)
async def refresh_token(
    request: TokenRefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenRefreshResponse:
    """리프레시 토큰으로 새 액세스 토큰을 발급받는다."""
    service = AuthService(db)
    try:
        tokens = await service.refresh_tokens(request.refresh_token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return TokenRefreshResponse(**tokens)


@router.get(
    "/me",
    response_model=UserProfile,
    summary="내 프로필 조회",
    description="현재 인증된 사용자의 프로필 정보를 조회한다.",
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요 — 유효한 액세스 토큰이 없음"},
    },
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfile:
    """현재 인증된 사용자의 프로필을 조회한다."""
    return UserProfile.model_validate(current_user)
