"""JWT 토큰 및 비밀번호 보안 모듈.

python-jose와 passlib를 사용하여 인증 관련 보안 기능을 제공한다.
"""

from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt  # noqa: F401 – JWTError는 외부 모듈에서 재사용
from passlib.context import CryptContext

from app.config import settings

# bcrypt 해싱 컨텍스트
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
    """비밀번호를 bcrypt로 해싱한다.

    Args:
        password: 평문 비밀번호

    Returns:
        bcrypt 해시 문자열
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """평문 비밀번호와 해시를 비교 검증한다.

    Args:
        plain_password: 평문 비밀번호
        hashed_password: 저장된 해시

    Returns:
        일치 여부
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    subject: str,
    role: str,
    extra_claims: dict | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """JWT 액세스 토큰을 생성한다.

    Args:
        subject: 토큰 주체 (일반적으로 user_id)
        role: 사용자 역할
        extra_claims: 추가 클레임
        expires_delta: 만료 시간 (기본값: 설정의 jwt_access_expire_minutes)

    Returns:
        인코딩된 JWT 문자열
    """
    now = datetime.now(UTC)
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.jwt_access_expire_minutes)

    claims = {
        "sub": subject,
        "role": role,
        "type": "access",
        "exp": now + expires_delta,
        "iat": now,
    }
    if extra_claims:
        claims.update(extra_claims)

    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(
    subject: str,
    expires_delta: timedelta | None = None,
) -> str:
    """JWT 리프레시 토큰을 생성한다.

    Args:
        subject: 토큰 주체 (일반적으로 user_id)
        expires_delta: 만료 시간 (기본값: 설정의 jwt_refresh_expire_days)

    Returns:
        인코딩된 JWT 문자열
    """
    now = datetime.now(UTC)
    if expires_delta is None:
        expires_delta = timedelta(days=settings.jwt_refresh_expire_days)

    claims = {
        "sub": subject,
        "type": "refresh",
        "exp": now + expires_delta,
        "iat": now,
    }

    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_token(token: str) -> dict:
    """JWT 토큰을 검증하고 페이로드를 반환한다.

    Args:
        token: JWT 토큰 문자열

    Returns:
        디코딩된 페이로드 딕셔너리

    Raises:
        JWTError: 토큰이 유효하지 않거나 만료된 경우
    """
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
