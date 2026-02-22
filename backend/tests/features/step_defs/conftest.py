"""BDD 테스트 전용 픽스처.

pytest-bdd 시나리오에서 사용하는 컨텍스트와 공통 픽스처를 정의한다.
"""

import pytest


@pytest.fixture
def context():
    """시나리오 간 데이터를 공유하기 위한 컨텍스트 딕셔너리."""
    return {}
