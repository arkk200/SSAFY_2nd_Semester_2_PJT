"""의류 관리 BDD 스텝 정의.

garments.feature의 Given/When/Then 스텝을 구현한다.
"""

from pytest_bdd import given, parsers, scenario, then, when

from app.core.security import create_access_token, get_password_hash

# --- 시나리오 등록 ---


@scenario("../garments.feature", "의류 등록 성공")
def test_의류_등록_성공():
    pass


@scenario("../garments.feature", "중복 SKU로 의류 등록 실패")
def test_중복_SKU():
    pass


@scenario("../garments.feature", "의류 목록 조회 성공")
def test_의류_목록_조회():
    pass


@scenario("../garments.feature", "카테고리별 의류 목록 필터링")
def test_카테고리_필터링():
    pass


@scenario("../garments.feature", "SKU로 의류 상세 조회 성공")
def test_SKU_상세_조회():
    pass


@scenario("../garments.feature", "존재하지 않는 SKU로 조회 실패")
def test_존재하지_않는_SKU():
    pass


@scenario("../garments.feature", "의류 소프트 삭제 성공")
def test_소프트_삭제():
    pass


@scenario("../garments.feature", "viewer 역할로 의류 등록 실패")
def test_viewer_등록_거부():
    pass


# --- 헬퍼 ---


def _make_garment_payload(sku: str = "TST-001", category: str = "tshirt") -> dict:
    """의류 등록 요청 페이로드를 생성한다."""
    return {
        "sku_code": sku,
        "brand": "테스트브랜드",
        "category": category,
        "name": f"테스트 의류 {sku}",
        "sizes": [
            {
                "size_label": "M",
                "chest_cm": "100.00",
                "shoulder_cm": "45.00",
                "waist_cm": "90.00",
                "sleeve_cm": "60.00",
                "length_cm": "70.00",
            }
        ],
    }


async def _create_admin_and_login(db_session, context):
    """관리자 계정 생성 및 토큰 발급 헬퍼."""
    from app.models.user import User

    if "auth_token" not in context:
        user = User(
            email="garment-admin@test.com",
            password_hash=get_password_hash("testpassword123"),
            full_name="의류 관리자",
            role="admin",
            is_active=True,
        )
        db_session.add(user)
        await db_session.flush()
        context["admin_user"] = user
        context["auth_token"] = create_access_token(subject=str(user.id), role="admin")


# --- Given 스텝 (Background 포함) ---


@given("관리자로 로그인되어 있다")
async def 관리자_로그인(db_session, context):
    """관리자 토큰을 생성한다."""
    await _create_admin_and_login(db_session, context)


@given("활성 상태의 관리자 계정이 존재한다")
async def 활성_관리자_계정(db_session, context):
    """Background에서 사용할 활성 관리자 계정을 보장한다."""
    await _create_admin_and_login(db_session, context)


@given(parsers.parse('SKU "{sku}"인 의류가 이미 존재한다'))
async def SKU_의류_존재(db_async_client, context, sku):
    """지정된 SKU의 의류를 미리 등록한다."""
    payload = _make_garment_payload(sku=sku)
    await db_async_client.post(
        "/api/v1/garments",
        json=payload,
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )


