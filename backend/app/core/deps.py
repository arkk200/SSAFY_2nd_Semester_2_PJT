"""인증 의존성 주입 모듈.

FastAPI Depends를 통해 현재 사용자 확인 및 역할 기반 접근 제어를 제공한다.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.exc import DataError, StatementError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.security import verify_token
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
logger = get_logger(__name__)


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
        logger.warning("JWT 토큰 검증에 실패했습니다.")
        raise credentials_exception from None

    try:
        user_uuid = UUID(str(user_id))
    except (TypeError, ValueError):
        logger.warning("토큰 sub 클레임이 UUID 형식이 아닙니다.", sub=str(user_id))
        raise credentials_exception from None

    try:
        result = await db.execute(select(User).where(User.id == user_uuid))
    except (DataError, StatementError):
        logger.warning("토큰 사용자 조회 중 DB 예외가 발생했습니다.")
        raise credentials_exception from None

    user = result.scalar_one_or_none()

    if user is None:
        logger.warning("토큰 사용자에 해당하는 계정을 찾을 수 없습니다.", user_id=str(user_id))
        raise credentials_exception

    if not user.is_active:
        logger.warning("비활성 계정의 인증 시도가 감지되었습니다.", user_id=str(user.id))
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
            logger.warning(
                "역할 기반 접근 제어에서 권한 부족 요청이 차단되었습니다.",
                user_id=str(current_user.id),
                user_role=current_user.role,
                allowed_roles=list(allowed_roles),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"권한이 부족합니다. 필요한 역할: {', '.join(allowed_roles)}",
            )
        return current_user

    return role_checker


def enforce_store_access(current_user: User, store_id: UUID) -> None:
    """현재 사용자의 매장 접근 권한을 검증한다.

    admin 역할은 모든 매장에 접근 가능하다.
    store_manager는 자신의 매장에만 접근 가능하다.
    viewer는 store_id가 NULL이면 전체 조회 권한을 가진다.
    """
    if current_user.role == "admin":
        return

    if current_user.store_id is None:
        if current_user.role == "viewer":
            return

        logger.warning(
            "매장이 할당되지 않은 사용자의 접근 시도가 차단되었습니다.",
            user_id=str(current_user.id),
            user_role=current_user.role,
            target_store_id=str(store_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="매장이 할당되지 않아 접근할 수 없습니다. 관리자에게 문의하세요.",
        )

    if current_user.store_id != store_id:
        logger.warning(
            "다른 매장 데이터 접근이 차단되었습니다.",
            user_id=str(current_user.id),
            user_role=current_user.role,
            user_store_id=str(current_user.store_id),
            target_store_id=str(store_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="자신의 매장 데이터에만 접근할 수 있습니다.",
        )


def resolve_store_scope_filter(current_user: User, requested_store_id: UUID | None) -> UUID | None:
    """요청 사용자 권한에 맞는 매장 필터를 계산한다.

    admin은 모든 매장을 필터링할 수 있다.
    store_manager는 자신의 매장으로만 필터링된다.
    viewer는 store_id가 NULL이면 전체/요청 매장 필터를 그대로 사용한다.
    """
    if current_user.role == "admin":
        return requested_store_id

    if current_user.store_id is None:
        if current_user.role == "viewer":
            return requested_store_id

        logger.warning(
            "매장이 할당되지 않은 사용자의 목록 조회가 차단되었습니다.",
            user_id=str(current_user.id),
            user_role=current_user.role,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="매장이 할당되지 않아 접근할 수 없습니다. 관리자에게 문의하세요.",
        )

    if requested_store_id is None:
        return current_user.store_id

    if requested_store_id != current_user.store_id:
        logger.warning(
            "허용되지 않은 매장 필터 요청이 차단되었습니다.",
            user_id=str(current_user.id),
            user_store_id=str(current_user.store_id),
            requested_store_id=str(requested_store_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="자신의 매장 데이터에만 접근할 수 있습니다.",
        )

    return requested_store_id
