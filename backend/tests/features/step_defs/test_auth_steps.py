"""인증 BDD 스텝 정의.

auth.feature의 Given/When/Then 스텝을 구현한다.
"""

from pytest_bdd import given, parsers, scenario, then, when

from app.core.security import create_refresh_token, get_password_hash

# --- 시나리오 등록 ---


@scenario("../auth.feature", "유효한 자격증명으로 로그인 성공")
def test_로그인_성공():
    pass


@scenario("../auth.feature", "잘못된 비밀번호로 로그인 실패")
def test_잘못된_비밀번호():
    pass


@scenario("../auth.feature", "존재하지 않는 이메일로 로그인 실패")
def test_존재하지_않는_이메일():
    pass


@scenario("../auth.feature", "리프레시 토큰으로 토큰 갱신 성공")
def test_토큰_갱신_성공():
    pass


@scenario("../auth.feature", "만료된 리프레시 토큰으로 갱신 실패")
def test_만료된_리프레시_토큰():
    pass


@scenario("../auth.feature", "토큰 없이 보호된 API 접근 실패")
def test_토큰_없이_접근():
    pass


@scenario("../auth.feature", "비활성 계정으로 로그인 실패")
def test_비활성_계정():
    pass


# --- Given 스텝 ---


@given("활성 상태의 관리자 계정이 존재한다")
async def 활성_관리자_계정(db_session, context):
    """테스트용 관리자 계정을 DB에 생성한다."""
    from app.models.user import User

    user = User(
        email="admin@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="테스트 관리자",
        role="admin",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    context["user"] = user
    context["password"] = "testpassword123"


@given("비활성 상태의 관리자 계정이 존재한다")
async def 비활성_관리자_계정(db_session, context):
    """비활성 관리자 계정을 DB에 생성한다."""
    from app.models.user import User

    user = User(
        email="inactive@test.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="비활성 관리자",
        role="admin",
        is_active=False,
    )
    db_session.add(user)
    await db_session.flush()
    context["user"] = user
    context["password"] = "testpassword123"


@given("유효한 리프레시 토큰이 있다")
def 유효한_리프레시_토큰(context):
    """관리자 계정의 리프레시 토큰을 생성한다."""
    user = context["user"]
    context["refresh_token"] = create_refresh_token(subject=str(user.id))


@given("만료된 리프레시 토큰이 있다")
def 만료된_리프레시_토큰(context):
    """이미 만료된 리프레시 토큰을 생성한다."""
    from datetime import timedelta

    context["refresh_token"] = create_refresh_token(
        subject="00000000-0000-0000-0000-000000000000",
        expires_delta=timedelta(seconds=-1),
    )


# --- When 스텝 ---


@when("올바른 이메일과 비밀번호로 로그인을 요청한다")
async def 올바른_로그인(db_async_client, context):
    """정상 자격증명으로 로그인 API를 호출한다."""
    user = context["user"]
    response = await db_async_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": context["password"]},
    )
    context["response"] = response


@when("잘못된 비밀번호로 로그인을 요청한다")
async def 잘못된_비밀번호_로그인(db_async_client, context):
    """잘못된 비밀번호로 로그인 API를 호출한다."""
    user = context["user"]
    response = await db_async_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "wrongpassword123"},
    )
    context["response"] = response


@when("존재하지 않는 이메일로 로그인을 요청한다")
async def 없는_이메일_로그인(db_async_client, context):
    """존재하지 않는 이메일로 로그인 API를 호출한다."""
    response = await db_async_client.post(
        "/api/v1/auth/login",
        json={"email": "notexist@test.com", "password": "testpassword123"},
    )
    context["response"] = response


@when("리프레시 토큰으로 토큰 갱신을 요청한다")
async def 토큰_갱신_요청(db_async_client, context):
    """리프레시 토큰으로 갱신 API를 호출한다."""
    response = await db_async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": context["refresh_token"]},
    )
    context["response"] = response


@when("인증 헤더 없이 내 정보 조회를 요청한다")
async def 인증없이_접근(db_async_client, context):
    """인증 없이 /auth/me 엔드포인트를 호출한다."""
    response = await db_async_client.get("/api/v1/auth/me")
    context["response"] = response


# --- Then 스텝 ---


@then(parsers.parse("응답 상태코드가 {status_code:d}이어야 한다"))
def 응답_상태코드_확인(context, status_code):
    """HTTP 응답 상태코드를 검증한다."""
    assert context["response"].status_code == status_code


@then("응답에 access_token과 refresh_token이 포함되어야 한다")
def 토큰_포함_확인(context):
    """응답 본문에 토큰 필드가 존재하는지 검증한다."""
    data = context["response"].json()
    assert "access_token" in data
    assert "refresh_token" in data


@then('token_type이 "bearer"이어야 한다')
def 토큰_타입_확인(context):
    """token_type이 bearer인지 검증한다."""
    data = context["response"].json()
    assert data["token_type"] == "bearer"


@then("응답에 새로운 access_token과 refresh_token이 포함되어야 한다")
def 새_토큰_포함_확인(context):
    """갱신된 토큰이 응답에 포함되는지 검증한다."""
    data = context["response"].json()
    assert "access_token" in data
    assert "refresh_token" in data
