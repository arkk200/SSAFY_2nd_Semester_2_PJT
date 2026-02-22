"""애플리케이션 환경 설정 모듈.

pydantic-settings를 사용하여 환경 변수를 타입 안전하게 관리한다.
.env 파일에서 자동으로 값을 로드하며, 환경 변수가 우선한다.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """전역 애플리케이션 설정."""

    # 데이터베이스
    database_url: str = "postgresql+asyncpg://autofit:autofit_dev@localhost:5432/autofit"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT 인증
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7

    # 앱 설정
    app_env: str = "development"
    app_debug: bool = True
    log_level: str = "DEBUG"

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
