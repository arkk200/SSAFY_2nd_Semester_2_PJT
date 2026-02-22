"""헬스 체크 엔드포인트 테스트.

BDD 원칙에 따라 Given/When/Then 구조로 작성한다.
"""

import pytest


@pytest.mark.asyncio
async def test_health_엔드포인트가_ok를_반환해야_한다(stateless_client) -> None:
    """Given 서버가 정상 실행 중일 때
    When /api/v1/health에 GET 요청을 보내면
    Then 200 상태 코드와 ok 상태를 반환해야 한다
    """
    # When: 헬스 체크 요청
    response = await stateless_client.get("/api/v1/health")

    # Then: 정상 응답 확인
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"
