"""매장 및 디바이스 관리 API 라우터.

Phase 2에서 실제 로직 구현 예정.
매장 목록/상세/생성/수정, 디바이스 목록/등록 엔드포인트를 제공한다.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.common import PaginatedResponse
from app.schemas.store import (
    DeviceCreateRequest,
    DeviceDTO,
    StoreCreateRequest,
    StoreDetailResponse,
    StoreDTO,
    StoreUpdateRequest,
)

router = APIRouter(prefix="/stores", tags=["매장"])


@router.get("", response_model=PaginatedResponse[StoreDTO])
async def list_stores(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> PaginatedResponse[StoreDTO]:
    """매장 목록을 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 목록 조회 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get("/{store_id}", response_model=StoreDetailResponse)
async def get_store(store_id: UUID) -> StoreDetailResponse:
    """매장 상세를 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 상세 조회 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post("", response_model=StoreDTO, status_code=201)
async def create_store(request: StoreCreateRequest) -> StoreDTO:
    """매장을 생성한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 생성 API는 Phase 2에서 구현 예정입니다.",
    )


@router.put("/{store_id}", response_model=StoreDTO)
async def update_store(store_id: UUID, request: StoreUpdateRequest) -> StoreDTO:
    """매장 정보를 수정한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 수정 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get("/{store_id}/devices", response_model=list[DeviceDTO])
async def list_store_devices(store_id: UUID) -> list[DeviceDTO]:
    """매장의 디바이스 목록을 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 디바이스 목록 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post("/{store_id}/devices", response_model=DeviceDTO, status_code=201)
async def create_device(store_id: UUID, request: DeviceCreateRequest) -> DeviceDTO:
    """매장에 디바이스를 등록한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="매장 디바이스 등록 API는 Phase 2에서 구현 예정입니다.",
    )
