"""테스트 공통 픽스처 모듈.

SAVEPOINT 기반 트랜잭션 롤백 격리, 테스트용 HTTP 클라이언트,
인증된 사용자 픽스처를 제공한다.
"""

import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database import get_db
from app.main import app

# 테스트 전용 엔진
test_engine = create_async_engine(
    settings.test_database_url,
    echo=False,
    pool_pre_ping=True,
)

TestSessionFactory = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def _is_database_unavailable_error(exc: BaseException) -> bool:
    """DB 미기동/연결 불가 계열 예외인지 판별한다."""
    message = str(exc).lower()
    patterns = (
        "connect call failed",
        "connection refused",
        "could not connect to server",
        "name or service not known",
        "temporary failure in name resolution",
        "timeout",
    )
    return any(pattern in message for pattern in patterns)


def _is_strict_db_test_mode_enabled() -> bool:
    """DB 미연결 시 테스트를 실패 처리할지 여부를 반환한다."""
    raw_value = os.getenv("STRICT_DB_TESTS", "").strip().lower()
    return raw_value in {"1", "true", "yes", "on"}


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """SAVEPOINT 기반 트랜잭션 롤백 격리 세션을 제공한다.

    각 테스트는 독립된 트랜잭션 내에서 실행되며,
    테스트 종료 시 자동으로 롤백된다.
    """
    try:
        connection = await test_engine.connect()
    except OperationalError as exc:
        if _is_database_unavailable_error(exc):
            if _is_strict_db_test_mode_enabled():
                pytest.fail(
                    "테스트 DB에 연결할 수 없습니다. "
                    "STRICT_DB_TESTS=1 설정으로 인해 테스트를 실패 처리합니다."
                )
            pytest.skip("테스트 DB에 연결할 수 없어 DB 의존 테스트를 건너뜁니다.")
        raise
    except OSError as exc:
        if _is_database_unavailable_error(exc):
            if _is_strict_db_test_mode_enabled():
                pytest.fail(
                    "테스트 DB에 연결할 수 없습니다. "
                    "STRICT_DB_TESTS=1 설정으로 인해 테스트를 실패 처리합니다."
                )
            pytest.skip("테스트 DB에 연결할 수 없어 DB 의존 테스트를 건너뜁니다.")
        raise

    transaction = await connection.begin()
    session = TestSessionFactory(bind=connection)

    # 첫 SAVEPOINT 생성
    await session.begin_nested()

    # SAVEPOINT가 종료되면 새 SAVEPOINT를 자동 생성
    @event.listens_for(session.sync_session, "after_transaction_end")
    def _restart_savepoint(sync_session, transaction_obj):
        parent = getattr(transaction_obj, "parent", None) or getattr(
            transaction_obj, "_parent", None
        )
        if transaction_obj.nested and (parent is None or not parent.nested):
            sync_session.begin_nested()

    # FastAPI의 get_db 의존성을 테스트 세션으로 교체
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield session

    app.dependency_overrides[get_db] = override_get_db

    yield session

    # 정리: 롤백 후 연결 해제
    await session.close()
    if transaction.is_active:
        await transaction.rollback()
    await connection.close()

    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """테스트용 비동기 HTTP 클라이언트를 제공한다.

    FastAPI 앱에 대해 실제 HTTP 요청 없이 ASGI 수준에서 테스트한다.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def db_async_client(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    """DB 세션 오버라이드가 보장된 HTTP 클라이언트를 제공한다."""
    del db_session
    yield async_client


@pytest.fixture
async def stateless_client() -> AsyncGenerator[AsyncClient, None]:
    """DB 오버라이드 없이 사용할 수 있는 HTTP 클라이언트를 제공한다."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def admin_user(db_session: AsyncSession):
    """테스트용 관리자 User 레코드를 생성한다."""
    from app.core.security import get_password_hash
    from app.models.user import User

    user = User(
        email="admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="테스트 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
def admin_token(admin_user) -> str:
    """관리자 JWT 액세스 토큰을 생성한다."""
    from app.core.security import create_access_token

    return create_access_token(subject=str(admin_user.id), role="admin")


@pytest.fixture
async def auth_client(
    db_async_client: AsyncClient,
    admin_token: str,
) -> AsyncClient:
    """Authorization 헤더가 설정된 인증된 클라이언트를 제공한다."""
    db_async_client.headers["Authorization"] = f"Bearer {admin_token}"
    return db_async_client
