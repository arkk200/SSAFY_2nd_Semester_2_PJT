"""FastAPI 애플리케이션 팩토리 모듈.

앱 인스턴스 생성, 라우터 등록, 미들웨어/예외 핸들러 설정을 담당한다.
"""

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.auth import router as auth_router
from app.api.v1.fitting import router as fitting_router
from app.api.v1.garments import router as garments_router
from app.api.v1.health import router as health_router
from app.api.v1.stores import router as stores_router
from app.config import settings
from app.core.cache import close_redis
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.middleware import register_middleware
from app.database import async_session_factory
from app.workers.event_consumer import EventConsumer

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """앱 수명주기 이벤트를 관리한다.

    시작 시 로깅 초기화 및 이벤트 소비자 기동,
    종료 시 이벤트 소비자 정지 및 Redis 연결 정리를 수행한다.
    """
    # 시작 시
    setup_logging()
    logger.info("애플리케이션이 시작되었습니다.")

    # 이벤트 소비자 시작
    consumer = EventConsumer(
        redis_url=settings.redis_url,
        session_factory=async_session_factory,
    )
    consumer_task = asyncio.create_task(consumer.start())

    yield

    # 종료 시 (리소스 정리)
    logger.info("애플리케이션 종료 절차를 시작합니다.")
    await consumer.stop()
    consumer_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await consumer_task
    await close_redis()
    logger.info("애플리케이션이 정상 종료되었습니다.")


def create_app() -> FastAPI:
    """FastAPI 앱 인스턴스를 생성한다.

    Returns:
        설정된 FastAPI 앱
    """
    # OpenAPI 태그 메타데이터 정의
    openapi_tags: list[dict[str, str]] = [
        {
            "name": "시스템",
            "description": "헬스체크 및 서버 상태 확인 엔드포인트",
        },
        {
            "name": "인증",
            "description": "JWT 기반 로그인, 토큰 갱신, 사용자 프로필 조회",
        },
        {
            "name": "의류",
            "description": "의류(Garment) CRUD — SKU, 사이즈, 재질 물성 관리",
        },
        {
            "name": "피팅",
            "description": "실시간 피팅 세션 및 피팅 이벤트 기록 관리",
        },
        {
            "name": "매장",
            "description": "매장(Store) 및 미러 디바이스 등록·조회·관리",
        },
    ]

    app = FastAPI(
        title="AutoFit API",
        description=(
            "## 실시간 가상피팅 서비스 백엔드 API\n\n"
            "AutoFit은 미러 디스플레이 앞에 선 사용자에게 실시간 가상 피팅 경험을 제공합니다.\n\n"
            "### 주요 기능\n"
            "- **의류 관리**: SKU·사이즈·재질 물성 등록 및 조회\n"
            "- **피팅 세션**: 매장 디바이스에서 실시간 피팅 세션 시작·종료·이벤트 기록\n"
            "- **매장·디바이스 관리**: 매장 등록, 미러 디바이스 상태 모니터링\n"
            "- **대시보드 인증**: JWT 토큰 기반 관리자 인증\n\n"
            "### 인증 방식\n"
            "대부분의 엔드포인트는 **Bearer JWT** 인증이 필요합니다. "
            "`/api/v1/auth/login`으로 토큰을 발급받은 뒤 "
            "`Authorization: Bearer <token>` 헤더를 포함해 주세요."
        ),
        version="0.1.0",
        openapi_tags=openapi_tags,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        contact={
            "name": "AutoFit 개발팀",
            "url": "https://github.com/autofit",
            "email": "dev@autofit.com",
        },
        license_info={
            "name": "MIT License",
            "url": "https://opensource.org/licenses/MIT",
        },
        lifespan=lifespan,
    )

    # 예외 핸들러 등록
    register_exception_handlers(app)

    # 미들웨어 등록 (CORS + 요청 로깅/메트릭)
    register_middleware(app)

    # API v1 라우터 등록
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(garments_router, prefix="/api/v1")
    app.include_router(fitting_router, prefix="/api/v1")
    app.include_router(stores_router, prefix="/api/v1")

    return app


app = create_app()
