"""Alembic 비동기 환경 설정.

asyncpg 드라이버를 사용하여 마이그레이션을 수행한다.
모든 ORM 모델은 app.models에서 자동 로드된다.
sqlalchemy.url은 app.config.settings에서 동적으로 주입된다.
"""

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.config import settings
from app.database import Base

# Alembic Config 객체
config = context.config

# 로깅 설정
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 모든 모델 로드 — Alembic autogenerate가 테이블을 감지할 수 있도록 import 필수
from app.models import *  # noqa: F401, F403, E402

# autogenerate 대상 메타데이터
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """오프라인 모드에서 마이그레이션을 실행한다.

    DB 연결 없이 SQL 스크립트만 생성한다.
    CI/CD 환경이나 리뷰용 SQL 생성 시 사용한다.
    """
    url = settings.database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """동기 컨텍스트에서 실제 마이그레이션 로직을 실행한다.

    비동기 엔진의 run_sync 콜백으로 호출된다.
    """
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """비동기 엔진을 사용하여 마이그레이션을 실행한다.

    settings에서 database_url을 주입하여 alembic.ini의 빈 URL을 덮어쓴다.
    """
    configuration = config.get_section(config.config_ini_section, {})
    # pydantic-settings에서 로드한 DB URL을 동적으로 주입
    configuration["sqlalchemy.url"] = settings.database_url
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """온라인 모드에서 마이그레이션을 실행한다.

    비동기 이벤트 루프를 생성하여 run_async_migrations를 실행한다.
    """
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
