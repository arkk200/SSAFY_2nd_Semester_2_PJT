"""HTTP 미들웨어 모듈.

요청 로깅, CORS 설정, 성능 계측 미들웨어를 제공한다.
"""

from __future__ import annotations

from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.logging import get_logger
from app.core.metrics import record_http_request

logger = get_logger(__name__)

# 로깅에서 제외할 경로 (헬스체크 등 고빈도 경로)
_SKIP_LOG_PATHS = {
    "/api/v1/health",
    "/api/v1/metrics",
    "/api/docs",
    "/api/redoc",
    "/api/openapi.json",
}

# 메트릭 계측에서 제외할 경로 (셀프 스크레이프 노이즈 방지)
_SKIP_METRIC_PATHS = {
    "/api/v1/metrics",
}

_UNMATCHED_PATH_LABEL = "__unmatched__"


def register_middleware(app: FastAPI) -> None:
    """앱에 미들웨어를 등록한다.

    등록 순서 (LIFO 스택이므로 마지막 등록이 가장 먼저 실행):
    1. CORS 미들웨어 (최외곽)
    2. 요청 로깅 + 메트릭 계측 미들웨어

    Args:
        app: FastAPI 앱 인스턴스
    """

    # 요청 로깅 + 메트릭 계측 미들웨어
    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):  # noqa: ANN001
        """모든 HTTP 요청에 대해 구조화된 로그와 메트릭을 기록한다."""
        started_at = perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duration = perf_counter() - started_at
            path = _extract_route_path(request)
            if path not in _SKIP_METRIC_PATHS:
                record_http_request(
                    method=request.method,
                    path=path,
                    status_code=500,
                    duration_seconds=duration,
                )
            logger.exception(
                "요청 처리 중 예외가 발생했습니다.",
                method=request.method,
                path=path,
            )
            raise

        duration = perf_counter() - started_at
        path = _extract_route_path(request)

        # 메트릭 기록
        if path not in _SKIP_METRIC_PATHS:
            record_http_request(
                method=request.method,
                path=path,
                status_code=response.status_code,
                duration_seconds=duration,
            )

        # 구조화된 요청 로그 (헬스체크 등 제외)
        if path not in _SKIP_LOG_PATHS:
            latency_ms = round(duration * 1000, 1)
            logger.info(
                "HTTP 요청 처리 완료",
                method=request.method,
                path=path,
                status=response.status_code,
                latency_ms=latency_ms,
            )

        return response

    # CORS 미들웨어 설정
    allowed_origins = _resolve_cors_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def _extract_route_path(request: Request) -> str:
    """요청에서 라우트 경로 템플릿을 추출한다.

    매칭된 라우트가 있으면 템플릿 경로 (예: /api/v1/garments/{sku})를 반환하고,
    없으면 고정 라벨(`__unmatched__`)을 반환한다.
    """
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if isinstance(route_path, str) and route_path:
        return route_path
    return _UNMATCHED_PATH_LABEL


def _resolve_cors_origins() -> list[str]:
    """환경에 따른 CORS 허용 오리진 목록을 반환한다.

    개발 환경에서는 프론트엔드 개발 서버를 허용하고,
    프로덕션 환경에서는 설정된 오리진만 허용한다.
    """
    normalized_env = settings.app_env.strip().lower()
    if normalized_env in ("production", "prod"):
        # 프로덕션: 환경 변수에서 허용 오리진 목록 로드
        if hasattr(settings, "cors_allowed_origins") and settings.cors_allowed_origins:
            return settings.cors_allowed_origins
        return []

    # 개발: 프론트엔드 개발 서버 허용
    return [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
