"""Redis PubSub 이벤트 소비자 모듈.

파이프라인에서 Redis ``fitting:events`` 채널로 발행한 피팅 이벤트를
구독하고, 배치 단위로 DB에 저장한다.

배치 저장 조건:
  1. ``BATCH_SIZE`` (기본 10건) 도달 시 즉시 플러시
  2. ``BATCH_TIMEOUT_SEC`` (기본 1초) 경과 시 강제 플러시

연결 장애 시 지수 백오프를 적용하여 ``MAX_RETRIES`` 횟수까지 재연결을 시도한다.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import msgpack
from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError

from app.core.logging import get_logger
from app.core.metrics import (
    EVENT_CONSUMER_BATCH_SIZE,
    EVENT_CONSUMER_BATCH_TOTAL,
    EVENT_CONSUMER_DESERIALIZE_ERROR,
    record_fitting_event,
)
from app.schemas.fitting import FittingEventCreateRequest
from app.services.fitting_service import FittingService

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import async_sessionmaker

logger = get_logger(__name__)


class EventConsumer:
    """Redis PubSub 이벤트 소비자.

    파이프라인에서 발행한 피팅 이벤트를 구독하고,
    배치 단위로 DB에 저장한다.
    """

    CHANNEL = "fitting:events"
    BATCH_SIZE = 10
    BATCH_TIMEOUT_SEC = 1.0
    MAX_RETRIES = 5
    RETRY_DELAY_SEC = 2.0

    def __init__(
        self,
        redis_url: str,
        session_factory: async_sessionmaker,
    ) -> None:
        """이벤트 소비자를 초기화한다.

        Args:
            redis_url: Redis 연결 URL
            session_factory: SQLAlchemy 비동기 세션 팩토리
        """
        self._redis_url = redis_url
        self._session_factory = session_factory
        self._redis: Redis | None = None
        self._running = False
        self._batch: list[FittingEventCreateRequest] = []
        self._batch_lock = asyncio.Lock()

    async def start(self) -> None:
        """소비자를 시작한다.

        ``asyncio.create_task()`` 로 호출한다.
        연결 실패 시 지수 백오프를 적용하여 재연결을 시도한다.
        """
        self._running = True
        retry_count = 0

        while self._running:
            try:
                self._redis = Redis.from_url(
                    self._redis_url,
                    decode_responses=False,
                )
                # 연결 확인
                await self._redis.ping()
                logger.info(
                    "Redis 이벤트 소비자가 시작되었습니다.",
                    channel=self.CHANNEL,
                )
                retry_count = 0
                await self._consume_loop()
            except (RedisConnectionError, RedisError, OSError) as exc:
                retry_count += 1
                if retry_count > self.MAX_RETRIES:
                    logger.error(
                        "Redis 재연결 최대 시도 횟수를 초과했습니다. 소비자를 종료합니다.",
                        max_retries=self.MAX_RETRIES,
                        error=str(exc),
                    )
                    self._running = False
                    break

                delay = self.RETRY_DELAY_SEC * (2 ** (retry_count - 1))
                logger.warning(
                    "Redis 연결 오류가 발생했습니다. 재연결을 시도합니다.",
                    retry_count=retry_count,
                    max_retries=self.MAX_RETRIES,
                    delay_sec=delay,
                    error=str(exc),
                )
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                logger.info("이벤트 소비자 태스크가 취소되었습니다.")
                break
            finally:
                if self._redis is not None:
                    await self._redis.close()
                    self._redis = None

    async def stop(self) -> None:
        """소비자를 정상 종료한다.

        남은 배치가 있으면 플러시한 후 종료한다.
        """
        self._running = False
        logger.info("이벤트 소비자 종료 절차를 시작합니다.")

        # 남은 배치 플러시
        async with self._batch_lock:
            if self._batch:
                logger.info(
                    "종료 전 남은 배치를 플러시합니다.",
                    remaining_count=len(self._batch),
                )
                flushed = await self._flush_batch(list(self._batch))
                if flushed:
                    self._batch.clear()

    async def _consume_loop(self) -> None:
        """메시지 수신 + 배치 수집 루프.

        PubSub으로 메시지를 수신하고, 배치 크기 도달 또는 타임아웃 시
        DB에 저장한다.
        """
        assert self._redis is not None  # noqa: S101 - 내부 메서드 사전 조건

        pubsub = self._redis.pubsub()
        await pubsub.subscribe(self.CHANNEL)
        logger.info("Redis 채널을 구독합니다.", channel=self.CHANNEL)

        try:
            while self._running:
                # 타임아웃 내에 메시지 수신 시도
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=self.BATCH_TIMEOUT_SEC,
                )

                if message is not None and message["type"] == "message":
                    raw_data: bytes = message["data"]
                    parsed = self._deserialize(raw_data)

                    if parsed is None:
                        EVENT_CONSUMER_DESERIALIZE_ERROR.inc()
                        logger.warning(
                            "메시지 역직렬화에 실패했습니다. 건너뜁니다.",
                            raw_length=len(raw_data),
                        )
                        continue

                    event_request = self._to_event_request(parsed)
                    if event_request is None:
                        EVENT_CONSUMER_DESERIALIZE_ERROR.inc()
                        logger.warning(
                            "이벤트 DTO 변환에 실패했습니다. 건너뜁니다.",
                            data_keys=list(parsed.keys()),
                        )
                        continue

                    async with self._batch_lock:
                        self._batch.append(event_request)

                        if len(self._batch) >= self.BATCH_SIZE:
                            flushed = await self._flush_batch(list(self._batch))
                            if flushed:
                                self._batch.clear()
                else:
                    # 타임아웃 발동: 대기 중인 배치가 있으면 플러시
                    async with self._batch_lock:
                        if self._batch:
                            flushed = await self._flush_batch(list(self._batch))
                            if flushed:
                                self._batch.clear()
        finally:
            await pubsub.unsubscribe(self.CHANNEL)
            await pubsub.close()

    async def _flush_batch(self, batch: list[FittingEventCreateRequest]) -> bool:
        """배치를 DB에 저장한다.

        실패 시 에러를 로깅하고 소비자는 계속 동작한다.

        Args:
            batch: 저장할 피팅 이벤트 요청 목록

        Returns:
            저장 성공 여부
        """
        if not batch:
            return True

        batch_size = len(batch)
        logger.info("배치 플러시를 시작합니다.", batch_size=batch_size)

        try:
            async with self._session_factory() as session:
                service = FittingService(session)
                result = await service.create_events_batch(batch)

            created = result["created_count"]
            failed = result["failed_count"]

            EVENT_CONSUMER_BATCH_TOTAL.labels(status="flushed").inc()
            EVENT_CONSUMER_BATCH_SIZE.observe(batch_size)
            record_fitting_event("consumer_created", created)

            logger.info(
                "배치 플러시가 완료되었습니다.",
                batch_size=batch_size,
                created_count=created,
                failed_count=failed,
            )
            return True
        except Exception as exc:
            EVENT_CONSUMER_BATCH_TOTAL.labels(status="error").inc()
            logger.error(
                "배치 플러시 중 오류가 발생했습니다.",
                batch_size=batch_size,
                error=str(exc),
                exc_info=True,
            )
            return False

    @staticmethod
    def _deserialize(raw: bytes) -> dict | None:
        """msgpack 바이너리를 딕셔너리로 변환한다.

        Args:
            raw: msgpack으로 직렬화된 바이너리 데이터

        Returns:
            파싱된 딕셔너리 또는 None (실패 시)
        """
        try:
            data = msgpack.unpackb(raw, raw=False)
            if not isinstance(data, dict):
                return None
            return data
        except (msgpack.UnpackException, msgpack.ExtraData, ValueError, TypeError):
            return None

    @staticmethod
    def _to_event_request(data: dict) -> FittingEventCreateRequest | None:
        """딕셔너리를 Pydantic DTO로 변환한다.

        유효성 검증에 실패하면 None을 반환한다.

        Args:
            data: 피팅 이벤트 딕셔너리

        Returns:
            FittingEventCreateRequest 또는 None (유효성 실패 시)
        """
        try:
            return FittingEventCreateRequest.model_validate(data)
        except (ValidationError, ValueError, TypeError):
            return None
