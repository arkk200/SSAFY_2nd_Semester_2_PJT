"""인증 API 라우터.

Phase 2에서 실제 로직 구현 예정.
로그인 및 토큰 갱신 엔드포인트를 제공한다.
"""

from fastapi import APIRouter, HTTPException, status

from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    TokenRefreshRequest,
    TokenRefreshResponse,
)

router = APIRouter(prefix="/auth", tags=["인증"])


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
async def login(request: LoginRequest) -> LoginResponse:
    """로그인하여 JWT 토큰을 발급받는다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="로그인 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post("/refresh", response_model=TokenRefreshResponse)
async def refresh_token(request: TokenRefreshRequest) -> TokenRefreshResponse:
    """리프레시 토큰으로 새 액세스 토큰을 발급받는다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="토큰 갱신 API는 Phase 2에서 구현 예정입니다.",
    )
