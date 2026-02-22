"""피팅 세션 및 이벤트 Pydantic 스키마.

DTO 명세서 v1.1 §4~5 기준.
FittingSession, FittingEvent의 요청/응답 DTO와 신체 측정값, 핏 점수 DTO를 정의한다.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import AutoFitBaseModel

SizeLabel = Literal["XS", "S", "M", "L", "XL", "XXL"]
FitClass = Literal["tight", "slim", "regular", "relaxed", "oversized"]


class FitScoresDTO(AutoFitBaseModel):
    """부위별 핏 점수."""

    chest: float = Field(ge=0, le=1)
    shoulder: float = Field(ge=0, le=1)
    waist: float = Field(ge=0, le=1)
    sleeve: float = Field(ge=0, le=1)


class BodyMeasurementsDTO(AutoFitBaseModel):
    """신체 측정값."""

    height_cm: float = Field(gt=0)
    shoulder_cm: float = Field(gt=0)
    chest_cm: float = Field(gt=0)
    waist_cm: float = Field(gt=0)
    hip_cm: float = Field(gt=0)
    sleeve_cm: float = Field(gt=0)
    inseam_cm: float | None = Field(default=None, gt=0)
    torso_cm: float | None = Field(default=None, gt=0)


# --- 세션 DTO ---


class SessionStartRequest(AutoFitBaseModel):
    """피팅 세션 시작 요청."""

    store_id: UUID
    device_id: UUID


class SessionStartResponse(AutoFitBaseModel):
    """피팅 세션 시작 응답."""

    id: UUID
    store_id: UUID
    device_id: UUID
    started_at: datetime
    ended_at: datetime | None = None
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0


class SessionCloseRequest(AutoFitBaseModel):
    """피팅 세션 종료 요청."""

    avg_fps: Decimal | None = Field(default=None, gt=0)
    p95_latency_ms: Decimal | None = Field(default=None, gt=0)
    error_count: int | None = Field(default=None, ge=0)


class SessionCloseResponse(AutoFitBaseModel):
    """피팅 세션 종료 응답."""

    id: UUID
    started_at: datetime
    ended_at: datetime
    duration_seconds: int
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    event_count: int = Field(ge=0)


class SessionSummary(AutoFitBaseModel):
    """세션 목록 조회 요약."""

    id: UUID
    store_id: UUID
    store_name: str
    device_id: UUID
    device_code: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int | None = None
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    event_count: int = Field(ge=0)


class SessionDetailResponse(AutoFitBaseModel):
    """세션 상세 응답."""

    id: UUID
    store_id: UUID
    store_name: str
    device_id: UUID
    device_code: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int | None = None
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    events: list[FittingEventDTO] = Field(default_factory=list)


# --- 이벤트 DTO ---


class FittingEventCreateRequest(AutoFitBaseModel):
    """피팅 이벤트 생성 요청."""

    session_id: UUID
    garment_id: UUID
    selected_size: SizeLabel
    fit_class: FitClass
    fit_scores: FitScoresDTO
    body_measurements: BodyMeasurementsDTO | None = None
    confidence: float = Field(ge=0, le=1)
    recommendation: SizeLabel | None = None


class FittingEventBatchRequest(AutoFitBaseModel):
    """피팅 이벤트 일괄 생성 요청 (최대 50개)."""

    events: list[FittingEventCreateRequest] = Field(min_length=1, max_length=50)


class FittingEventDTO(AutoFitBaseModel):
    """피팅 이벤트 응답."""

    id: UUID
    session_id: UUID
    garment_id: UUID
    garment_name: str | None = None
    garment_sku: str | None = None
    garment_brand: str | None = None
    selected_size: SizeLabel
    fit_class: FitClass
    fit_scores: FitScoresDTO
    body_measurements: BodyMeasurementsDTO | None = None
    confidence: float
    recommendation: SizeLabel | None = None
    timestamp: datetime


class FittingEventBatchResultItem(AutoFitBaseModel):
    """배치 이벤트 개별 결과."""

    id: UUID
    status: Literal["created", "failed"]


class FittingEventBatchResponse(AutoFitBaseModel):
    """피팅 이벤트 배치 생성 응답."""

    created_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    events: list[FittingEventBatchResultItem]
