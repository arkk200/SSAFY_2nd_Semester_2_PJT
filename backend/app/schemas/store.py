"""매장 및 디바이스 Pydantic 스키마.

DTO 명세서 v1.1 §6 기준.
Store, Device의 요청/응답 DTO와 매장 통계 DTO를 정의한다.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import AutoFitBaseModel

StoreStatus = Literal["active", "inactive", "maintenance"]
DeviceStatus = Literal["online", "offline", "error"]


# --- 매장 DTO ---


class StoreDTO(AutoFitBaseModel):
    """매장 목록 항목."""

    id: UUID
    name: str
    location: str | None = None
    status: StoreStatus
    device_count: int = Field(ge=0)
    active_session_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class StoreCreateRequest(AutoFitBaseModel):
    """매장 생성 요청."""

    name: str = Field(min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    status: StoreStatus | None = None


class StoreUpdateRequest(AutoFitBaseModel):
    """매장 수정 요청."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    status: StoreStatus | None = None


class StoreStatsDTO(AutoFitBaseModel):
    """매장 통계 요약."""

    total_sessions: int = Field(ge=0)
    total_events: int = Field(ge=0)
    avg_fps_7d: float | None = None
    active_sessions: int = Field(ge=0)


class StoreDetailResponse(AutoFitBaseModel):
    """매장 상세 응답."""

    id: UUID
    name: str
    location: str | None = None
    status: StoreStatus
    devices: list[DeviceDTO] = Field(default_factory=list)
    stats: StoreStatsDTO | None = None
    created_at: datetime
    updated_at: datetime


# --- 디바이스 DTO ---


class DeviceDTO(AutoFitBaseModel):
    """디바이스 응답."""

    id: UUID
    store_id: UUID
    device_code: str
    gpu_model: str | None = None
    status: DeviceStatus
    last_heartbeat: datetime | None = None
    created_at: datetime


class DeviceCreateRequest(AutoFitBaseModel):
    """디바이스 생성 요청."""

    device_code: str = Field(min_length=1, max_length=32)
    gpu_model: str | None = Field(default=None, max_length=64)


class DeviceUpdateRequest(AutoFitBaseModel):
    """디바이스 수정 요청."""

    gpu_model: str | None = Field(default=None, max_length=64)
    status: DeviceStatus | None = None
