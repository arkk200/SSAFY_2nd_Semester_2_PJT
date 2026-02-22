"""구조화된 로깅 설정 모듈.

structlog을 사용하여 개발 환경에서는 컬러 콘솔 출력,
프로덕션 환경에서는 JSON 포맷 출력을 제공한다.
"""

import logging
import sys

import structlog

from app.config import settings


def setup_logging() -> None:
    """애플리케이션 로깅을 초기화한다.

    app_env에 따라 개발/프로덕션 포맷을 자동 선택한다.
    """
    # 공통 프로세서 체인
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if settings.app_env == "production":
        # 프로덕션: JSON 포맷 출력
        renderer = structlog.processors.JSONRenderer()
    else:
        # 개발: 컬러 콘솔 출력
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # 표준 라이브러리 로깅 설정
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(settings.log_level)

    # SQLAlchemy 로깅 레벨 조정 (너무 verbose 방지)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """이름 기반 구조화된 로거를 반환한다.

    Args:
        name: 로거 이름 (보통 모듈명)

    Returns:
        구조화된 로거 인스턴스
    """
    return structlog.get_logger(name)
