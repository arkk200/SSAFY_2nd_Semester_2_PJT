"""피팅 세션/이벤트 BDD 스텝 정의.

fitting.feature의 Given/When/Then 스텝을 구현한다.
"""

import uuid

from pytest_bdd import given, parsers, scenario, then, when

from app.core.security import create_access_token, get_password_hash

# --- 시나리오 등록 ---


@scenario("../fitting.feature", "피팅 세션 시작 성공")
def test_세션_시작_성공():
    pass


@scenario("../fitting.feature", "존재하지 않는 디바이스로 세션 시작 실패")
def test_없는_디바이스_세션():
    pass


@scenario("../fitting.feature", "동일 디바이스에서 중복 세션 시작 실패")
def test_중복_세션():
    pass


@scenario("../fitting.feature", "피팅 세션 종료 성공")
def test_세션_종료_성공():
    pass


@scenario("../fitting.feature", "이미 종료된 세션 종료 요청 실패")
def test_이미_종료된_세션():
    pass


@scenario("../fitting.feature", "피팅 세션 목록 조회 성공")
def test_세션_목록_조회():
    pass


@scenario("../fitting.feature", "매장별 피팅 세션 필터링")
def test_매장별_필터링():
    pass


@scenario("../fitting.feature", "피팅 세션 상세 조회 성공")
def test_세션_상세_조회():
    pass


@scenario("../fitting.feature", "존재하지 않는 세션 상세 조회 실패")
def test_없는_세션_조회():
    pass


@scenario("../fitting.feature", "피팅 이벤트 일괄 등록 성공")
def test_이벤트_등록_성공():
    pass


@scenario("../fitting.feature", "종료된 세션에 이벤트 등록 실패")
def test_종료된_세션_이벤트():
    pass


@scenario("../fitting.feature", "세션 이벤트 목록 조회 성공")
def test_이벤트_목록_조회():
    pass


# --- 헬퍼 ---


async def _ensure_admin(db_session, context):
    """관리자 계정이 없으면 생성하고 토큰을 발급한다."""
    if "auth_token" not in context:
        from app.models.user import User

        user = User(
            email="fitting-admin@test.com",
            password_hash=get_password_hash("testpassword123"),
            full_name="피팅 관리자",
            role="admin",
            is_active=True,
        )
        db_session.add(user)
        await db_session.flush()
        context["admin_user"] = user
        context["auth_token"] = create_access_token(subject=str(user.id), role="admin")


async def _ensure_store_and_device(db_session, context):
    """테스트 매장/디바이스가 없으면 생성한다."""
    if "store" not in context:
        from app.models.store import Device, Store

        store = Store(name="테스트 매장", location="서울", status="active")
        db_session.add(store)
        await db_session.flush()
        context["store"] = store

        device = Device(store_id=store.id, device_code="MIRROR-TST-01", status="online")
        db_session.add(device)
        await db_session.flush()
        context["device"] = device


async def _ensure_garment_with_size(db_session, context):
    """테스트 의류와 사이즈가 없으면 생성한다."""
    if "garment" not in context:
        from app.models.garment import Garment, GarmentSize

        garment = Garment(
            sku_code="TST-FIT-001",
            brand="테스트",
            category="tshirt",
            name="테스트 티셔츠",
            status="active",
        )
        db_session.add(garment)
        await db_session.flush()

        size = GarmentSize(
            garment_id=garment.id,
            size_label="M",
            chest_cm=100,
            shoulder_cm=45,
            waist_cm=90,
            sleeve_cm=60,
            length_cm=70,
        )
        db_session.add(size)
        await db_session.flush()

        context["garment"] = garment
        context["garment_size"] = size


def _auth_header(context) -> dict:
    """인증 헤더를 반환한다."""
    return {"Authorization": f"Bearer {context['auth_token']}"}


def _make_event_payload(context, sku_label: str = "M") -> dict:
    """피팅 이벤트 생성 페이로드를 반환한다."""
    return {
        "session_id": str(context["active_session_id"]),
        "garment_id": str(context["garment"].id),
        "selected_size": sku_label,
        "fit_class": "regular",
        "fit_scores": {
            "chest": 0.85,
            "shoulder": 0.92,
            "waist": 0.78,
            "sleeve": 0.88,
        },
        "confidence": 0.90,
        "recommendation": "M",
    }


# --- Given 스텝 (Background) ---


