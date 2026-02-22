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

    chest: float = Field(ge=0, le=1, description="가슴 핏 점수 (0~1)", examples=[0.85])
    shoulder: float = Field(ge=0, le=1, description="어깨 핏 점수 (0~1)", examples=[0.92])
    waist: float = Field(ge=0, le=1, description="허리 핏 점수 (0~1)", examples=[0.78])
    sleeve: float = Field(ge=0, le=1, description="소매 핏 점수 (0~1)", examples=[0.88])


class BodyMeasurementsDTO(AutoFitBaseModel):
    """신체 측정값."""

    height_cm: float = Field(gt=0, description="키 (cm)", examples=[175.5])
    shoulder_cm: float = Field(gt=0, description="어깨 너비 (cm)", examples=[45.0])
    chest_cm: float = Field(gt=0, description="가슴 둘레 (cm)", examples=[98.0])
    waist_cm: float = Field(gt=0, description="허리 둘레 (cm)", examples=[82.0])
    hip_cm: float = Field(gt=0, description="엉덩이 둘레 (cm)", examples=[96.0])
    sleeve_cm: float = Field(gt=0, description="소매 길이 (cm)", examples=[60.5])
    inseam_cm: float | None = Field(
        default=None, gt=0, description="인심 길이 (cm)", examples=[80.0]
    )
    torso_cm: float | None = Field(
        default=None, gt=0, description="상체 길이 (cm)", examples=[65.0]
    )


# --- 세션 DTO ---


class SessionStartRequest(AutoFitBaseModel):
    """피팅 세션 시작 요청."""

    store_id: UUID = Field(
        description="피팅이 진행되는 매장 ID",
        examples=["550e8400-e29b-41d4-a716-446655440100"],
    )
    device_id: UUID = Field(
        description="피팅에 사용되는 디바이스 ID",
        examples=["550e8400-e29b-41d4-a716-446655440200"],
    )


class SessionStartResponse(AutoFitBaseModel):
    """피팅 세션 시작 응답."""

    id: UUID = Field(
        description="생성된 세션 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440300"]
    )
    store_id: UUID = Field(description="매장 ID", examples=["550e8400-e29b-41d4-a716-446655440100"])
    device_id: UUID = Field(
        description="디바이스 ID", examples=["550e8400-e29b-41d4-a716-446655440200"]
    )
    started_at: datetime = Field(description="세션 시작 시각", examples=["2026-01-15T09:00:00Z"])
    ended_at: datetime | None = Field(default=None, description="세션 종료 시각")
    avg_fps: Decimal | None = Field(default=None, description="평균 FPS")
    p95_latency_ms: Decimal | None = Field(default=None, description="P95 지연 시간 (ms)")
    error_count: int = Field(default=0, description="오류 발생 횟수", examples=[0])


class SessionCloseRequest(AutoFitBaseModel):
    """피팅 세션 종료 요청."""

    avg_fps: Decimal | None = Field(
        default=None, gt=0, description="세션 평균 FPS", examples=[29.5]
    )
    p95_latency_ms: Decimal | None = Field(
        default=None, gt=0, description="P95 지연 시간 (ms)", examples=[45.2]
    )
    error_count: int | None = Field(
        default=None, ge=0, description="세션 중 오류 발생 횟수", examples=[0]
    )


class SessionCloseResponse(AutoFitBaseModel):
    """피팅 세션 종료 응답."""

    id: UUID = Field(
        description="세션 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440300"]
    )
    started_at: datetime = Field(description="세션 시작 시각", examples=["2026-01-15T09:00:00Z"])
    ended_at: datetime = Field(description="세션 종료 시각", examples=["2026-01-15T09:15:00Z"])
    duration_seconds: int = Field(description="세션 지속 시간 (초)", examples=[900])
    avg_fps: Decimal | None = Field(default=None, description="평균 FPS", examples=[29.5])
    p95_latency_ms: Decimal | None = Field(
        default=None, description="P95 지연 시간 (ms)", examples=[45.2]
    )
    error_count: int = Field(default=0, description="오류 발생 횟수", examples=[0])
    event_count: int = Field(ge=0, description="세션 내 피팅 이벤트 수", examples=[12])


class SessionSummary(AutoFitBaseModel):
    """세션 목록 조회 요약."""

    id: UUID = Field(
        description="세션 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440300"]
    )
    store_id: UUID = Field(description="매장 ID", examples=["550e8400-e29b-41d4-a716-446655440100"])
    store_name: str = Field(description="매장명", examples=["강남 플래그십"])
    device_id: UUID = Field(
        description="디바이스 ID", examples=["550e8400-e29b-41d4-a716-446655440200"]
    )
    device_code: str = Field(description="디바이스 코드", examples=["MIRROR-GN-01"])
    started_at: datetime = Field(description="세션 시작 시각", examples=["2026-01-15T09:00:00Z"])
    ended_at: datetime | None = Field(default=None, description="세션 종료 시각")
    duration_seconds: int | None = Field(
        default=None, description="세션 지속 시간 (초)", examples=[900]
    )
    avg_fps: Decimal | None = Field(default=None, description="평균 FPS", examples=[29.5])
    p95_latency_ms: Decimal | None = Field(
        default=None, description="P95 지연 시간 (ms)", examples=[45.2]
    )
    error_count: int = Field(default=0, description="오류 발생 횟수", examples=[0])
    event_count: int = Field(ge=0, description="세션 내 피팅 이벤트 수", examples=[12])