@given(parsers.parse('SKU "{sku}"인 의류가 등록되어 있다'))
async def SKU_의류_등록(db_async_client, context, sku):
    """지정된 SKU의 의류를 미리 등록한다."""
    payload = _make_garment_payload(sku=sku)
    response = await db_async_client.post(
        "/api/v1/garments",
        json=payload,
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["garment_id"] = response.json()["id"]


@given("의류 3건이 등록되어 있다")
async def 의류_3건_등록(db_async_client, context):
    """테스트용 의류 3건을 등록한다."""
    for i in range(3):
        payload = _make_garment_payload(sku=f"TST-LIST-{i:03d}")
        await db_async_client.post(
            "/api/v1/garments",
            json=payload,
            headers={"Authorization": f"Bearer {context['auth_token']}"},
        )


@given(parsers.parse('카테고리 "{cat1}" 의류 {n1:d}건과 "{cat2}" 의류 {n2:d}건이 등록되어 있다'))
async def 카테고리별_의류_등록(db_async_client, context, cat1, n1, cat2, n2):
    """카테고리별 의류를 등록한다."""
    for i in range(n1):
        payload = _make_garment_payload(sku=f"TST-{cat1.upper()}-{i:03d}", category=cat1)
        await db_async_client.post(
            "/api/v1/garments",
            json=payload,
            headers={"Authorization": f"Bearer {context['auth_token']}"},
        )
    for i in range(n2):
        payload = _make_garment_payload(sku=f"TST-{cat2.upper()}-{i:03d}", category=cat2)
        await db_async_client.post(
            "/api/v1/garments",
            json=payload,
            headers={"Authorization": f"Bearer {context['auth_token']}"},
        )


@given("viewer 역할의 사용자로 로그인되어 있다")
async def viewer_로그인(db_session, context):
    """viewer 역할 사용자 생성 및 토큰 발급."""
    from app.models.user import User

    user = User(
        email="viewer@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="뷰어 사용자",
        role="viewer",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    context["auth_token"] = create_access_token(subject=str(user.id), role="viewer")


# --- When 스텝 ---


@when("유효한 의류 정보로 등록을 요청한다")
async def 의류_등록_요청(db_async_client, context):
    """유효한 의류 페이로드로 등록 API를 호출한다."""
    payload = _make_garment_payload(sku="TST-NEW-001")
    response = await db_async_client.post(
        "/api/v1/garments",
        json=payload,
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('같은 SKU "{sku}"로 등록을 요청한다'))
async def 중복_SKU_등록(db_async_client, context, sku):
    """이미 존재하는 SKU로 등록 API를 호출한다."""
    payload = _make_garment_payload(sku=sku)
    response = await db_async_client.post(
        "/api/v1/garments",
        json=payload,
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when("의류 목록을 조회한다")
async def 의류_목록_조회(db_async_client, context):
    """의류 목록 API를 호출한다."""
    response = await db_async_client.get(
        "/api/v1/garments",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('카테고리 "{category}"로 의류 목록을 필터링한다'))
async def 카테고리_필터(db_async_client, context, category):
    """카테고리 쿼리 파라미터로 목록 API를 호출한다."""
    response = await db_async_client.get(
        "/api/v1/garments",
        params={"category": category},
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('SKU "{sku}"로 의류 상세를 조회한다'))
async def SKU_상세_조회(db_async_client, context, sku):
    """SKU로 의류 상세 API를 호출한다."""
    response = await db_async_client.get(
        f"/api/v1/garments/{sku}",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when(parsers.parse('존재하지 않는 SKU "{sku}"로 의류 상세를 조회한다'))
async def 없는_SKU_조회(db_async_client, context, sku):
    """존재하지 않는 SKU로 상세 API를 호출한다."""
    response = await db_async_client.get(
        f"/api/v1/garments/{sku}",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


@when("해당 의류를 삭제 요청한다")
async def 의류_삭제(db_async_client, context):
    """의류 삭제 API를 호출한다."""
    garment_id = context["garment_id"]
    response = await db_async_client.delete(
        f"/api/v1/garments/{garment_id}",
        headers={"Authorization": f"Bearer {context['auth_token']}"},
    )
    context["response"] = response


# --- Then 스텝 ---


@then("응답에 의류 ID와 SKU 코드가 포함되어야 한다")
def 의류_ID_SKU_확인(context):
    """응답에 id와 sku_code 필드가 있는지 검증한다."""
    data = context["response"].json()
    assert "id" in data
    assert "sku_code" in data


@then(parsers.parse("응답의 items에 {count:d}건이 포함되어야 한다"))
def items_개수_확인(context, count):
    """응답의 items 배열 길이를 검증한다."""
    data = context["response"].json()
    assert len(data["items"]) == count


@then("응답에 사이즈 목록이 포함되어야 한다")
def 사이즈_목록_확인(context):
    """응답에 sizes 배열이 비어있지 않은지 검증한다."""
    data = context["response"].json()
    assert "sizes" in data
    assert len(data["sizes"]) > 0


@then(parsers.parse('응답의 status가 "{expected_status}"이어야 한다'))
def 상태_확인(context, expected_status):
    """응답의 status 필드를 검증한다."""
    data = context["response"].json()
    assert data["status"] == expected_status
