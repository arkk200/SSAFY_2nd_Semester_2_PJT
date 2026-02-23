"""피팅 세션 및 이벤트 API 라우터.

세션 시작/종료/조회, 이벤트 배치 등록 엔드포인트를 제공한다.
사용자 인증과 매장 스코프 권한 검증을 함께 적용한다.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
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
from app.models.fitting import FittingEvent, FittingSession
from app.models.user import User
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.fitting import (
    BodyMeasurementsDTO,
    FitScoresDTO,
    FittingEventBatchRequest,
    FittingEventBatchResponse,
    FittingEventBatchResultItem,
    FittingEventDTO,
    FittingEventTodayStatsResponse,
    SessionCloseRequest,
    SessionCloseResponse,
    SessionDetailResponse,
    SessionStartRequest,
    SessionStartResponse,
    SessionSummary,
)
from app.services.fitting_service import (
    FittingService,
    SessionAlreadyClosedError,
    SessionNotFoundError,
)

router = APIRouter(prefix="/fitting", tags=["피팅"])
logger = get_logger(__name__)

WriteAuthorizedUser = Annotated[User, Depends(require_role("admin", "store_manager"))]


# --- DTO 변환 헬퍼 ---


def _to_session_start_response(session: FittingSession) -> SessionStartResponse:
    """ORM 모델을 세션 시작 응답 DTO로 변환한다."""
    return SessionStartResponse(
        id=session.id,
        store_id=session.store_id,
        device_id=session.device_id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        avg_fps=session.avg_fps,
        p95_latency_ms=session.p95_latency_ms,
        error_count=session.error_count,
    )


def _to_session_close_response(session: FittingSession) -> SessionCloseResponse:
    """ORM 모델을 세션 종료 응답 DTO로 변환한다."""
    duration = int((session.ended_at - session.started_at).total_seconds())
    event_count = len(session.events) if session.events else 0
    return SessionCloseResponse(
        id=session.id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        duration_seconds=duration,
        avg_fps=session.avg_fps,
        p95_latency_ms=session.p95_latency_ms,
        error_count=session.error_count,
        event_count=event_count,
    )


def _to_session_summary(session: FittingSession, event_count: int) -> SessionSummary:
    """ORM 모델을 세션 요약 DTO로 변환한다."""
    duration = None
    if session.ended_at and session.started_at:
        duration = int((session.ended_at - session.started_at).total_seconds())

    return SessionSummary(
        id=session.id,
        store_id=session.store_id,
        store_name=session.store.name if session.store else "",
        device_id=session.device_id,
        device_code=session.device.device_code if session.device else "",
        started_at=session.started_at,
        ended_at=session.ended_at,
        duration_seconds=duration,
        avg_fps=session.avg_fps,
        p95_latency_ms=session.p95_latency_ms,
        error_count=session.error_count,
        event_count=event_count,
    )


def _to_session_detail(session: FittingSession) -> SessionDetailResponse:
    """ORM 모델을 세션 상세 응답 DTO로 변환한다."""
    duration = None
    if session.ended_at and session.started_at:
        duration = int((session.ended_at - session.started_at).total_seconds())

    events = [_to_event_dto(e) for e in session.events] if session.events else []
    return SessionDetailResponse(
        id=session.id,
        store_id=session.store_id,
        store_name=session.store.name if session.store else "",
        device_id=session.device_id,
        device_code=session.device.device_code if session.device else "",
        started_at=session.started_at,
        ended_at=session.ended_at,
        duration_seconds=duration,
        avg_fps=session.avg_fps,
        p95_latency_ms=session.p95_latency_ms,
        error_count=session.error_count,
        events=events,
    )


def _to_event_dto(event: FittingEvent) -> FittingEventDTO:
    """ORM 모델을 이벤트 DTO로 변환한다."""
    body_measurements = None
    if event.body_measurements is not None:
        body_measurements = BodyMeasurementsDTO.model_validate(event.body_measurements)

    return FittingEventDTO(
        id=event.id,
        session_id=event.session_id,
        garment_id=event.garment_id,
        garment_name=None,
        garment_sku=None,
        garment_brand=None,
        selected_size=event.selected_size,
        fit_class=event.fit_class,
        fit_scores=FitScoresDTO(**event.fit_scores),
        body_measurements=body_measurements,
        confidence=float(event.confidence) if event.confidence is not None else None,
        recommendation=event.recommendation,
        timestamp=event.timestamp,
    )


# --- 엔드포인트 ---


@router.post(
    "/sessions",
    response_model=SessionStartResponse,
    status_code=status.HTTP_201_CREATED,
    summary="피팅 세션 시작",
    description="새 피팅 세션을 시작한다. 매장과 디바이스를 지정한다.",
    responses={
        404: {"model": ErrorResponse, "description": "매장 또는 디바이스를 찾을 수 없음"},
        409: {"model": ErrorResponse, "description": "동일 디바이스에서 이미 활성 세션 존재"},
        403: {
            "model": ErrorResponse,
            "description": "권한 부족 — admin 또는 store_manager 역할 필요",
        },
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def start_session(
    request: SessionStartRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: WriteAuthorizedUser,
) -> SessionStartResponse:
    """피팅 세션을 시작한다."""
    enforce_store_access(current_user, request.store_id)
    service = FittingService(db)
    try:
        session = await service.create_session(request)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "해당 디바이스에서 이미 진행 중인 세션이 있습니다. "
                "기존 세션을 종료한 후 시도해주세요."
            ),
        ) from None
    return _to_session_start_response(session)


@router.post(
    "/sessions/{session_id}/close",
    response_model=SessionCloseResponse,
    summary="피팅 세션 종료",
    description="진행 중인 피팅 세션을 종료하고 성능 메트릭을 기록한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        409: {"model": ErrorResponse, "description": "이미 종료된 세션"},
        403: {
            "model": ErrorResponse,
            "description": "권한 부족 — admin 또는 store_manager 역할 필요",
        },
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def close_session(
    session_id: UUID,
    request: SessionCloseRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: WriteAuthorizedUser,
) -> SessionCloseResponse:
    """피팅 세션을 종료한다."""
    service = FittingService(db)

    session = await service.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"세션(ID={session_id})을 찾을 수 없습니다.",
        )

    enforce_store_access(current_user, session.store_id)

    try:
        session = await service.close_session(session_id, request)
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except SessionAlreadyClosedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    return _to_session_close_response(session)


@router.get(
    "/sessions",
    response_model=PaginatedResponse[SessionSummary],
    summary="피팅 세션 목록 조회",
    description=(
        "피팅 세션 목록을 페이지네이션하여 조회한다. "
        "매장, 디바이스, 상태(active/ended)로 필터링할 수 있다."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def list_sessions(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    store_id: UUID | None = None,
    device_id: UUID | None = None,
    status_filter: Literal["active", "ended"] | None = Query(default=None, alias="status"),
) -> PaginatedResponse[SessionSummary]:
    """피팅 세션 목록을 조회한다."""
    service = FittingService(db)
    scoped_store_id = resolve_store_scope_filter(current_user, store_id)
    sessions, total, event_counts = await service.list_sessions(
        offset=offset,
        limit=limit,
        store_id=scoped_store_id,
        device_id=device_id,
        status_filter=status_filter,
    )
    items = [_to_session_summary(session, event_counts.get(session.id, 0)) for session in sessions]
    return PaginatedResponse(
        items=items,
        total=total,
        offset=offset,
        limit=limit,
        has_next=(offset + limit) < total,
    )


@router.get(
    "/events/stats/today",
    response_model=FittingEventTodayStatsResponse,
    summary="오늘 피팅 이벤트 수 조회",
    description="오늘(UTC 기준 00:00 이후) 발생한 피팅 이벤트 수를 조회한다.",
    responses={
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def get_today_event_stats(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    store_id: UUID | None = None,
) -> FittingEventTodayStatsResponse:
    """오늘 발생한 피팅 이벤트 수를 조회한다."""
    service = FittingService(db)
    scoped_store_id = resolve_store_scope_filter(current_user, store_id)
    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    total_events_today = await service.count_events_since(today_start, store_id=scoped_store_id)
    return FittingEventTodayStatsResponse(total_events_today=total_events_today)


@router.get(
    "/sessions/{session_id}",
    response_model=SessionDetailResponse,
    summary="피팅 세션 상세 조회",
    description="피팅 세션의 상세 정보와 이벤트 목록을 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def get_session(
    session_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> SessionDetailResponse:
    """피팅 세션 상세를 조회한다."""
    service = FittingService(db)
    session = await service.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"세션(ID={session_id})을 찾을 수 없습니다.",
        )
    enforce_store_access(current_user, session.store_id)
    return _to_session_detail(session)


@router.get(
    "/sessions/{session_id}/events",
    response_model=list[FittingEventDTO],
    summary="세션 이벤트 목록 조회",
    description="특정 피팅 세션의 모든 피팅 이벤트를 조회한다.",
    responses={
        404: {"model": ErrorResponse, "description": "세션을 찾을 수 없음"},
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def list_session_events(
    session_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[FittingEventDTO]:
    """세션의 피팅 이벤트 목록을 조회한다."""
    service = FittingService(db)

    # 세션 존재 여부 확인
    session = await service.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"세션(ID={session_id})을 찾을 수 없습니다.",
        )

    enforce_store_access(current_user, session.store_id)

    events = await service.list_session_events(session_id)
    return [_to_event_dto(e) for e in events]


@router.post(
    "/events",
    response_model=FittingEventBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="피팅 이벤트 일괄 등록",
    description=(
        "피팅 이벤트를 일괄 등록한다. 디바이스에서 실시간으로 전송되는 피팅 결과를 저장한다."
    ),
    responses={
        409: {"model": ErrorResponse, "description": "종료된 세션에 이벤트 등록 시도"},
        422: {"model": ErrorResponse, "description": "유효성 검증 실패"},
        403: {
            "model": ErrorResponse,
            "description": "권한 부족 — admin 또는 store_manager 역할 필요",
        },
        401: {"model": ErrorResponse, "description": "인증 필요"},
    },
)
async def create_events(
    request: FittingEventBatchRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: WriteAuthorizedUser,
) -> FittingEventBatchResponse:
    """피팅 이벤트를 일괄 등록한다."""
    service = FittingService(db)

    session_ids = {e.session_id for e in request.events}

    try:
        sessions_for_access_check = await service.get_sessions_for_event_ingest(session_ids)
        for session in sessions_for_access_check.values():
            enforce_store_access(current_user, session.store_id)

        locked_sessions = await service.lock_sessions_for_event_ingest(session_ids)

        result = await service.create_events_batch(request.events, locked_sessions=locked_sessions)
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except SessionAlreadyClosedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이벤트 데이터가 무결성 제약조건을 위반했습니다.",
        ) from None

    if result["created_count"] == 0 and result["failed_count"] > 0:
        reasons = {row.get("reason") for row in result["results"]}
        if reasons == {"garment_not_found"}:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="이벤트 대상 의류를 찾을 수 없습니다.",
            )
        if "integrity_error" in reasons:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이벤트 데이터가 무결성 제약조건을 위반했습니다.",
            )

    logger.info(
        "피팅 이벤트 배치 요청이 처리되었습니다.",
        requester_id=str(current_user.id),
        session_count=len(session_ids),
        requested_count=len(request.events),
        created_count=result["created_count"],
        failed_count=result["failed_count"],
    )

    return FittingEventBatchResponse(
        created_count=result["created_count"],
        failed_count=result["failed_count"],
        events=[
            FittingEventBatchResultItem(id=r["id"], status=r["status"], reason=r.get("reason"))
            for r in result["results"]
        ],
    )
