"""매장 및 디바이스 Pydantic 스키마.

DTO 명세서 v1.1 §6 기준.
Store, Device의 요청/응답 DTO와 매장 통계 DTO를 정의한다.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import AutoFitBaseModel

StoreStatus = Literal["active", "inactive", "maintenance"]
DeviceStatus = Literal["online", "offline", "error"]


# --- 매장 DTO ---


class StoreDTO(AutoFitBaseModel):
    """매장 목록 항목."""

    id: UUID = Field(
        description="매장 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440100"]
    )
    name: str = Field(description="매장명", examples=["강남 플래그십"])
    location: str | None = Field(
        default=None, description="매장 소재지", examples=["서울시 강남구 테헤란로 123"]
    )
    status: StoreStatus = Field(
        description="매장 상태 (active, inactive, maintenance)", examples=["active"]
    )
    device_count: int = Field(ge=0, description="등록된 디바이스 수", examples=[3])
    active_session_count: int = Field(ge=0, description="현재 활성 세션 수", examples=[1])
    created_at: datetime = Field(description="등록 시각", examples=["2026-01-10T09:00:00Z"])
    updated_at: datetime = Field(description="최종 수정 시각", examples=["2026-01-15T14:30:00Z"])


class StoreCreateRequest(AutoFitBaseModel):
    """매장 생성 요청."""

    name: str = Field(
        min_length=1, max_length=100, description="매장명", examples=["강남 플래그십"]
    )
    location: str | None = Field(
        default=None,
        max_length=200,
        description="매장 소재지",
        examples=["서울시 강남구 테헤란로 123"],
    )
    status: StoreStatus | None = Field(
        default=None, description="매장 초기 상태 (미지정 시 active)"
    )


class StoreUpdateRequest(AutoFitBaseModel):
    """매장 수정 요청."""

    name: str | None = Field(default=None, min_length=1, max_length=100, description="매장명")
    location: str | None = Field(default=None, max_length=200, description="매장 소재지")
    status: StoreStatus | None = Field(default=None, description="매장 상태")

    @model_validator(mode="after")
    def validate_patch_payload(self) -> StoreUpdateRequest:
        """부분 업데이트 페이로드를 검증한다."""
        payload = self.model_dump(exclude_unset=True)
        if not payload:
            raise ValueError("최소 1개 이상의 수정 필드를 전달해야 합니다.")

        null_fields = [field_name for field_name, value in payload.items() if value is None]
        if null_fields:
            field_names = ", ".join(null_fields)
            raise ValueError(f"null 값은 허용되지 않습니다: {field_names}")

        return self


class StoreStatsDTO(AutoFitBaseModel):
    """매장 통계 요약."""

    total_sessions: int = Field(ge=0, description="총 세션 수", examples=[150])
    total_events: int = Field(ge=0, description="총 피팅 이벤트 수", examples=[1200])
    avg_fps_7d: float | None = Field(default=None, description="최근 7일 평균 FPS", examples=[29.8])
    active_sessions: int = Field(ge=0, description="현재 활성 세션 수", examples=[2])


class StoreDetailResponse(AutoFitBaseModel):
    """매장 상세 응답."""

    id: UUID = Field(
        description="매장 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440100"]
    )
    name: str = Field(description="매장명", examples=["강남 플래그십"])
    location: str | None = Field(
        default=None, description="매장 소재지", examples=["서울시 강남구 테헤란로 123"]
    )
    status: StoreStatus = Field(description="매장 상태", examples=["active"])
    devices: list[DeviceDTO] = Field(default_factory=list, description="매장 소속 디바이스 목록")
    stats: StoreStatsDTO | None = Field(default=None, description="매장 통계 요약")
    created_at: datetime = Field(description="등록 시각", examples=["2026-01-10T09:00:00Z"])
    updated_at: datetime = Field(description="최종 수정 시각", examples=["2026-01-15T14:30:00Z"])


# --- 디바이스 DTO ---


class DeviceDTO(AutoFitBaseModel):
    """디바이스 응답."""

    id: UUID = Field(
        description="디바이스 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440200"]
    )
    store_id: UUID = Field(
        description="소속 매장 ID", examples=["550e8400-e29b-41d4-a716-446655440100"]
    )
    device_code: str = Field(description="디바이스 코드", examples=["MIRROR-GN-01"])
    gpu_model: str | None = Field(
        default=None, description="GPU 모델명", examples=["NVIDIA RTX 4060"]
    )
    status: DeviceStatus = Field(
        description="디바이스 상태 (online, offline, error)", examples=["online"]
    )
    last_heartbeat: datetime | None = Field(
        default=None, description="마지막 하트비트 수신 시각", examples=["2026-01-15T14:29:50Z"]
    )
    created_at: datetime = Field(description="등록 시각", examples=["2026-01-10T09:00:00Z"])


class DeviceCreateRequest(AutoFitBaseModel):
    """디바이스 생성 요청."""

    device_code: str = Field(
        min_length=1, max_length=32, description="디바이스 코드", examples=["MIRROR-GN-01"]
    )
    gpu_model: str | None = Field(
        default=None, max_length=64, description="GPU 모델명", examples=["NVIDIA RTX 4060"]
    )


class DeviceUpdateRequest(AutoFitBaseModel):
    """디바이스 수정 요청."""

    gpu_model: str | None = Field(default=None, max_length=64, description="GPU 모델명")
    status: DeviceStatus | None = Field(default=None, description="디바이스 상태")
