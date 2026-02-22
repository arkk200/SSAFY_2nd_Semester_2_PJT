"""SQLAlchemy 비동기 데이터베이스 엔진 및 세션 관리 모듈.

AsyncSession을 통해 비동기 DB 작업을 수행한다.
FastAPI의 Depends를 통해 요청별 세션을 주입받는다.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# 비동기 엔진 생성
engine = create_async_engine(
    settings.database_url,
    echo=settings.app_debug,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# 세션 팩토리
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """모든 ORM 모델의 기반 클래스."""

    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI Depends용 비동기 DB 세션 제너레이터.

    요청 처리 완료 후 자동으로 세션을 닫는다.
    트랜잭션 커밋은 서비스 레이어에서 명시적으로 수행한다.
    """
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()
