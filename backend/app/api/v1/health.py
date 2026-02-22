"""헬스 체크 엔드포인트.

서버 상태 확인 및 모니터링 도구 연동에 사용된다.
"""

from fastapi import APIRouter

router = APIRouter(tags=["시스템"])


@router.get(
    "/health",
    summary="서버 상태 확인",
    description="서버의 실행 상태와 버전 정보를 반환한다. 모니터링 도구 연동에 사용된다.",
)
async def health_check() -> dict:
    """서버 상태를 확인한다.

    Returns:
        상태 정보 딕셔너리
    """
    return {"status": "ok", "version": "0.1.0"}
