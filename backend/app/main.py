"""FastAPI 애플리케이션 팩토리 모듈.

앱 인스턴스 생성, 라우터 등록, 미들웨어 설정을 담당한다.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.fitting import router as fitting_router
from app.api.v1.garments import router as garments_router
from app.api.v1.health import router as health_router
from app.api.v1.stores import router as stores_router
from app.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """앱 수명주기 이벤트를 관리한다.

    시작 시 로깅 초기화, 종료 시 리소스 정리를 수행한다.
    """
    # 시작 시
    setup_logging()
    yield
    # 종료 시 (리소스 정리)


def create_app() -> FastAPI:
    """FastAPI 앱 인스턴스를 생성한다.

    Returns:
        설정된 FastAPI 앱
    """
    app = FastAPI(
        title="AutoFit API",
        description="실시간 가상피팅 서비스 백엔드 API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS 미들웨어 설정 (프론트엔드 개발 서버 허용)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],  # 프론트엔드 개발 서버
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API v1 라우터 등록
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(garments_router, prefix="/api/v1")
    app.include_router(fitting_router, prefix="/api/v1")
    app.include_router(stores_router, prefix="/api/v1")

    return app


app = create_app()
