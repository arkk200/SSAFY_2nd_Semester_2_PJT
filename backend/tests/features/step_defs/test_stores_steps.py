"""매장 및 디바이스 관리 BDD 스텝 정의.

stores.feature의 Given/When/Then 스텝을 구현한다.
공통 스텝(관리자 계정, 로그인, 응답 상태코드, items 건수)은
test_auth_steps.py, test_garments_steps.py에서 재사용한다.
"""

from uuid import uuid4

from pytest_bdd import given, parsers, scenario, then, when

from app.core.security import create_access_token, get_password_hash

# --- 시나리오 등록 ---


@scenario("../stores.feature", "매장 생성 성공")
def test_매장_생성_성공():
    pass


@scenario("../stores.feature", "매장 목록 조회 성공")
def test_매장_목록_조회():
    pass


@scenario("../stores.feature", "매장 상세 조회 성공")
def test_매장_상세_조회():
    pass


@scenario("../stores.feature", "존재하지 않는 매장 조회 실패")
def test_존재하지_않는_매장():
    pass


@scenario("../stores.feature", "매장 정보 수정 성공")
def test_매장_수정():
    pass


@scenario("../stores.feature", "디바이스 등록 성공")
def test_디바이스_등록_성공():
    pass


@scenario("../stores.feature", "중복 디바이스 코드로 등록 실패")
def test_중복_디바이스_코드():
    pass


@scenario("../stores.feature", "viewer 역할로 매장 생성 실패")
def test_viewer_매장_생성_거부():
    pass


# --- 헬퍼 ---


async def _ensure_admin_token(db_session, context):
    """관리자 토큰이 없으면 생성한다."""
    if "auth_token" not in context:
        from app.models.user import User

        user = User(
            email="store-admin@test.com",
            password_hash=get_password_hash("testpassword123"),
            full_name="매장 관리자",
            role="admin",
            is_active=True,
        )
        db_session.add(user)
        await db_session.flush()
        context["admin_user"] = user
        context["auth_token"] = create_access_token(subject=str(user.id), role="admin")


