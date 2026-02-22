"""인증 의존성 모듈 단위 테스트."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from app.core.deps import (
    enforce_store_access,
    get_current_user,
    resolve_store_scope_filter,
)


def _build_user(role: str, store_id: UUID | None) -> SimpleNamespace:
    """권한 테스트용 사용자 객체를 생성한다."""
    return SimpleNamespace(
        id=uuid4(),
        role=role,
        store_id=store_id,
    )


@pytest.mark.asyncio
async def test_get_current_user는_비정상_sub_클레임을_401로_거부해야_한다(monkeypatch) -> None:
    """토큰 sub가 UUID 형식이 아니면 DB 조회 전에 401을 반환해야 한다."""
    db = AsyncMock()

    def _fake_verify_token(_: str) -> dict[str, str]:
        return {"sub": "not-a-valid-uuid", "type": "access"}

    monkeypatch.setattr("app.core.deps.verify_token", _fake_verify_token)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token="dummy-token", db=db)

    assert exc_info.value.status_code == 401
    db.execute.assert_not_called()


def test_viewer는_store_id가_null이면_요청_매장_필터를_그대로_사용해야_한다() -> None:
    """viewer(store_id=null)는 전체 조회 또는 요청 필터를 사용할 수 있어야 한다."""
    viewer = _build_user(role="viewer", store_id=None)
    requested_store_id = uuid4()

    assert resolve_store_scope_filter(viewer, requested_store_id) == requested_store_id
    assert resolve_store_scope_filter(viewer, None) is None


def test_store_manager는_store_id가_null이면_매장_필터_요청이_차단되어야_한다() -> None:
    """store_manager는 store_id가 없으면 목록 조회 자체가 거부되어야 한다."""
    manager = _build_user(role="store_manager", store_id=None)

    with pytest.raises(HTTPException) as exc_info:
        resolve_store_scope_filter(manager, None)

    assert exc_info.value.status_code == 403


def test_viewer는_store_id가_null이어도_상세_접근이_허용되어야_한다() -> None:
    """viewer(store_id=null)는 읽기 전용 상세 조회를 수행할 수 있어야 한다."""
    viewer = _build_user(role="viewer", store_id=None)

    enforce_store_access(viewer, uuid4())


def test_store_manager는_다른_매장_상세_접근이_차단되어야_한다() -> None:
    """store_manager는 자신의 매장이 아닌 상세 조회를 할 수 없어야 한다."""
    manager = _build_user(role="store_manager", store_id=uuid4())

    with pytest.raises(HTTPException) as exc_info:
        enforce_store_access(manager, uuid4())

    assert exc_info.value.status_code == 403
