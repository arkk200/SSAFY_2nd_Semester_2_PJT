"""애플리케이션 환경 설정 모듈.

pydantic-settings를 사용하여 환경 변수를 타입 안전하게 관리한다.
.env 파일에서 자동으로 값을 로드하며, 환경 변수가 우선한다.
"""

from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """전역 애플리케이션 설정."""

    # 데이터베이스
    database_url: str = "postgresql+asyncpg://autofit:autofit_dev@localhost:5432/autofit"
    test_database_url: str = "postgresql+asyncpg://autofit:autofit_dev@localhost:5432/autofit_test"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT 인증
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7

    # 앱 설정
    app_env: str = "development"
    app_debug: bool = False
    log_level: str = "DEBUG"

    # CORS (프로덕션 환경에서 허용할 오리진 목록, 쉼표 구분)
    cors_allowed_origins: list[str] = []

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """비개발 환경의 보안 설정을 검증한다.

        개발/테스트 환경을 화이트리스트로 관리하여,
        staging·preview 등 모든 비개발 환경에서 보안 검증을 강제한다.
        """
        normalized_env = self.app_env.lower()
        dev_environments = {"development", "dev", "local", "test"}
        if normalized_env in dev_environments:
            return self

        is_default_secret = self.jwt_secret_key == "dev-secret-change-in-production"
        is_weak_secret = len(self.jwt_secret_key) < 32
        if is_default_secret or is_weak_secret:
            raise ValueError(
                "운영 환경에서는 JWT_SECRET_KEY를 기본값이 아닌 "
                "32자 이상 강한 값으로 설정해야 합니다."
            )

        if self.app_debug:
            raise ValueError("운영 환경에서는 APP_DEBUG를 false로 설정해야 합니다.")

        return self

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
