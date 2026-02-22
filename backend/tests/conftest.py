"""테스트 공통 픽스처 모듈.

SAVEPOINT 기반 트랜잭션 롤백 격리, 테스트용 HTTP 클라이언트,
인증된 사용자 픽스처를 제공한다.
"""

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database import get_db
from app.main import app

# 테스트용 엔진 (동일 DB 사용, 트랜잭션 롤백으로 격리)
test_engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

TestSessionFactory = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(autouse=True)
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """SAVEPOINT 기반 트랜잭션 롤백 격리 세션을 제공한다.

    각 테스트는 독립된 트랜잭션 내에서 실행되며,
    테스트 종료 시 자동으로 롤백된다.
    """
    connection = await test_engine.connect()
    transaction = await connection.begin()

    session = AsyncSession(bind=connection, expire_on_commit=False)

    # 중첩 SAVEPOINT 설정
    nested = await connection.begin_nested()

    # SAVEPOINT가 해제되면 자동으로 새 SAVEPOINT 생성
    @pytest.fixture(autouse=True)
    async def _restart_savepoint():
        nonlocal nested
        if not nested.is_active:
            nested = await connection.begin_nested()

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
    async_client: AsyncClient,
    admin_token: str,
) -> AsyncClient:
    """Authorization 헤더가 설정된 인증된 클라이언트를 제공한다."""
    async_client.headers["Authorization"] = f"Bearer {admin_token}"
    return async_client