@given("활성 상태의 관리자 계정이 존재한다")
async def 활성_관리자_계정(db_session, context):
    """테스트용 관리자 계정을 생성한다."""
    await _ensure_admin(db_session, context)


@given("관리자로 로그인되어 있다")
async def 관리자_로그인(db_session, context):
    """관리자 토큰을 보장한다."""
    await _ensure_admin(db_session, context)


@given("테스트 매장과 디바이스가 존재한다")
async def 매장_디바이스_생성(db_session, context):
    """테스트 매장과 디바이스를 생성한다."""
    await _ensure_store_and_device(db_session, context)


@given("테스트 의류와 사이즈가 존재한다")
async def 의류_사이즈_생성(db_session, context):
    """테스트 의류와 사이즈를 생성한다."""
    await _ensure_garment_with_size(db_session, context)


@given("해당 디바이스에서 활성 세션이 진행 중이다")
async def 활성_세션_존재(db_async_client, context):
    """해당 디바이스에서 활성 세션을 미리 생성한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(context["device"].id),
        },
        headers=_auth_header(context),
    )
    data = response.json()
    context["active_session_id"] = data["id"]


@given("활성 피팅 세션이 존재한다")
async def 활성_피팅_세션(db_async_client, context):
    """활성 피팅 세션을 생성한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(context["device"].id),
        },
        headers=_auth_header(context),
    )
    data = response.json()
    context["active_session_id"] = data["id"]


@given("종료된 피팅 세션이 존재한다")
async def 종료된_피팅_세션(db_async_client, context):
    """세션을 생성하고 즉시 종료한다."""
    # 세션 생성
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(context["device"].id),
        },
        headers=_auth_header(context),
    )
    data = response.json()
    session_id = data["id"]
    context["closed_session_id"] = session_id

    # 세션 종료
    await db_async_client.post(
        f"/api/v1/fitting/sessions/{session_id}/close",
        json={"avg_fps": 25.0, "p95_latency_ms": 45.0, "error_count": 0},
        headers=_auth_header(context),
    )


@given("피팅 세션 3건이 존재한다")
async def 세션_3건_생성(db_session, context):
    """서로 다른 디바이스로 세션 3건을 생성한다."""
    from app.models.fitting import FittingSession
    from app.models.store import Device

    store = context["store"]

    for i in range(3):
        device = Device(
            store_id=store.id,
            device_code=f"MIRROR-LIST-{i:02d}",
            status="online",
        )
        db_session.add(device)
        await db_session.flush()

        session = FittingSession(store_id=store.id, device_id=device.id)
        db_session.add(session)

    await db_session.flush()


@given("서로 다른 매장의 피팅 세션이 각각 존재한다")
async def 다른_매장_세션(db_session, context):
    """두 매장에 각각 세션을 생성한다."""
    from app.models.fitting import FittingSession
    from app.models.store import Device, Store

    # 첫 번째 매장 (기존 매장 사용)
    store1 = context["store"]
    device1 = context["device"]

    session1 = FittingSession(store_id=store1.id, device_id=device1.id)
    db_session.add(session1)
    context["filter_store_id"] = str(store1.id)

    # 두 번째 매장
    store2 = Store(name="다른 매장", location="부산", status="active")
    db_session.add(store2)
    await db_session.flush()

    device2 = Device(store_id=store2.id, device_code="MIRROR-OTHER-01", status="online")
    db_session.add(device2)
    await db_session.flush()

    session2 = FittingSession(store_id=store2.id, device_id=device2.id)
    db_session.add(session2)
    await db_session.flush()


@given("이벤트가 포함된 활성 피팅 세션이 존재한다")
async def 이벤트_포함_세션(db_session, context):
    """세션과 이벤트를 ORM으로 직접 생성한다."""
    from app.models.fitting import FittingEvent, FittingSession
    from app.models.store import Device

    store = context["store"]

    # 이 시나리오 전용 디바이스
    device = Device(
        store_id=store.id,
        device_code=f"MIRROR-EVT-{uuid.uuid4().hex[:6]}",
        status="online",
    )
    db_session.add(device)
    await db_session.flush()

    session = FittingSession(store_id=store.id, device_id=device.id)
    db_session.add(session)
    await db_session.flush()

    garment = context["garment"]
    event = FittingEvent(
        session_id=session.id,
        garment_id=garment.id,
        selected_size="M",
        fit_class="regular",
        fit_scores={"chest": 0.85, "shoulder": 0.92, "waist": 0.78, "sleeve": 0.88},
        confidence=0.90,
        recommendation="M",
    )
    db_session.add(event)
    await db_session.flush()

    context["active_session_id"] = str(session.id)
    context["session_device"] = device


