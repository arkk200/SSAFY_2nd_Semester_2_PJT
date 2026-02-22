"""동시성 및 부하 테스트.

10건 동시 요청 정합성, 대량 페이지네이션 성능,
API 평균 응답시간을 검증한다.

성능 테스트(@pytest.mark.performance)는 CI 환경에서 건너뛸 수 있다:
    pytest -m "not performance"
"""

import asyncio
import time

import pytest

from app.core.security import create_access_token, get_password_hash
from app.models.garment import Garment, GarmentSize
from app.models.store import Device, Store
from app.models.user import User

# --- 헬퍼 ---


async def _setup_infra(db_session) -> tuple[str, str, str, str]:
    """동시성 테스트에 필요한 매장/디바이스/의류/관리자 데이터를 생성한다."""
    store = Store(name="동시성 테스트 매장", location="서울", status="active")
    db_session.add(store)
    await db_session.flush()

    device = Device(store_id=store.id, device_code="MIRROR-LOAD-01", status="online")
    db_session.add(device)

    garment = Garment(
        sku_code="LOAD-TEST-001",
        brand="AUTOFIT",
        category="tshirt",
        name="부하 테스트 의류",
        status="active",
    )
    db_session.add(garment)
    await db_session.flush()

    garment_size = GarmentSize(
        garment_id=garment.id,
        size_label="M",
        chest_cm=100,
        shoulder_cm=45,
        waist_cm=90,
        sleeve_cm=60,
        length_cm=70,
    )
    db_session.add(garment_size)

    admin = User(
        email="load-admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="부하 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()

    token = create_access_token(subject=str(admin.id), role="admin")
    return str(store.id), str(device.id), str(garment.id), token


def _build_event_payload(session_id: str, garment_id: str, index: int = 0) -> dict:
    """유효한 피팅 이벤트 페이로드를 생성한다."""
    return {
        "session_id": session_id,
        "garment_id": garment_id,
        "selected_size": "M",
        "fit_class": "regular",
        "fit_scores": {
            "chest": round(0.7 + index * 0.01, 2),
            "shoulder": 0.85,
            "waist": 0.78,
            "sleeve": 0.88,
        },
        "confidence": 0.9,
        "recommendation": "M",
    }


# --- 동시성 테스트 ---


@pytest.mark.asyncio
async def test_동시_매장_생성_10건_정합성(db_session, db_async_client) -> None:
    """10건의 매장 생성 요청을 동시에 보내도 모두 정상 생성되어야 한다."""
    admin = User(
        email="concurrent-admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="동시성 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()
    token = create_access_token(subject=str(admin.id), role="admin")

    async def create_store(index: int):
        return await db_async_client.post(
            "/api/v1/stores",
            json={"name": f"동시 매장 {index}", "location": f"지역 {index}"},
            headers={"Authorization": f"Bearer {token}"},
        )

    tasks = [asyncio.create_task(create_store(i)) for i in range(10)]
    responses = await asyncio.gather(*tasks)

    # 10건 모두 201 Created
    success_count = sum(1 for r in responses if r.status_code == 201)
    failed = [r.status_code for r in responses if r.status_code != 201]
    assert success_count == 10, f"성공 {success_count}/10, 실패: {failed}"

    # 생성된 매장 ID가 모두 고유해야 한다
    store_ids = [r.json()["id"] for r in responses if r.status_code == 201]
    assert len(set(store_ids)) == 10, "중복 ID가 발생했습니다."


@pytest.mark.asyncio
async def test_동시_이벤트_등록_10건_데이터_정합성(db_session, db_async_client) -> None:
    """10건의 피팅 이벤트 등록을 동시에 보내도 데이터 정합성이 유지되어야 한다."""
    store_id, device_id, garment_id, token = await _setup_infra(db_session)

    # 세션 생성
    resp = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={"store_id": store_id, "device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    session_id = resp.json()["id"]

    async def create_event(index: int):
        payload = _build_event_payload(session_id, garment_id, index)
        return await db_async_client.post(
            "/api/v1/fitting/events",
            json={"events": [payload]},
            headers={"Authorization": f"Bearer {token}"},
        )

    tasks = [asyncio.create_task(create_event(i)) for i in range(10)]
    responses = await asyncio.gather(*tasks)

    # 모든 요청이 성공해야 한다
    success_count = sum(1 for r in responses if r.status_code == 201)
    assert success_count == 10, f"성공 {success_count}/10"

    # 등록된 이벤트 총합 확인
    total_created = sum(r.json()["created_count"] for r in responses if r.status_code == 201)
    assert total_created == 10

    # 세션 상세에서 이벤트 조회
    events_resp = await db_async_client.get(
        f"/api/v1/fitting/sessions/{session_id}/events",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert events_resp.status_code == 200
    events = events_resp.json()
    assert len(events) == 10, f"저장된 이벤트: {len(events)}/10"


@pytest.mark.asyncio
async def test_동시_의류_목록_조회_10건_일관성(db_session, db_async_client) -> None:
    """10건의 동시 목록 조회 요청이 일관된 결과를 반환해야 한다."""
    admin = User(
        email="list-concurrent@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="조회 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()
    token = create_access_token(subject=str(admin.id), role="admin")

    # 의류 5건 등록
    for i in range(5):
        garment = Garment(
            sku_code=f"CONCURRENT-{i:03d}",
            brand="AUTOFIT",
            category="tshirt",
            name=f"동시 의류 {i}",
            status="active",
        )
        db_session.add(garment)
    await db_session.flush()

    async def fetch_list():
        return await db_async_client.get(
            "/api/v1/garments",
            headers={"Authorization": f"Bearer {token}"},
        )

    tasks = [asyncio.create_task(fetch_list()) for _ in range(10)]
    responses = await asyncio.gather(*tasks)

    # 모든 응답이 200이어야 한다
    for r in responses:
        assert r.status_code == 200

    # 모든 응답의 total이 동일해야 한다 (일관성)
    totals = [r.json()["total"] for r in responses]
    assert len(set(totals)) == 1, f"일관성 위반: {totals}"
    assert totals[0] >= 5


# --- 대량 데이터 페이지네이션 성능 테스트 ---


@pytest.mark.asyncio
@pytest.mark.performance
async def test_의류_100건_페이지네이션_성능(db_session, db_async_client) -> None:
    """100건의 의류를 페이지네이션하여 전체 조회 시 p95 응답시간이 200ms 이내여야 한다."""
    admin = User(
        email="pagination-admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="페이지네이션 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()
    token = create_access_token(subject=str(admin.id), role="admin")

    # 100건의 의류 등록
    for i in range(100):
        garment = Garment(
            sku_code=f"PAGE-{i:04d}",
            brand="AUTOFIT",
            category="tshirt",
            name=f"페이지 의류 {i}",
            status="active",
        )
        db_session.add(garment)
    await db_session.flush()

    # 페이지별 순차 조회 (offset 0, 50)
    durations: list[float] = []

    for offset in range(0, 100, 50):
        start = time.monotonic()
        resp = await db_async_client.get(
            "/api/v1/garments",
            params={"offset": offset, "limit": 50},
            headers={"Authorization": f"Bearer {token}"},
        )
        elapsed = time.monotonic() - start
        durations.append(elapsed)

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 100
        assert len(data["items"]) == 50

    # 평균 응답시간 200ms 이내
    avg_ms = sum(durations) / len(durations) * 1000
    assert avg_ms < 200, f"평균 응답시간 {avg_ms:.1f}ms > 200ms"


@pytest.mark.asyncio
async def test_세션_대량_조회_페이지네이션(db_session, db_async_client) -> None:
    """50건의 피팅 세션 페이지네이션이 정상 동작해야 한다."""
    store_id, device_id, _, token = await _setup_infra(db_session)

    # 50건의 세션 생성 (디바이스 50개 필요)
    created_session_ids: list[str] = []
    for i in range(50):
        device = Device(
            store_id=store_id,
            device_code=f"MIRROR-BATCH-{i:03d}",
            status="online",
        )
        db_session.add(device)
        await db_session.flush()

        resp = await db_async_client.post(
            "/api/v1/fitting/sessions",
            json={"store_id": store_id, "device_id": str(device.id)},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201, f"세션 {i} 생성 실패: {resp.text}"
        created_session_ids.append(resp.json()["id"])

    # 첫 페이지 조회
    resp = await db_async_client.get(
        "/api/v1/fitting/sessions",
        params={"limit": 20, "offset": 0},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 50
    assert len(data["items"]) == 20
    assert data["has_next"] is True


# --- API 응답시간 측정 ---


@pytest.mark.asyncio
@pytest.mark.performance
async def test_API_응답시간_측정(db_session, db_async_client) -> None:
    """주요 API 엔드포인트의 평균 응답시간이 200ms 이내여야 한다."""
    admin = User(
        email="latency-admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="지연 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    await db_session.flush()
    token = create_access_token(subject=str(admin.id), role="admin")
    headers = {"Authorization": f"Bearer {token}"}

    endpoints = [
        ("GET", "/api/v1/stores", None),
        ("GET", "/api/v1/garments", None),
        ("GET", "/api/v1/fitting/sessions", None),
    ]

    for method, url, body in endpoints:
        durations: list[float] = []
        for _ in range(5):
            start = time.monotonic()
            if method == "GET":
                resp = await db_async_client.get(url, headers=headers)
            else:
                resp = await db_async_client.post(url, json=body, headers=headers)
            elapsed = time.monotonic() - start
            durations.append(elapsed)

            assert resp.status_code == 200, f"{method} {url} 실패: {resp.status_code}"

        # 정렬 후 p95 계산
        sorted_durations = sorted(durations)
        p95_index = int(len(sorted_durations) * 0.95)
        p95_ms = sorted_durations[min(p95_index, len(sorted_durations) - 1)] * 1000

        assert p95_ms < 200, f"{method} {url} p95={p95_ms:.1f}ms > 200ms"