async def _create_store(db_async_client, context, name, location=None):
    """매장을 생성하고 ID를 반환한다."""
    payload = {"name": name}
    if location:
        payload["location"] = location
    response = await db_async_client.post(
        "/api/v1/stores",
        json=payload,
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    data = response.json()
    return data.get("id")


# --- Given 스텝 ---


@given("활성 상태의 관리자 계정이 존재한다")
async def 활성_관리자_계정(db_session, context):
    """Background에서 사용할 활성 관리자 계정을 보장한다."""
    await _ensure_admin_token(db_session, context)


@given("관리자로 로그인되어 있다")
async def 관리자_로그인(db_session, context):
    """관리자 토큰을 발급받은 상태를 보장한다."""
    await _ensure_admin_token(db_session, context)


@given("viewer 역할의 사용자로 로그인되어 있다")
async def viewer_로그인(db_session, context):
    """viewer 역할 사용자로 인증 토큰을 설정한다."""
    from app.models.user import User

    user = User(
        email="store-viewer@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="매장 뷰어",
        role="viewer",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    context["viewer_user"] = user
    context["auth_token"] = create_access_token(subject=str(user.id), role="viewer")


@given("매장 2건이 등록되어 있다")
async def 매장_2건_등록(db_session, db_async_client, context):
    """테스트용 매장 2건을 등록한다."""
    await _ensure_admin_token(db_session, context)
    for i in range(2):
        await _create_store(db_async_client, context, f"테스트 매장 {i + 1}")


@given(parsers.parse('"{name}" 매장이 등록되어 있다'))
async def 이름_매장_등록(db_session, db_async_client, context, name):
    """지정된 이름의 매장을 등록한다."""
    await _ensure_admin_token(db_session, context)
    store_id = await _create_store(db_async_client, context, name, location="서울시 테스트구")
    context["store_id"] = store_id


@given(parsers.parse('해당 매장에 디바이스 코드 "{device_code}"이 이미 등록되어 있다'))
async def 디바이스_이미_등록(db_async_client, context, device_code):
    """해당 매장에 디바이스를 미리 등록한다."""
    store_id = context["store_id"]
    await db_async_client.post(
        f"/api/v1/stores/{store_id}/devices",
        json={"device_code": device_code, "gpu_model": "RTX 4060"},
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )


# --- When 스텝 ---


@when("유효한 매장 정보로 생성을 요청한다")
async def 매장_생성_요청(db_session, db_async_client, context):
    """유효한 매장 페이로드로 생성 API를 호출한다."""
    await _ensure_admin_token(db_session, context)
    response = await db_async_client.post(
        "/api/v1/stores",
        json={"name": "신규 테스트 매장", "location": "서울시 강남구"},
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when("매장 목록을 조회한다")
async def 매장_목록_조회(db_async_client, context):
    """매장 목록 API를 호출한다."""
    response = await db_async_client.get(
        "/api/v1/stores",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when("해당 매장 상세를 조회한다")
async def 매장_상세_조회(db_async_client, context):
    """매장 상세 API를 호출한다."""
    store_id = context["store_id"]
    response = await db_async_client.get(
        f"/api/v1/stores/{store_id}",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when("존재하지 않는 매장 ID로 상세를 조회한다")
async def 없는_매장_조회(db_async_client, context):
    """존재하지 않는 UUID로 매장 상세 API를 호출한다."""
    fake_id = str(uuid4())
    response = await db_async_client.get(
        f"/api/v1/stores/{fake_id}",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('매장 이름을 "{new_name}"으로 수정한다'))
async def 매장_수정(db_async_client, context, new_name):
    """매장 수정 API를 호출한다."""
    store_id = context["store_id"]
    response = await db_async_client.put(
        f"/api/v1/stores/{store_id}",
        json={"name": new_name},
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('디바이스 코드 "{device_code}"로 디바이스를 등록한다'))
async def 디바이스_등록(db_async_client, context, device_code):
    """디바이스 등록 API를 호출한다."""
    store_id = context["store_id"]
    response = await db_async_client.post(
        f"/api/v1/stores/{store_id}/devices",
        json={"device_code": device_code, "gpu_model": "RTX 4060"},
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


# --- Then 스텝 ---


@then(parsers.parse("응답 상태코드가 {status_code:d}이어야 한다"))
def 응답_상태코드_확인(context, status_code):
    """HTTP 응답 상태코드를 검증한다."""
    assert context["response"].status_code == status_code


@then(parsers.parse("응답의 items에 {count:d}건이 포함되어야 한다"))
def items_개수_확인(context, count):
    """응답의 items 배열 길이를 검증한다."""
    data = context["response"].json()
    assert len(data["items"]) == count


@then("응답에 매장 ID와 이름이 포함되어야 한다")
def 매장_ID_이름_확인(context):
    """응답에 id와 name 필드가 있는지 검증한다."""
    data = context["response"].json()
    assert "id" in data
    assert "name" in data


@then("응답에 디바이스 목록과 통계가 포함되어야 한다")
def 디바이스_목록_통계_확인(context):
    """응답에 devices 배열과 stats 객체가 있는지 검증한다."""
    data = context["response"].json()
    assert "devices" in data
    assert isinstance(data["devices"], list)
    assert "stats" in data


@then(parsers.parse('응답의 name이 "{expected_name}"이어야 한다'))
def 이름_확인(context, expected_name):
    """응답의 name 필드를 검증한다."""
    data = context["response"].json()
    assert data["name"] == expected_name


@then("응답에 디바이스 ID와 코드가 포함되어야 한다")
def 디바이스_ID_코드_확인(context):
    """응답에 id와 device_code 필드가 있는지 검증한다."""
    data = context["response"].json()
    assert "id" in data
    assert "device_code" in data