# --- When 스텝 ---


@when("유효한 매장과 디바이스로 피팅 세션 시작을 요청한다")
async def 세션_시작_요청(db_async_client, context):
    """유효한 매장/디바이스로 세션 시작 API를 호출한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(context["device"].id),
        },
        headers=_auth_header(context),
    )
    context["response"] = response


@when("존재하지 않는 디바이스 ID로 피팅 세션 시작을 요청한다")
async def 없는_디바이스_세션_시작(db_async_client, context):
    """존재하지 않는 디바이스 ID로 세션 시작을 요청한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(uuid.uuid4()),
        },
        headers=_auth_header(context),
    )
    context["response"] = response


@when("같은 디바이스로 피팅 세션 시작을 요청한다")
async def 같은_디바이스_세션_시작(db_async_client, context):
    """이미 활성 세션이 있는 디바이스로 세션 시작을 요청한다."""
    response = await db_async_client.post(
        "/api/v1/fitting/sessions",
        json={
            "store_id": str(context["store"].id),
            "device_id": str(context["device"].id),
        },
        headers=_auth_header(context),
    )
    context["response"] = response


@when("성능 메트릭과 함께 세션 종료를 요청한다")
async def 세션_종료_요청(db_async_client, context):
    """활성 세션을 종료한다."""
    session_id = context["active_session_id"]
    response = await db_async_client.post(
        f"/api/v1/fitting/sessions/{session_id}/close",
        json={"avg_fps": 25.0, "p95_latency_ms": 45.2, "error_count": 1},
        headers=_auth_header(context),
    )
    context["response"] = response


@when("해당 세션의 종료를 요청한다")
async def 종료된_세션_종료_요청(db_async_client, context):
    """이미 종료된 세션의 종료를 요청한다."""
    session_id = context["closed_session_id"]
    response = await db_async_client.post(
        f"/api/v1/fitting/sessions/{session_id}/close",
        json={},
        headers=_auth_header(context),
    )
    context["response"] = response


@when("피팅 세션 목록을 조회한다")
async def 세션_목록_조회(db_async_client, context):
    """세션 목록 API를 호출한다."""
    response = await db_async_client.get(
        "/api/v1/fitting/sessions",
        headers=_auth_header(context),
    )
    context["response"] = response


@when("특정 매장 ID로 세션 목록을 필터링한다")
async def 매장_필터_조회(db_async_client, context):
    """매장 ID로 세션 목록을 필터링한다."""
    response = await db_async_client.get(
        "/api/v1/fitting/sessions",
        params={"store_id": context["filter_store_id"]},
        headers=_auth_header(context),
    )
    context["response"] = response


@when("해당 세션의 상세를 조회한다")
async def 세션_상세_조회(db_async_client, context):
    """세션 상세 API를 호출한다."""
    session_id = context["active_session_id"]
    response = await db_async_client.get(
        f"/api/v1/fitting/sessions/{session_id}",
        headers=_auth_header(context),
    )
    context["response"] = response


@when("존재하지 않는 세션 ID로 상세를 조회한다")
async def 없는_세션_조회(db_async_client, context):
    """존재하지 않는 세션 ID로 상세 API를 호출한다."""
    response = await db_async_client.get(
        f"/api/v1/fitting/sessions/{uuid.uuid4()}",
        headers=_auth_header(context),
    )
    context["response"] = response


@when("유효한 피팅 이벤트 2건을 일괄 등록한다")
async def 이벤트_2건_등록(db_async_client, context):
    """피팅 이벤트 2건을 배치 등록한다."""
    events = [_make_event_payload(context), _make_event_payload(context)]
    response = await db_async_client.post(
        "/api/v1/fitting/events",
        json={"events": events},
        headers=_auth_header(context),
    )
    context["response"] = response


@when("해당 세션에 피팅 이벤트를 등록한다")
async def 종료된_세션_이벤트_등록(db_async_client, context):
    """종료된 세션에 이벤트 등록을 시도한다."""
    event = {
        "session_id": str(context["closed_session_id"]),
        "garment_id": str(context["garment"].id),
        "selected_size": "M",
        "fit_class": "regular",
        "fit_scores": {"chest": 0.85, "shoulder": 0.92, "waist": 0.78, "sleeve": 0.88},
        "confidence": 0.90,
    }
    response = await db_async_client.post(
        "/api/v1/fitting/events",
        json={"events": [event]},
        headers=_auth_header(context),
    )
    context["response"] = response


