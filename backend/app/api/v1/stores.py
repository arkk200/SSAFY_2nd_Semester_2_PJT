"""매장 및 디바이스 관리 API 라우터.

매장 목록/상세/생성/수정, 디바이스 목록/등록 엔드포인트를 제공한다.
인증 및 역할 기반 접근 제어를 적용한다.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import (
    enforce_store_access,
    get_current_user,
    require_role,
    resolve_store_scope_filter,
)
from app.core.logging import get_logger
from app.database import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.store import (
    DeviceCreateRequest,
    DeviceDTO,
    StoreCreateRequest,
    StoreDetailResponse,
    StoreDTO,
    StoreStatsDTO,
    StoreUpdateRequest,
)
from app.services.store_service import StoreService

router = APIRouter(prefix="/stores", tags=["매장"])
logger = get_logger(__name__)


def _to_store_dto(store, active_session_count: int = 0) -> StoreDTO:
    """Store ORM 모델을 목록 DTO로 변환한다."""
    device_count = len(store.devices) if store.devices else 0
    return StoreDTO(
        id=store.id,
        name=store.name,
        location=store.location,
        status=store.status,
        device_count=device_count,
        active_session_count=active_session_count,
        created_at=store.created_at,
        updated_at=store.updated_at,
    )


@router.get(
    "",
    response_model=PaginatedResponse[StoreDTO],
    summary="매장 목록 조회",
    description="매장 목록을 페이지네이션하여 조회한다.",
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def list_stores(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> PaginatedResponse[StoreDTO]:
    """매장 목록을 조회한다."""
    service = StoreService(db)
    scoped_store_id = resolve_store_scope_filter(current_user, requested_store_id=None)
    stores, total = await service.list_stores(offset=offset, limit=limit, store_id=scoped_store_id)
    active_session_counts = await service.get_active_session_counts([store.id for store in stores])
    items = [_to_store_dto(store, active_session_counts.get(store.id, 0)) for store in stores]
    logger.info(
        "매장 목록을 조회했습니다.",
        requester_id=str(current_user.id),
        requested_offset=offset,
        requested_limit=limit,
        returned_count=len(items),
    )
    return PaginatedResponse(
        items=items,
        total=total,
        offset=offset,
        limit=limit,
        has_next=(offset + limit) < total,
    )


@router.get(
    "/{store_id}",
    response_model=StoreDetailResponse,
    summary="매장 상세 조회",
    description="매장의 상세 정보(디바이스 목록, 통계 포함)를 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 매장을 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def get_store(
    store_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> StoreDetailResponse:
    """매장 상세를 조회한다."""
    enforce_store_access(current_user, store_id)
    service = StoreService(db)
    store = await service.get_store(store_id)
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 매장을 찾을 수 없습니다.",
        )

    devices = [DeviceDTO.model_validate(d) for d in store.devices] if store.devices else []
    stats_data = await service.get_store_stats(store_id)
    stats = StoreStatsDTO(**stats_data)

    return StoreDetailResponse(
        id=store.id,
        name=store.name,
        location=store.location,
        status=store.status,
        devices=devices,
        stats=stats,
        created_at=store.created_at,
        updated_at=store.updated_at,
    )


@router.post(
    "",
    response_model=StoreDTO,
    status_code=201,
    summary="매장 생성",
    description="새 매장을 생성한다. admin 역할이 필요하다.",
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
        422: {"model": ErrorResponse, "description": "유효성 검증 실패"},
    },
)
async def create_store(
    request: StoreCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_role("admin"))],
) -> StoreDTO:
    """매장을 생성한다."""
    service = StoreService(db)
    store = await service.create_store(request)
    return _to_store_dto(store)


@router.put(
    "/{store_id}",
    response_model=StoreDTO,
    summary="매장 수정",
    description="매장 정보를 수정한다. admin 역할이 필요하다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 매장을 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
    },
)
async def update_store(
    store_id: UUID,
    request: StoreUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_role("admin"))],
) -> StoreDTO:
    """매장 정보를 수정한다."""
    service = StoreService(db)
    try:
        store = await service.update_store(store_id, request)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="매장 수정 데이터가 무결성 제약조건을 위반했습니다.",
        ) from None
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 매장을 찾을 수 없습니다.",
        )
    return _to_store_dto(store)


@router.get(
    "/{store_id}/devices",
    response_model=list[DeviceDTO],
    summary="디바이스 목록 조회",
    description="매장에 등록된 디바이스 목록을 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 매장을 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def list_store_devices(
    store_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[DeviceDTO]:
    """매장의 디바이스 목록을 조회한다."""
    enforce_store_access(current_user, store_id)
    service = StoreService(db)
    store = await service.get_store(store_id)
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 매장을 찾을 수 없습니다.",
        )
    return [DeviceDTO.model_validate(d) for d in store.devices]


@router.post(
    "/{store_id}/devices",
    response_model=DeviceDTO,
    status_code=201,
    summary="디바이스 등록",
    description="매장에 새 디바이스를 등록한다. admin 또는 store_manager 역할이 필요하다.",
    responses={
        404: {"model": ErrorResponse, "description": "해당 매장을 찾을 수 없음"},
        409: {"model": ErrorResponse, "description": "디바이스 코드 중복"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
        403: {"model": ErrorResponse, "description": "권한 부족"},
    },
)
async def create_device(
    store_id: UUID,
    request: DeviceCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_role("admin", "store_manager"))],
) -> DeviceDTO:
    """매장에 디바이스를 등록한다."""
    enforce_store_access(current_user, store_id)
    service = StoreService(db)
    # 매장 존재 확인
    store = await service.get_store(store_id)
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 매장을 찾을 수 없습니다.",
        )
    try:
        device = await service.create_device(
            store_id=store_id,
            device_code=request.device_code,
            gpu_model=request.gpu_model,
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"디바이스 코드 '{request.device_code}'는 이미 등록되어 있습니다.",
        ) from None
    return DeviceDTO.model_validate(device)