class FittingEventTodayStatsResponse(AutoFitBaseModel):
    """당일 피팅 이벤트 집계 응답."""

    total_events_today: int = Field(ge=0, description="오늘 발생한 피팅 이벤트 수", examples=[128])


class SessionDetailResponse(AutoFitBaseModel):
    """세션 상세 응답."""

    id: UUID = Field(
        description="세션 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440300"]
    )
    store_id: UUID = Field(description="매장 ID", examples=["550e8400-e29b-41d4-a716-446655440100"])
    store_name: str = Field(description="매장명", examples=["강남 플래그십"])
    device_id: UUID = Field(
        description="디바이스 ID", examples=["550e8400-e29b-41d4-a716-446655440200"]
    )
    device_code: str = Field(description="디바이스 코드", examples=["MIRROR-GN-01"])
    started_at: datetime = Field(description="세션 시작 시각", examples=["2026-01-15T09:00:00Z"])
    ended_at: datetime | None = Field(default=None, description="세션 종료 시각")
    duration_seconds: int | None = Field(
        default=None, description="세션 지속 시간 (초)", examples=[900]
    )
    avg_fps: Decimal | None = Field(default=None, description="평균 FPS", examples=[29.5])
    p95_latency_ms: Decimal | None = Field(
        default=None, description="P95 지연 시간 (ms)", examples=[45.2]
    )
    error_count: int = Field(default=0, description="오류 발생 횟수", examples=[0])
    events: list[FittingEventDTO] = Field(
        default_factory=list, description="세션 내 피팅 이벤트 목록"
    )


# --- 이벤트 DTO ---


class FittingEventCreateRequest(AutoFitBaseModel):
    """피팅 이벤트 생성 요청."""

    session_id: UUID = Field(
        description="피팅 세션 ID",
        examples=["550e8400-e29b-41d4-a716-446655440300"],
    )
    garment_id: UUID = Field(
        description="피팅 대상 의류 ID",
        examples=["550e8400-e29b-41d4-a716-446655440030"],
    )
    selected_size: SizeLabel = Field(description="사용자가 선택한 사이즈", examples=["M"])
    fit_class: FitClass = Field(description="핏 분류 결과", examples=["regular"])
    fit_scores: FitScoresDTO = Field(description="부위별 핏 점수")
    body_measurements: BodyMeasurementsDTO | None = Field(
        default=None, description="신체 측정값 (선택)"
    )
    confidence: float = Field(ge=0, le=1, description="핏 판정 신뢰도 (0~1)", examples=[0.92])
    recommendation: SizeLabel | None = Field(
        default=None, description="추천 사이즈", examples=["L"]
    )


class FittingEventBatchRequest(AutoFitBaseModel):
    """피팅 이벤트 일괄 생성 요청 (최대 50개)."""

    events: list[FittingEventCreateRequest] = Field(
        min_length=1, max_length=50, description="피팅 이벤트 목록 (1~50개)"
    )


class FittingEventDTO(AutoFitBaseModel):
    """피팅 이벤트 응답."""

    id: UUID = Field(
        description="이벤트 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440400"]
    )
    session_id: UUID = Field(
        description="피팅 세션 ID", examples=["550e8400-e29b-41d4-a716-446655440300"]
    )
    garment_id: UUID = Field(
        description="피팅 대상 의류 ID", examples=["550e8400-e29b-41d4-a716-446655440030"]
    )
    garment_name: str | None = Field(
        default=None, description="의류 상품명", examples=["베이직 라운드넥 티셔츠"]
    )
    garment_sku: str | None = Field(
        default=None, description="의류 SKU 코드", examples=["TS-BK-001"]
    )
    garment_brand: str | None = Field(
        default=None, description="의류 브랜드명", examples=["AUTOFIT"]
    )
    selected_size: SizeLabel = Field(description="사용자가 선택한 사이즈", examples=["M"])
    fit_class: FitClass = Field(description="핏 분류 결과", examples=["regular"])
    fit_scores: FitScoresDTO = Field(description="부위별 핏 점수")
    body_measurements: BodyMeasurementsDTO | None = Field(default=None, description="신체 측정값")
    confidence: float | None = Field(
        default=None,
        description="핏 판정 신뢰도 (0~1)",
        examples=[0.92],
    )
    recommendation: SizeLabel | None = Field(
        default=None, description="추천 사이즈", examples=["L"]
    )
    timestamp: datetime = Field(description="이벤트 발생 시각", examples=["2026-01-15T09:05:30Z"])


class FittingEventBatchResultItem(AutoFitBaseModel):
    """배치 이벤트 개별 결과."""

    id: UUID | None = Field(
        default=None,
        description="이벤트 고유 식별자 (실패 시 None)",
        examples=["550e8400-e29b-41d4-a716-446655440400"],
    )
    status: Literal["created", "failed"] = Field(description="개별 이벤트 처리 결과")
    reason: str | None = Field(
        default=None,
        description="실패 사유 (성공 시 None)",
        examples=["session_not_found"],
    )


class FittingEventBatchResponse(AutoFitBaseModel):
    """피팅 이벤트 배치 생성 응답."""

    created_count: int = Field(ge=0, description="성공적으로 생성된 이벤트 수", examples=[48])
    failed_count: int = Field(ge=0, description="생성 실패한 이벤트 수", examples=[2])
    events: list[FittingEventBatchResultItem] = Field(description="개별 이벤트 처리 결과 목록")
