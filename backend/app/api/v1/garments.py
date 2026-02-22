"""의류 관리 API 라우터.

Phase 2에서 실제 로직 구현 예정.
의류 목록 조회, 상세 조회, 등록, 수정, 삭제 엔드포인트를 제공한다.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.common import PaginatedResponse
from app.schemas.garment import (
    GarmentCreateRequest,
    GarmentDeleteResponse,
    GarmentDetailResponse,
    GarmentSummary,
    GarmentUpdateRequest,
)

router = APIRouter(prefix="/garments", tags=["의류"])


@router.get("", response_model=PaginatedResponse[GarmentSummary])
async def list_garments(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    category: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
) -> PaginatedResponse[GarmentSummary]:
    """의류 목록을 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="의류 목록 조회 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get("/{sku}", response_model=GarmentDetailResponse)
async def get_garment(sku: str) -> GarmentDetailResponse:
    """SKU 코드로 의류 상세를 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="의류 상세 조회 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post("", response_model=GarmentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_garment(request: GarmentCreateRequest) -> GarmentDetailResponse:
    """의류를 등록한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="의류 등록 API는 Phase 2에서 구현 예정입니다.",
    )


@router.put("/{garment_id}", response_model=GarmentDetailResponse)
async def update_garment(garment_id: UUID, request: GarmentUpdateRequest) -> GarmentDetailResponse:
    """의류 정보를 수정한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="의류 수정 API는 Phase 2에서 구현 예정입니다.",
    )


@router.delete("/{garment_id}", response_model=GarmentDeleteResponse)
async def delete_garment(garment_id: UUID) -> GarmentDeleteResponse:
    """의류를 비활성화한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="의류 삭제 API는 Phase 2에서 구현 예정입니다.",
    )
