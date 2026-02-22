"""도메인 예외 클래스 및 글로벌 예외 핸들러 등록 모듈.

모든 에러 응답을 ErrorResponse 스키마로 통일한다.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger
from app.schemas.common import ErrorResponse

logger = get_logger(__name__)


# --- 도메인 예외 클래스 ---


class AppError(Exception):
    """애플리케이션 기본 예외.

    모든 도메인 예외는 이 클래스를 상속한다.
    """

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    detail: str = "서버 내부 오류가 발생했습니다."

    def __init__(self, detail: str | None = None, *, error_code: str | None = None) -> None:
        self.detail = detail or self.__class__.detail
        if error_code:
            self.error_code = error_code
        super().__init__(self.detail)


class NotFoundError(AppError):
    """리소스를 찾을 수 없을 때 발생한다 (404)."""

    status_code = 404
    error_code = "NOT_FOUND"
    detail = "요청한 리소스를 찾을 수 없습니다."


class ConflictError(AppError):
    """리소스 충돌 시 발생한다 (409)."""

    status_code = 409
    error_code = "CONFLICT"
    detail = "요청이 현재 리소스 상태와 충돌합니다."


class ForbiddenError(AppError):
    """권한이 부족할 때 발생한다 (403)."""

    status_code = 403
    error_code = "FORBIDDEN"
    detail = "이 작업에 대한 권한이 부족합니다."


class UnauthorizedError(AppError):
    """인증이 필요하거나 실패했을 때 발생한다 (401)."""

    status_code = 401
    error_code = "UNAUTHORIZED"
    detail = "인증 정보가 유효하지 않습니다."


# --- 핸들러 등록 ---


def register_exception_handlers(app: FastAPI) -> None:
    """앱에 글로벌 예외 핸들러를 등록한다.

    Args:
        app: FastAPI 앱 인스턴스
    """

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """유효성 검증 예외를 공통 에러 응답 형식으로 변환한다.

        모든 필드별 오류를 수집하여 클라이언트에 전달한다.
        """
        errors = exc.errors() or []

        # 필드별 상세 오류 목록 구성
        field_errors = []
        for error in errors:
            location = [
                str(part) for part in error.get("loc", []) if part not in {"body", "query", "path"}
            ]
            field_errors.append(
                {
                    "field": ".".join(location) if location else None,
                    "message": error.get("msg", "유효하지 않은 값입니다."),
                    "type": error.get("type", "value_error"),
                }
            )

        # 첫 번째 에러를 대표 메시지로 사용
        first_error = errors[0] if errors else {}
        first_location = [
            str(part)
            for part in first_error.get("loc", [])
            if part not in {"body", "query", "path"}
        ]
        detail = first_error.get("msg", "요청 데이터 검증에 실패했습니다.")

        payload = ErrorResponse(
            detail=detail,
            error_code="VALIDATION_ERROR",
            field=".".join(first_location) if first_location else None,
        )
        content = payload.model_dump(exclude_none=True)
        content["errors"] = field_errors
        return JSONResponse(status_code=422, content=content)

    @app.exception_handler(AppError)
    async def app_error_handler(
        _request: Request,
        exc: AppError,
    ) -> JSONResponse:
        """도메인 예외를 공통 에러 응답 형식으로 변환한다."""
        payload = ErrorResponse(
            detail=exc.detail,
            error_code=exc.error_code,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(exclude_none=True),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        """HTTP 예외를 공통 에러 응답 형식으로 변환한다."""
        detail = exc.detail if isinstance(exc.detail, str) else "요청 처리 중 오류가 발생했습니다."
        payload = ErrorResponse(
            detail=detail,
            error_code=f"HTTP_{exc.status_code}",
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(exclude_none=True),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """처리되지 않은 예외를 500 에러로 변환한다.

        프로덕션 환경에서는 상세 에러 정보를 숨긴다.
        """
        logger.exception(
            "처리되지 않은 예외가 발생했습니다.",
            method=request.method,
            path=request.url.path,
            error_type=type(exc).__name__,
        )
        payload = ErrorResponse(
            detail="서버 내부 오류가 발생했습니다.",
            error_code="INTERNAL_ERROR",
        )
        return JSONResponse(
            status_code=500,
            content=payload.model_dump(exclude_none=True),
        )
