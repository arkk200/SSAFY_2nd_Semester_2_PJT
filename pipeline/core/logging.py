"""파이프라인 로깅 설정 모듈.

structlog이 설치된 환경에서는 구조화 로깅을 사용하고,
개발 초기 부트스트랩 환경에서는 표준 로깅으로 안전하게 폴백한다.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

try:
    import structlog
except ModuleNotFoundError:
    structlog = None


def _resolve_log_level(log_level: str) -> int:
    """문자열 로그 레벨을 logging 상수로 변환한다."""

    return getattr(logging, log_level.upper(), logging.INFO)


def setup_logging(log_level: str = "DEBUG") -> None:
    """파이프라인 로깅을 초기화한다.

    Args:
        log_level: 로그 레벨 (DEBUG, INFO, WARNING, ERROR)
    """

    if structlog is None:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)

        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        root_logger.addHandler(handler)
        root_logger.setLevel(_resolve_log_level(log_level))
        return

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.dev.ConsoleRenderer(),
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(_resolve_log_level(log_level))


def get_logger(name: str) -> Any:
    """이름 기반 로거를 반환한다."""

    if structlog is None:
        return logging.getLogger(name)
    return structlog.get_logger(name)
