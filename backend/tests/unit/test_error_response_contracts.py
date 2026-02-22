"""공통 에러 응답 계약 검증 테스트."""

import pytest

from app.core.exceptions import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)


@pytest.mark.asyncio
async def test_유효성_검증_실패는_표준_에러_형식으로_응답해야_한다(stateless_client) -> None:
    """유효성 검증 실패 시 ErrorResponse 형식을 유지해야 한다."""
    # 인증 불요 엔드포인트에 필수 필드 누락 요청 → 422
    response = await stateless_client.post("/api/v1/auth/login", json={})

    assert response.status_code == 422
    data = response.json()
    assert isinstance(data.get("detail"), str)
    assert data.get("error_code") == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_http_예외도_표준_에러_형식으로_응답해야_한다(stateless_client) -> None:
    """HTTPException도 ErrorResponse 형식으로 변환되어야 한다."""
    # 인증 없이 보호된 엔드포인트 접근 → 401
    response = await stateless_client.get("/api/v1/garments")

    assert response.status_code == 401
    data = response.json()
    assert isinstance(data.get("detail"), str)
    assert data.get("error_code") == "HTTP_401"


# --- 도메인 예외 클래스 단위 테스트 ---


class TestDomainExceptions:
    """도메인 예외 클래스의 기본 동작을 검증한다."""

    def test_app_error는_기본_500_상태코드를_가져야_한다(self) -> None:
        """AppError의 기본 상태 코드는 500이다."""
        error = AppError()
        assert error.status_code == 500
        assert error.error_code == "INTERNAL_ERROR"

    def test_not_found_error는_404_상태코드를_가져야_한다(self) -> None:
        """NotFoundError의 상태 코드는 404이다."""
        error = NotFoundError("의류를 찾을 수 없습니다.")
        assert error.status_code == 404
        assert error.error_code == "NOT_FOUND"
        assert error.detail == "의류를 찾을 수 없습니다."

    def test_conflict_error는_409_상태코드를_가져야_한다(self) -> None:
        """ConflictError의 상태 코드는 409이다."""
        error = ConflictError()
        assert error.status_code == 409
        assert error.error_code == "CONFLICT"

    def test_forbidden_error는_403_상태코드를_가져야_한다(self) -> None:
        """ForbiddenError의 상태 코드는 403이다."""
        error = ForbiddenError()
        assert error.status_code == 403
        assert error.error_code == "FORBIDDEN"

    def test_unauthorized_error는_401_상태코드를_가져야_한다(self) -> None:
        """UnauthorizedError의 상태 코드는 401이다."""
        error = UnauthorizedError()
        assert error.status_code == 401
        assert error.error_code == "UNAUTHORIZED"

    def test_커스텀_에러_코드를_지정할_수_있어야_한다(self) -> None:
        """error_code 파라미터로 커스텀 에러 코드를 지정할 수 있다."""
        error = NotFoundError("세션을 찾을 수 없습니다.", error_code="SESSION_NOT_FOUND")
        assert error.error_code == "SESSION_NOT_FOUND"
        assert error.detail == "세션을 찾을 수 없습니다."

    def test_도메인_예외는_app_error를_상속해야_한다(self) -> None:
        """모든 도메인 예외는 AppError의 하위 클래스이다."""
        assert issubclass(NotFoundError, AppError)
        assert issubclass(ConflictError, AppError)
        assert issubclass(ForbiddenError, AppError)
        assert issubclass(UnauthorizedError, AppError)
