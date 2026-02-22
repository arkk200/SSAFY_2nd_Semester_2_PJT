"""의류 관련 Pydantic 스키마.

DTO 명세서 v1.1 §3 기준.
Garment, GarmentSize, GarmentMaterial의 요청/응답 DTO를 정의한다.
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import AutoFitBaseModel

# 타입 별칭
GarmentCategory = Literal["tshirt", "shirt", "jacket", "pants"]
GarmentStatus = Literal["draft", "active", "inactive"]
SizeLabel = Literal["XS", "S", "M", "L", "XL", "XXL"]
MaterialGroup = Literal["knit", "cotton_woven", "stretch_blend", "default"]
QualityGrade = Literal["A", "B", "C"]


# --- 사이즈 DTO ---


class GarmentSizeDTO(AutoFitBaseModel):
    """의류 사이즈 치수 응답."""

    id: UUID
    size_label: SizeLabel
    chest_cm: Decimal
    shoulder_cm: Decimal
    waist_cm: Decimal
    sleeve_cm: Decimal
    length_cm: Decimal


class GarmentSizeInput(AutoFitBaseModel):
    """의류 사이즈 치수 입력."""

    size_label: SizeLabel
    chest_cm: Decimal = Field(gt=0, description="가슴 둘레 (cm)")
    shoulder_cm: Decimal = Field(gt=0, description="어깨 너비 (cm)")
    waist_cm: Decimal = Field(gt=0, description="허리 둘레 (cm)")
    sleeve_cm: Decimal = Field(gt=0, description="소매 길이 (cm)")
    length_cm: Decimal = Field(gt=0, description="총 길이 (cm)")


# --- 재질 DTO ---


class GarmentMaterialDTO(AutoFitBaseModel):
    """의류 재질 물성 응답."""

    id: UUID
    material_group: MaterialGroup
    stretch_warp: Decimal = Field(ge=0, le=1)
    stretch_weft: Decimal = Field(ge=0, le=1)
    bending_stiffness: Decimal = Field(gt=0)
    shear_coeff: Decimal = Field(gt=0)
    areal_density: Decimal = Field(gt=0)
    quality_grade: QualityGrade


class GarmentMaterialInput(AutoFitBaseModel):
    """의류 재질 물성 입력."""

    material_group: MaterialGroup
    stretch_warp: Decimal = Field(ge=0, le=1, description="경사 신축률 (0~1)")
    stretch_weft: Decimal = Field(ge=0, le=1, description="위사 신축률 (0~1)")
    bending_stiffness: Decimal = Field(gt=0, description="굽힘 강성")
    shear_coeff: Decimal = Field(gt=0, description="전단 계수")
    areal_density: Decimal = Field(gt=0, description="면적 밀도 (g/m2)")
    quality_grade: QualityGrade


# --- 의류 요청 DTO ---


class GarmentCreateRequest(AutoFitBaseModel):
    """의류 생성 요청."""

    sku_code: str = Field(min_length=3, max_length=64)
    brand: str = Field(min_length=1, max_length=64)
    category: GarmentCategory
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None
    sizes: list[GarmentSizeInput] = Field(min_length=1, description="최소 1개 사이즈 필수")
    material: GarmentMaterialInput | None = None


class GarmentUpdateRequest(AutoFitBaseModel):
    """의류 수정 요청 (부분 업데이트)."""

    brand: str | None = Field(default=None, min_length=1, max_length=64)
    category: GarmentCategory | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None


class GarmentStatusUpdateRequest(AutoFitBaseModel):
    """의류 상태 변경 요청."""

    status: GarmentStatus


class GarmentSizesUpdateRequest(AutoFitBaseModel):
    """의류 사이즈 일괄 교체 요청."""

    sizes: list[GarmentSizeInput] = Field(min_length=1, max_length=6)


# --- 의류 응답 DTO ---


class GarmentSummary(AutoFitBaseModel):
    """의류 목록 조회 요약 항목."""

    id: UUID
    sku_code: str
    brand: str
    category: GarmentCategory
    name: str
    thumbnail_uri: str | None = None
    status: GarmentStatus
    size_count: int = Field(ge=0, description="등록된 사이즈 수")
    material_group: str | None = None
    created_at: datetime


class GarmentDetailResponse(AutoFitBaseModel):
    """의류 상세 응답."""

    id: UUID
    sku_code: str
    brand: str
    category: GarmentCategory
    name: str
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None
    status: GarmentStatus
    sizes: list[GarmentSizeDTO]
    material: GarmentMaterialDTO | None = None
    created_at: datetime
    updated_at: datetime


class GarmentDeleteResponse(AutoFitBaseModel):
    """의류 삭제(비활성화) 응답."""

    id: UUID
    status: GarmentStatus
    message: str


class GarmentStatusUpdateResponse(AutoFitBaseModel):
    """의류 상태 변경 응답."""

    id: UUID
    status: GarmentStatus
    updated_at: datetime
