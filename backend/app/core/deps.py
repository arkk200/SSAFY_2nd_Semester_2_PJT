"""인증 의존성 주입 모듈.

FastAPI Depends를 통해 현재 사용자 확인 및 역할 기반 접근 제어를 제공한다.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_token
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Bearer 토큰에서 사용자를 추출하고 검증한다.

    Args:
        token: OAuth2 Bearer 토큰
        db: 비동기 DB 세션

    Returns:
        인증된 활성 사용자

    Raises:
        HTTPException: 토큰 무효, 사용자 미존재, 비활성 계정
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="인증 정보가 유효하지 않습니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = verify_token(token)
        user_id: str | None = payload.get("sub")
        token_type: str | None = payload.get("type")
        if user_id is None:
            raise credentials_exception
        if token_type != "access":
            raise credentials_exception
    except JWTError:
        raise credentials_exception from None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="비활성화된 계정입니다.",
        )

    return user


def require_role(*allowed_roles: str):
    """허용된 역할만 접근 가능한 의존성 팩토리.

    Args:
        *allowed_roles: 허용할 역할 목록 (예: "admin", "store_manager")

    Returns:
        FastAPI 의존성 함수

    사용 예시::

        @router.post("/garments")
        async def create_garment(
            user: Annotated[User, Depends(require_role("admin", "store_manager"))],
        ):
            ...
    """

    async def role_checker(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        """현재 사용자의 역할을 검증한다."""
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"권한이 부족합니다. 필요한 역할: {', '.join(allowed_roles)}",
            )
        return current_user

    return role_checker
