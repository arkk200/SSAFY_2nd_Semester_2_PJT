"""파이프라인 이벤트 발행 모듈.

FitResult를 msgpack으로 직렬화하여 Redis "fitting:events" 채널에 발행한다.
발행 실패 시 로그만 남기고 파이프라인 처리를 계속한다.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

import msgpack
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError

from core.logging import get_logger
from core.types import FitResult

logger = get_logger(__name__)


class EventPublisher:
    """Redis 이벤트 발행자.

    파이프라인의 FitResult를 실시간으로 Redis에 발행한다.
    논블로킹으로 동작하며, 발행 실패가 파이프라인에 영향을 주지 않는다.
    """

    CHANNEL = "fitting:events"

    def __init__(self, redis_url: str) -> None:
        """발행자를 초기화한다.

        Args:
            redis_url: Redis 연결 URL (예: "redis://localhost:6379/0")
        """
        self._redis_url = redis_url
        self._redis: Redis | None = None
        self._bg_loop: asyncio.AbstractEventLoop | None = None
        self._bg_thread: threading.Thread | None = None

    async def connect(self) -> None:
        """Redis에 연결한다."""
        self._redis = Redis.from_url(
            self._redis_url,
            decode_responses=False,
        )
        await self._redis.ping()
        logger.info("Redis 이벤트 발행자가 연결되었습니다.", channel=self.CHANNEL)

    async def close(self) -> None:
        """Redis 연결을 종료한다."""
        # 백그라운드 이벤트 루프 정리
        if self._bg_loop is not None and self._bg_loop.is_running():
            self._bg_loop.call_soon_threadsafe(self._bg_loop.stop)
        if self._bg_thread is not None:
            self._bg_thread.join(timeout=2.0)
        self._bg_loop = None
        self._bg_thread = None

        if self._redis is not None:
            await self._redis.close()
            self._redis = None
            logger.info("Redis 이벤트 발행자 연결이 종료되었습니다.")

    async def publish(
        self,
        fit_result: FitResult,
        session_id: str,
        garment_id: str,
        selected_size: str = "M",
    ) -> bool:
        """핏 결과를 Redis에 발행한다.

        Args:
            fit_result: Fit Engine 계산 결과
            session_id: 현재 피팅 세션 ID
            garment_id: 현재 의류 ID
            selected_size: 사용자가 선택한 사이즈

        Returns:
            발행 성공 여부
        """
        if self._redis is None:
            logger.warning("Redis 연결이 없습니다. 발행을 건너뜁니다.")
            return False

        try:
            payload = self._serialize(fit_result, session_id, garment_id, selected_size)
            await self._redis.publish(self.CHANNEL, payload)
            logger.debug(
                "핏 결과를 Redis에 발행했습니다.",
                session_id=session_id,
                garment_id=garment_id,
                channel=self.CHANNEL,
            )
            return True
        except (RedisConnectionError, RedisError, OSError) as exc:
            logger.error(
                "Redis 발행 중 오류가 발생했습니다.",
                error=str(exc),
                session_id=session_id,
                garment_id=garment_id,
            )
            return False

    def _ensure_background_loop(self) -> asyncio.AbstractEventLoop:
        """백그라운드 이벤트 루프를 반환한다. 없으면 새로 생성한다.

        호출마다 스레드를 생성하는 대신, 단일 데몬 스레드에서 이벤트 루프를
        영속적으로 실행하여 스레드 폭증을 방지한다.
        """
        if self._bg_loop is not None and self._bg_loop.is_running():
            return self._bg_loop

        loop = asyncio.new_event_loop()
        thread = threading.Thread(
            target=loop.run_forever, daemon=True, name="event-publisher-bg",
        )
        thread.start()
        self._bg_loop = loop
        self._bg_thread = thread
        return loop

    def publish_sync(
        self,
        fit_result: FitResult,
        session_id: str,
        garment_id: str,
        selected_size: str = "M",
    ) -> None:
        """동기 환경에서 발행한다 (파이프라인 메인 루프용).

        asyncio 이벤트 루프가 없는 환경에서 fire-and-forget으로 발행한다.
        영속 백그라운드 스레드의 이벤트 루프에 코루틴을 제출하여
        호출마다 스레드를 생성하지 않는다.
        """
        loop = self._ensure_background_loop()
        asyncio.run_coroutine_threadsafe(
            self.publish(fit_result, session_id, garment_id, selected_size),
            loop,
        )

    @staticmethod
    def _serialize(
        fit_result: FitResult,
        session_id: str,
        garment_id: str,
        selected_size: str,
    ) -> bytes:
        """FitResult를 msgpack 바이너리로 직렬화한다.

        BE-026 소비자가 기대하는 형식:
        {
            "session_id": "uuid-string",
            "garment_id": "uuid-string",
            "selected_size": "M",
            "fit_class": "regular",
            "fit_scores": {"chest": 0.72, ...},
            "confidence": 0.92,
            "recommendation": "M"
        }

        Args:
            fit_result: 핏 계산 결과 데이터클래스
            session_id: 피팅 세션 ID
            garment_id: 의류 ID
            selected_size: 선택된 사이즈

        Returns:
            msgpack으로 직렬화된 바이너리 데이터
        """
        payload: dict[str, Any] = {
            "session_id": session_id,
            "garment_id": garment_id,
            "selected_size": selected_size,
            "fit_class": fit_result.overall_class,
            "fit_scores": dict(fit_result.fit_scores),
            "confidence": fit_result.confidence,
            "recommendation": fit_result.recommendation,
        }
        return msgpack.packb(payload, use_bin_type=True)
