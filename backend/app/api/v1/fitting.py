"""피팅 세션 및 이벤트 API 라우터.

Phase 2에서 실제 로직 구현 예정.
세션 시작/종료/조회, 이벤트 배치 등록 엔드포인트를 제공한다.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.fitting import (
    FittingEventBatchRequest,
    FittingEventBatchResponse,
    FittingEventDTO,
    SessionCloseRequest,
    SessionCloseResponse,
    SessionDetailResponse,
    SessionStartRequest,
    SessionStartResponse,
    SessionSummary,
)

router = APIRouter(prefix="/fitting", tags=["피팅"])


@router.post(
    "/sessions",
    response_model=SessionStartResponse,
    status_code=status.HTTP_201_CREATED,
    summary="피팅 세션 시작",
    description="새 피팅 세션을 시작한다. 매장과 디바이스를 지정한다.",
    responses={
        404: {"model": ErrorResponse, "description": "매장 또는 디바이스를 찾을 수 없음"},
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def start_session(request: SessionStartRequest) -> SessionStartResponse:
    """피팅 세션을 시작한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 세션 시작 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post(
    "/sessions/{session_id}/close",
    response_model=SessionCloseResponse,
    summary="피팅 세션 종료",
    description="진행 중인 피팅 세션을 종료하고 성능 메트릭을 기록한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def close_session(session_id: UUID, request: SessionCloseRequest) -> SessionCloseResponse:
    """피팅 세션을 종료한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 세션 종료 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get(
    "/sessions",
    response_model=PaginatedResponse[SessionSummary],
    summary="피팅 세션 목록 조회",
    description="피팅 세션 목록을 페이지네이션하여 조회한다. 매장, 디바이스로 필터링할 수 있다.",
    responses={
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def list_sessions(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    store_id: UUID | None = None,
    device_id: UUID | None = None,
) -> PaginatedResponse[SessionSummary]:
    """피팅 세션 목록을 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 세션 목록 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionDetailResponse,
    summary="피팅 세션 상세 조회",
    description="피팅 세션의 상세 정보와 이벤트 목록을 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def get_session(session_id: UUID) -> SessionDetailResponse:
    """피팅 세션 상세를 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 세션 상세 API는 Phase 2에서 구현 예정입니다.",
    )


@router.get(
    "/sessions/{session_id}/events",
    response_model=list[FittingEventDTO],
    summary="세션 이벤트 목록 조회",
    description="특정 피팅 세션의 모든 피팅 이벤트를 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def list_session_events(session_id: UUID) -> list[FittingEventDTO]:
    """세션의 피팅 이벤트 목록을 조회한다."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 이벤트 조회 API는 Phase 2에서 구현 예정입니다.",
    )


@router.post(
    "/events",
    response_model=FittingEventBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="피팅 이벤트 일괄 등록",
    description=(
        "피팅 이벤트를 일괄 등록한다. 디바이스에서 실시간으로 전송되는 피팅 결과를 저장한다."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "유효성 검증 실패"},
        501: {"model": ErrorResponse, "description": "Phase 2에서 구현 예정"},
    },
)
async def create_events(request: FittingEventBatchRequest) -> FittingEventBatchResponse:
    """피팅 이벤트를 일괄 등록한다 (디바이스 API 키 인증)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="피팅 이벤트 등록 API는 Phase 2에서 구현 예정입니다.",
    )
