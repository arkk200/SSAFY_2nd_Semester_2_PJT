"""인증 서비스 모듈.

로그인 인증, JWT 토큰 발급/갱신 비즈니스 로직을 담당한다.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.logging import get_logger
from app.core.metrics import record_auth_attempt
from app.core.security import (
    create_access_token,
    create_refresh_token,
    verify_password,
    verify_token,
)
from app.models.user import User

logger = get_logger(__name__)


class AuthService:
    """인증 관련 비즈니스 로직을 처리한다."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def authenticate(self, email: str, password: str) -> User:
        """이메일과 비밀번호로 사용자를 인증한다.

        Args:
            email: 사용자 이메일
            password: 평문 비밀번호

        Returns:
            인증된 User 엔티티

        Raises:
            ValueError: 인증 실패 시 (이메일 미존재, 비밀번호 불일치, 비활성 계정)
        """
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        user = result.scalar_one_or_none()

        if user is None:
            record_auth_attempt("failed")
            logger.warning("로그인 실패: 이메일이 존재하지 않습니다.", email=email.lower())
            raise ValueError("이메일 또는 비밀번호가 올바르지 않습니다.")

        if not verify_password(password, user.password_hash):
            record_auth_attempt("failed")
            logger.warning("로그인 실패: 비밀번호가 일치하지 않습니다.", email=email.lower())
            raise ValueError("이메일 또는 비밀번호가 올바르지 않습니다.")

        if not user.is_active:
            record_auth_attempt("failed")
            logger.warning("로그인 실패: 비활성 계정입니다.", user_id=str(user.id))
            raise ValueError("비활성화된 계정입니다.")

        record_auth_attempt("success")
        logger.info("로그인 성공", user_id=str(user.id), role=user.role)
        return user

    def create_tokens(self, user: User) -> dict:
        """사용자에 대한 JWT 토큰 쌍을 생성한다.

        Args:
            user: 인증된 사용자 엔티티

        Returns:
            access_token, refresh_token, token_type, expires_in 포함 딕셔너리
        """
        access_token = create_access_token(
            subject=str(user.id),
            role=user.role,
        )
        refresh_token = create_refresh_token(subject=str(user.id))

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.jwt_access_expire_minutes * 60,
        }

    async def refresh_tokens(self, refresh_token_str: str) -> dict:
        """리프레시 토큰으로 새 토큰 쌍을 발급한다.

        Args:
            refresh_token_str: 기존 리프레시 토큰

        Returns:
            새 access_token, refresh_token, token_type, expires_in 포함 딕셔너리

        Raises:
            ValueError: 토큰 무효, 타입 불일치, 사용자 미존재/비활성
        """
        from jose import JWTError

        try:
            payload = verify_token(refresh_token_str)
        except JWTError:
            record_auth_attempt("refresh_failed")
            logger.warning("토큰 갱신 실패: 리프레시 토큰 검증에 실패했습니다.")
            raise ValueError("유효하지 않거나 만료된 리프레시 토큰입니다.") from None

        if payload.get("type") != "refresh":
            record_auth_attempt("refresh_failed")
            raise ValueError("리프레시 토큰이 아닙니다.")

        user_id = payload.get("sub")
        if user_id is None:
            record_auth_attempt("refresh_failed")
            raise ValueError("토큰에 사용자 정보가 없습니다.")

        try:
            user_uuid = UUID(str(user_id))
        except (TypeError, ValueError):
            record_auth_attempt("refresh_failed")
            raise ValueError("토큰의 사용자 식별자가 올바르지 않습니다.") from None

        result = await self.db.execute(select(User).where(User.id == user_uuid))
        user = result.scalar_one_or_none()

        if user is None:
            record_auth_attempt("refresh_failed")
            raise ValueError("사용자를 찾을 수 없습니다.")

        if not user.is_active:
            record_auth_attempt("refresh_failed")
            raise ValueError("비활성화된 계정입니다.")

        record_auth_attempt("refresh_success")
        logger.info("토큰 갱신 성공", user_id=str(user.id), role=user.role)
        return self.create_tokens(user)
