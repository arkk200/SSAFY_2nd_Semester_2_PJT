"""의류 관련 Pydantic 스키마.

DTO 명세서 v1.1 §3 기준.
Garment, GarmentSize, GarmentMaterial의 요청/응답 DTO를 정의한다.
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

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

    id: UUID = Field(
        description="사이즈 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440010"]
    )
    size_label: SizeLabel = Field(description="사이즈 라벨", examples=["M"])
    chest_cm: Decimal = Field(description="가슴 둘레 (cm)", examples=[104.0])
    shoulder_cm: Decimal = Field(description="어깨 너비 (cm)", examples=[46.0])
    waist_cm: Decimal = Field(description="허리 둘레 (cm)", examples=[88.0])
    sleeve_cm: Decimal = Field(description="소매 길이 (cm)", examples=[62.0])
    length_cm: Decimal = Field(description="총 길이 (cm)", examples=[72.0])


class GarmentSizeInput(AutoFitBaseModel):
    """의류 사이즈 치수 입력."""

    size_label: SizeLabel = Field(description="사이즈 라벨", examples=["M"])
    chest_cm: Decimal = Field(gt=0, description="가슴 둘레 (cm)", examples=[104.0])
    shoulder_cm: Decimal = Field(gt=0, description="어깨 너비 (cm)", examples=[46.0])
    waist_cm: Decimal = Field(gt=0, description="허리 둘레 (cm)", examples=[88.0])
    sleeve_cm: Decimal = Field(gt=0, description="소매 길이 (cm)", examples=[62.0])
    length_cm: Decimal = Field(gt=0, description="총 길이 (cm)", examples=[72.0])


# --- 재질 DTO ---


class GarmentMaterialDTO(AutoFitBaseModel):
    """의류 재질 물성 응답."""

    id: UUID = Field(
        description="재질 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440020"]
    )
    material_group: MaterialGroup = Field(description="재질 그룹 분류", examples=["cotton_woven"])
    stretch_warp: Decimal = Field(ge=0, le=1, description="경사 신축률 (0~1)", examples=[0.05])
    stretch_weft: Decimal = Field(ge=0, le=1, description="위사 신축률 (0~1)", examples=[0.12])
    bending_stiffness: Decimal = Field(gt=0, description="굽힘 강성", examples=[1.5])
    shear_coeff: Decimal = Field(gt=0, description="전단 계수", examples=[0.8])
    areal_density: Decimal = Field(gt=0, description="면적 밀도 (g/m2)", examples=[180.0])
    quality_grade: QualityGrade = Field(description="품질 등급", examples=["A"])


class GarmentMaterialInput(AutoFitBaseModel):
    """의류 재질 물성 입력."""

    material_group: MaterialGroup = Field(description="재질 그룹 분류", examples=["cotton_woven"])
    stretch_warp: Decimal = Field(ge=0, le=1, description="경사 신축률 (0~1)", examples=[0.05])
    stretch_weft: Decimal = Field(ge=0, le=1, description="위사 신축률 (0~1)", examples=[0.12])
    bending_stiffness: Decimal = Field(gt=0, description="굽힘 강성", examples=[1.5])
    shear_coeff: Decimal = Field(gt=0, description="전단 계수", examples=[0.8])
    areal_density: Decimal = Field(gt=0, description="면적 밀도 (g/m2)", examples=[180.0])
    quality_grade: QualityGrade = Field(description="품질 등급", examples=["A"])


# --- 의류 요청 DTO ---


class GarmentCreateRequest(AutoFitBaseModel):
    """의류 생성 요청."""

    sku_code: str = Field(
        min_length=3,
        max_length=64,
        description="재고 관리 코드 (SKU)",
        examples=["TS-BK-001"],
    )
    brand: str = Field(
        min_length=1,
        max_length=64,
        description="브랜드명",
        examples=["AUTOFIT"],
    )
    category: GarmentCategory = Field(
        description="의류 카테고리 (tshirt, shirt, jacket, pants)",
        examples=["tshirt"],
    )
    name: str = Field(
        min_length=1,
        max_length=200,
        description="의류 상품명",
        examples=["베이직 라운드넥 티셔츠"],
    )
    description: str | None = Field(
        default=None,
        description="의류 상세 설명",
        examples=["편안한 핏의 데일리 라운드넥 티셔츠"],
    )
    texture_uri: str | None = Field(
        default=None,
        description="텍스처 이미지 URI",
        examples=["s3://autofit-assets/textures/ts-bk-001.png"],
    )
    mesh_uri: str | None = Field(
        default=None,
        description="3D 메쉬 파일 URI",
        examples=["s3://autofit-assets/meshes/ts-bk-001.glb"],
    )
    thumbnail_uri: str | None = Field(
        default=None,
        description="썸네일 이미지 URI",
        examples=["s3://autofit-assets/thumbnails/ts-bk-001.webp"],
    )
    sizes: list[GarmentSizeInput] = Field(
        min_length=1,
        description="최소 1개 사이즈 필수",
    )
    material: GarmentMaterialInput | None = Field(
        default=None,
        description="재질 물성 정보 (선택)",
    )


class GarmentUpdateRequest(AutoFitBaseModel):
    """의류 수정 요청 (부분 업데이트)."""

    brand: str | None = Field(default=None, min_length=1, max_length=64, description="브랜드명")
    category: GarmentCategory | None = Field(default=None, description="의류 카테고리")
    name: str | None = Field(default=None, min_length=1, max_length=200, description="의류 상품명")
    description: str | None = Field(default=None, description="의류 상세 설명")
    texture_uri: str | None = Field(default=None, description="텍스처 이미지 URI")
    mesh_uri: str | None = Field(default=None, description="3D 메쉬 파일 URI")
    thumbnail_uri: str | None = Field(default=None, description="썸네일 이미지 URI")

    @model_validator(mode="after")
    def validate_patch_payload(self) -> "GarmentUpdateRequest":
        """부분 업데이트 페이로드를 검증한다."""
        payload = self.model_dump(exclude_unset=True)
        if not payload:
            raise ValueError("최소 1개 이상의 수정 필드를 전달해야 합니다.")

        null_fields = [field_name for field_name, value in payload.items() if value is None]
        if null_fields:
            field_names = ", ".join(null_fields)
            raise ValueError(f"null 값은 허용되지 않습니다: {field_names}")

        return self


class GarmentStatusUpdateRequest(AutoFitBaseModel):
    """의류 상태 변경 요청."""

    status: GarmentStatus = Field(description="변경할 의류 상태 (draft, active, inactive)")


class GarmentSizesUpdateRequest(AutoFitBaseModel):
    """의류 사이즈 일괄 교체 요청."""

    sizes: list[GarmentSizeInput] = Field(
        min_length=1, max_length=6, description="교체할 사이즈 목록 (1~6개)"
    )


# --- 의류 응답 DTO ---


class GarmentSummary(AutoFitBaseModel):
    """의류 목록 조회 요약 항목."""

    id: UUID = Field(
        description="의류 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440030"]
    )
    sku_code: str = Field(description="재고 관리 코드 (SKU)", examples=["TS-BK-001"])
    brand: str = Field(description="브랜드명", examples=["AUTOFIT"])
    category: GarmentCategory = Field(description="의류 카테고리", examples=["tshirt"])
    name: str = Field(description="의류 상품명", examples=["베이직 라운드넥 티셔츠"])
    thumbnail_uri: str | None = Field(default=None, description="썸네일 이미지 URI")
    status: GarmentStatus = Field(description="의류 상태", examples=["active"])
    size_count: int = Field(ge=0, description="등록된 사이즈 수", examples=[4])
    material_group: str | None = Field(
        default=None, description="재질 그룹", examples=["cotton_woven"]
    )
    created_at: datetime = Field(description="등록 시각", examples=["2026-01-15T09:00:00Z"])


class GarmentDetailResponse(AutoFitBaseModel):
    """의류 상세 응답."""

    id: UUID = Field(
        description="의류 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440030"]
    )
    sku_code: str = Field(description="재고 관리 코드 (SKU)", examples=["TS-BK-001"])
    brand: str = Field(description="브랜드명", examples=["AUTOFIT"])
    category: GarmentCategory = Field(description="의류 카테고리", examples=["tshirt"])
    name: str = Field(description="의류 상품명", examples=["베이직 라운드넥 티셔츠"])
    description: str | None = Field(default=None, description="의류 상세 설명")
    texture_uri: str | None = Field(default=None, description="텍스처 이미지 URI")
    mesh_uri: str | None = Field(default=None, description="3D 메쉬 파일 URI")
    thumbnail_uri: str | None = Field(default=None, description="썸네일 이미지 URI")
    status: GarmentStatus = Field(description="의류 상태", examples=["active"])
    sizes: list[GarmentSizeDTO] = Field(description="등록된 사이즈 목록")
    material: GarmentMaterialDTO | None = Field(default=None, description="재질 물성 정보")
    created_at: datetime = Field(description="등록 시각", examples=["2026-01-15T09:00:00Z"])
    updated_at: datetime = Field(description="최종 수정 시각", examples=["2026-01-20T14:30:00Z"])


class GarmentDeleteResponse(AutoFitBaseModel):
    """의류 삭제(비활성화) 응답."""

    id: UUID = Field(
        description="의류 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440030"]
    )
    status: GarmentStatus = Field(description="변경된 의류 상태", examples=["inactive"])
    message: str = Field(description="처리 결과 메시지", examples=["의류가 비활성화되었습니다"])


class GarmentStatusUpdateResponse(AutoFitBaseModel):
    """의류 상태 변경 응답."""

    id: UUID = Field(
        description="의류 고유 식별자", examples=["550e8400-e29b-41d4-a716-446655440030"]
    )
    status: GarmentStatus = Field(description="변경된 의류 상태", examples=["active"])
    updated_at: datetime = Field(description="상태 변경 시각", examples=["2026-01-20T14:30:00Z"])
