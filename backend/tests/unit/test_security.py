"""JWT 토큰 및 비밀번호 보안 모듈 단위 테스트.

비밀번호 해싱/검증, 토큰 생성/검증, 만료 토큰 에러를 테스트한다.
"""

from datetime import timedelta

import pytest
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
    verify_token,
)


class TestPasswordHashing:
    """비밀번호 해싱 및 검증 테스트."""

    def test_비밀번호_해싱_후_검증이_성공해야_한다(self):
        """평문 비밀번호를 해싱하고 검증하면 True를 반환한다."""
        password = "secure_password_123"
        hashed = get_password_hash(password)

        assert hashed != password
        assert verify_password(password, hashed) is True

    def test_잘못된_비밀번호는_검증에_실패해야_한다(self):
        """다른 비밀번호로 검증하면 False를 반환한다."""
        hashed = get_password_hash("correct_password")

        assert verify_password("wrong_password", hashed) is False

    def test_같은_비밀번호도_매번_다른_해시를_생성해야_한다(self):
        """bcrypt 솔트로 인해 동일한 비밀번호도 다른 해시를 생성한다."""
        password = "same_password"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)

        assert hash1 != hash2
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True


class TestJWTToken:
    """JWT 토큰 생성 및 검증 테스트."""

    def test_액세스_토큰_생성_및_검증이_성공해야_한다(self):
        """액세스 토큰을 생성하고 검증하면 올바른 페이로드를 반환한다."""
        token = create_access_token(subject="user-123", role="admin")
        payload = verify_token(token)

        assert payload["sub"] == "user-123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_리프레시_토큰_생성_및_검증이_성공해야_한다(self):
        """리프레시 토큰을 생성하고 검증하면 올바른 페이로드를 반환한다."""
        token = create_refresh_token(subject="user-456")
        payload = verify_token(token)

        assert payload["sub"] == "user-456"
        assert payload["type"] == "refresh"

    def test_만료된_토큰은_JWTError를_발생시켜야_한다(self):
        """만료된 토큰을 검증하면 JWTError가 발생한다."""
        token = create_access_token(
            subject="user-789",
            role="admin",
            expires_delta=timedelta(seconds=-1),
        )

        with pytest.raises(JWTError):
            verify_token(token)

    def test_액세스_토큰에_추가_클레임을_포함할_수_있어야_한다(self):
        """extra_claims로 전달한 데이터가 토큰에 포함된다."""
        token = create_access_token(
            subject="user-100",
            role="store_manager",
            extra_claims={"store_id": "store-abc"},
        )
        payload = verify_token(token)

        assert payload["store_id"] == "store-abc"

    def test_잘못된_토큰_문자열은_JWTError를_발생시켜야_한다(self):
        """임의의 문자열을 검증하면 JWTError가 발생한다."""
        with pytest.raises(JWTError):
            verify_token("invalid.token.string")
