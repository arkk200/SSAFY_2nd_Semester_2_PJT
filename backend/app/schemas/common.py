"""공통 Pydantic 스키마.

페이지네이션, 에러 응답, 기본 모델 설정 등 전역 공통 스키마를 정의한다.
"""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class AutoFitBaseModel(BaseModel):
    """프로젝트 전체 Pydantic 기본 모델."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
        use_enum_values=True,
        extra="forbid",
    )


class PaginationParams(AutoFitBaseModel):
    """페이지네이션 쿼리 파라미터."""

    offset: int = Field(default=0, ge=0, description="건너뛸 항목 수")
    limit: int = Field(default=20, ge=1, le=100, description="조회할 항목 수")


class PaginatedResponse(AutoFitBaseModel, Generic[T]):
    """페이지네이션 응답 래퍼."""

    items: list[T]
    total: int = Field(ge=0, description="전체 항목 수")
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    has_next: bool


class ErrorResponse(AutoFitBaseModel):
    """공통 에러 응답."""

    detail: str
    error_code: str | None = None
    field: str | None = None