@when("해당 세션의 이벤트 목록을 조회한다")
async def 이벤트_목록_조회(db_async_client, context):
    """세션 이벤트 목록 API를 호출한다."""
    session_id = context["active_session_id"]
    response = await db_async_client.get(
        f"/api/v1/fitting/sessions/{session_id}/events",
        headers=_auth_header(context),
    )
    context["response"] = response


# --- Then 스텝 ---


@then(parsers.parse("응답 상태코드가 {status_code:d}이어야 한다"))
def 응답_상태코드_확인(context, status_code):
    """HTTP 응답 상태코드를 검증한다."""
    assert context["response"].status_code == status_code, (
        f"예상 상태코드={status_code}, "
        f"실제={context['response'].status_code}, "
        f"본문={context['response'].text[:200]}"
    )


@then("응답에 세션 ID와 시작 시각이 포함되어야 한다")
def 세션_ID_시작시각_확인(context):
    """응답에 id와 started_at이 존재하는지 검증한다."""
    data = context["response"].json()
    assert "id" in data
    assert "started_at" in data


@then("세션의 ended_at이 null이어야 한다")
def ended_at_null_확인(context):
    """ended_at이 null인지 검증한다."""
    data = context["response"].json()
    assert data["ended_at"] is None


@then("응답에 종료 시각과 지속 시간이 포함되어야 한다")
def 종료시각_지속시간_확인(context):
    """ended_at과 duration_seconds가 존재하는지 검증한다."""
    data = context["response"].json()
    assert data["ended_at"] is not None
    assert "duration_seconds" in data
    assert data["duration_seconds"] >= 0


@then("응답에 이벤트 수가 포함되어야 한다")
def 이벤트_수_확인(context):
    """event_count 필드를 검증한다."""
    data = context["response"].json()
    assert "event_count" in data
    assert data["event_count"] >= 0


@then(parsers.parse("응답의 items에 {count:d}건이 포함되어야 한다"))
def items_개수_확인(context, count):
    """응답의 items 배열 길이를 검증한다."""
    data = context["response"].json()
    assert len(data["items"]) == count


@then("각 세션에 매장명과 디바이스 코드가 포함되어야 한다")
def 매장명_디바이스코드_확인(context):
    """세션 목록의 각 항목에 매장명과 디바이스 코드가 있는지 검증한다."""
    data = context["response"].json()
    for item in data["items"]:
        assert "store_name" in item
        assert "device_code" in item


@then("응답의 items에 해당 매장 세션만 포함되어야 한다")
def 매장_필터_확인(context):
    """필터된 결과가 해당 매장 세션만 포함하는지 검증한다."""
    data = context["response"].json()
    expected_store_id = context["filter_store_id"]
    for item in data["items"]:
        assert item["store_id"] == expected_store_id


@then("응답에 세션 정보와 이벤트 목록이 포함되어야 한다")
def 세션_상세_확인(context):
    """세션 상세 응답에 events 배열이 포함되는지 검증한다."""
    data = context["response"].json()
    assert "id" in data
    assert "events" in data
    assert isinstance(data["events"], list)
    assert len(data["events"]) > 0


@then(parsers.parse("생성된 이벤트 수가 {count:d}이어야 한다"))
def 생성_이벤트_수_확인(context, count):
    """배치 응답의 created_count를 검증한다."""
    data = context["response"].json()
    assert data["created_count"] == count


@then(parsers.parse("실패한 이벤트 수가 {count:d}이어야 한다"))
def 실패_이벤트_수_확인(context, count):
    """배치 응답의 failed_count를 검증한다."""
    data = context["response"].json()
    assert data["failed_count"] == count


@then("각 이벤트에 핏 점수와 핏 분류가 포함되어야 한다")
def 이벤트_핏_정보_확인(context):
    """이벤트 목록의 각 항목에 fit_scores와 fit_class가 있는지 검증한다."""
    data = context["response"].json()
    for event in data:
        assert "fit_scores" in event
        assert "fit_class" in event
        scores = event["fit_scores"]
        assert "chest" in scores
        assert "shoulder" in scores
        assert "waist" in scores
        assert "sleeve" in scores
