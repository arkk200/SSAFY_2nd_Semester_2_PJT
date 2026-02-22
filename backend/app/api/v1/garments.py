"""의류 관리 API 라우터.

의류 목록 조회, 상세 조회, 등록, 수정, 삭제 엔드포인트를 제공한다.
인증 및 역할 기반 접근 제어를 적용한다.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_role
from app.core.logging import get_logger
from app.database import get_db
from app.models.garment import Garment
from app.models.user import User
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.garment import (
    GarmentCreateRequest,
    GarmentDeleteResponse,
    GarmentDetailResponse,
    GarmentMaterialDTO,
    GarmentSizeDTO,
    GarmentSummary,
    GarmentUpdateRequest,
)
from app.services.garment_service import GarmentService

router = APIRouter(prefix="/garments", tags=["의류"])
logger = get_logger(__name__)


def _resolve_integrity_error_detail(error: IntegrityError, request: GarmentCreateRequest) -> str:
    """무결성 제약 위반 원인을 사용자 메시지로 변환한다."""
    constraint_name = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    error_message = str(error.orig)

    if constraint_name == "garments_sku_code_key" or "garments_sku_code_key" in error_message:
        return f"SKU '{request.sku_code}'는 이미 등록된 코드입니다."

    if (
        constraint_name == "uq_garment_sizes_garment_size"
        or "uq_garment_sizes_garment_size" in error_message
    ):
        return "동일 의류에 같은 사이즈 라벨을 중복 등록할 수 없습니다."

    return "의류 등록 데이터가 무결성 제약조건을 위반했습니다."


def _to_summary(garment: Garment) -> GarmentSummary:
    """ORM 모델을 요약 DTO로 변환한다."""
    return GarmentSummary(
        id=garment.id,
        sku_code=garment.sku_code,
        brand=garment.brand,
        category=garment.category,
        name=garment.name,
        thumbnail_uri=garment.thumbnail_uri,
        status=garment.status,
        size_count=len(garment.sizes) if garment.sizes else 0,
        material_group=garment.material.material_group if garment.material else None,
        created_at=garment.created_at,
    )


def _to_detail(garment: Garment) -> GarmentDetailResponse:
    """ORM 모델을 상세 DTO로 변환한다."""
    sizes = [GarmentSizeDTO.model_validate(size) for size in garment.sizes] if garment.sizes else []

    material = None
    if garment.material:
        required_fields = (
            "stretch_warp",
            "stretch_weft",
            "bending_stiffness",
            "shear_coeff",
            "areal_density",
        )
        missing_fields = [
            field_name
            for field_name in required_fields
            if getattr(garment.material, field_name) is None
        ]

        if missing_fields:
            logger.warning(
                "재질 데이터가 불완전하여 상세 응답에서 재질 정보를 생략했습니다.",
                garment_id=str(garment.id),
                material_id=str(garment.material.id),
                missing_fields=missing_fields,
            )
        else:
            material = GarmentMaterialDTO.model_validate(garment.material)

    return GarmentDetailResponse(
        id=garment.id,
        sku_code=garment.sku_code,
        brand=garment.brand,
        category=garment.category,
        name=garment.name,
        description=garment.description,
        texture_uri=garment.texture_uri,
        mesh_uri=garment.mesh_uri,
        thumbnail_uri=garment.thumbnail_uri,
        status=garment.status,
        sizes=sizes,
        material=material,
        created_at=garment.created_at,
        updated_at=garment.updated_at,
    )


@router.get(
    "",
    response_model=PaginatedResponse[GarmentSummary],
    summary="의류 목록 조회",
    description="의류 목록을 페이지네이션하여 조회한다. 카테고리, 상태로 필터링할 수 있다.",
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def list_garments(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(get_current_user)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    category: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
) -> PaginatedResponse[GarmentSummary]:
    """의류 목록을 조회한다."""
    service = GarmentService(db)
    garments, total = await service.list_garments(
        offset=offset, limit=limit, category=category, status=status_filter
    )
    items = [_to_summary(g) for g in garments]
    return PaginatedResponse(
        items=items,
        total=total,
        offset=offset,
        limit=limit,
        has_next=(offset + limit) < total,
    )


@router.get(
    "/{sku}",
    response_model=GarmentDetailResponse,
    summary="의류 상세 조회",
    description="SKU 코드로 의류의 상세 정보(사이즈, 재질 포함)를 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 SKU의 의류를 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def get_garment(
    sku: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(get_current_user)],
) -> GarmentDetailResponse:
    """SKU 코드로 의류 상세를 조회한다."""
    service = GarmentService(db)
    garment = await service.get_by_sku(sku)
    if garment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"SKU '{sku}'에 해당하는 의류를 찾을 수 없습니다.",
        )
    return _to_detail(garment)


@router.post(
    "",
    response_model=GarmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="의류 등록",
    description="새 의류를 등록한다. admin 또는 store_manager 역할이 필요하다.",
    responses={
        409: {"model": ErrorResponse, "description": "무결성 제약 위반"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
        422: {"model": ErrorResponse, "description": "유효성 검증 실패"},
    },
)
async def create_garment(
    request: GarmentCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_role("admin", "store_manager"))],
) -> GarmentDetailResponse:
    """의류를 등록한다."""
    service = GarmentService(db)
    try:
        garment = await service.create_garment(request)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=_resolve_integrity_error_detail(exc, request),
        ) from None
    return _to_detail(garment)


@router.put(
    "/{garment_id}",
    response_model=GarmentDetailResponse,
    summary="의류 수정",
    description="의류 정보를 수정한다. admin 또는 store_manager 역할이 필요하다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 의류를 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
    },
)
async def update_garment(
    garment_id: UUID,
    request: GarmentUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_role("admin", "store_manager"))],
) -> GarmentDetailResponse:
    """의류 정보를 수정한다."""
    service = GarmentService(db)
    try:
        garment = await service.update_garment(garment_id, request)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="의류 수정 데이터가 무결성 제약조건을 위반했습니다.",
        ) from None
    if garment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 의류를 찾을 수 없습니다.",
        )
    return _to_detail(garment)


@router.delete(
    "/{garment_id}",
    response_model=GarmentDeleteResponse,
    summary="의류 삭제",
    description="의류를 비활성화(소프트 삭제)한다. admin 역할이 필요하다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 의류를 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
    },
)
async def delete_garment(
    garment_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_role("admin"))],
) -> GarmentDeleteResponse:
    """의류를 비활성화한다."""
    service = GarmentService(db)
    garment = await service.delete_garment(garment_id)
    if garment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 의류를 찾을 수 없습니다.",
        )
    return GarmentDeleteResponse(
        id=garment.id,
        status=garment.status,
        message="의류가 비활성화되었습니다.",
    )
