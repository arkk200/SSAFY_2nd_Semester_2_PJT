"""Redis PubSub 이벤트 소비자 모듈.

파이프라인에서 Redis ``fitting:events`` 채널로 발행한 피팅 이벤트를
구독하고, 배치 단위로 DB에 저장한다.

배치 저장 조건:
  1. 동적 배치 크기(기본 10건, 5~50건 범위)에 도달 시 즉시 플러시
  2. ``BATCH_TIMEOUT_SEC`` (기본 1초) 경과 시 강제 플러시

안정화 기능:
  - 플러시 지연 기반 배치 크기 동적 조절
  - Redis 무한 재시도 (지수 백오프, 상한 60초)
  - 재연결 중 배치 메모리 보존
  - 실패 배치 자동 재시도 (최대 3회)
  - Prometheus 메트릭 (처리 지연, 재연결 횟수)
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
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
    EVENT_CONSUMER_FLUSH_DURATION,
    EVENT_CONSUMER_PENDING_BATCH,
    EVENT_CONSUMER_REDIS_RECONNECTIONS,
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
    플러시 지연에 따라 배치 크기를 동적으로 조절한다.
    """

    CHANNEL = "fitting:events"
    BATCH_TIMEOUT_SEC = 1.0
    RETRY_BASE_DELAY_SEC = 2.0
    RETRY_MAX_DELAY_SEC = 60.0
    FLUSH_RETRY_LIMIT = 3

    # 동적 배치 크기 범위
    MIN_BATCH_SIZE = 5
    MAX_BATCH_SIZE = 50
    DEFAULT_BATCH_SIZE = 10

    # 대기 배치 메모리 상한 (DB 장애 시 OOM 방지)
    MAX_PENDING_EVENTS = 2000

    # 배치 크기 조절 임계값 (초)
    _LATENCY_HIGH_THRESHOLD = 0.5
    _LATENCY_LOW_THRESHOLD = 0.1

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
        self._batch_size = self.DEFAULT_BATCH_SIZE
        self._flush_latencies: deque[float] = deque(maxlen=50)

    @property
    def batch_size(self) -> int:
        """현재 동적 배치 크기를 반환한다."""
        return self._batch_size

    async def start(self) -> None:
        """소비자를 시작한다.

        ``asyncio.create_task()`` 로 호출한다.
        연결 실패 시 지수 백오프를 적용하여 무한 재연결을 시도한다.
        배치는 재연결 중에도 메모리에 보존된다.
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

                if retry_count > 0:
                    EVENT_CONSUMER_REDIS_RECONNECTIONS.labels(result="success").inc()
                    logger.info(
                        "Redis 재연결에 성공했습니다.",
                        retry_count=retry_count,
                        preserved_batch_size=len(self._batch),
                    )

                logger.info(
                    "Redis 이벤트 소비자가 시작되었습니다.",
                    channel=self.CHANNEL,
                    batch_size=self._batch_size,
                )
                retry_count = 0
                await self._consume_loop()
            except (RedisConnectionError, RedisError, OSError) as exc:
                retry_count += 1
                EVENT_CONSUMER_REDIS_RECONNECTIONS.labels(result="failure").inc()

                # 지수 백오프 (상한 60초)
                delay = min(
                    self.RETRY_BASE_DELAY_SEC * (2 ** (retry_count - 1)),
                    self.RETRY_MAX_DELAY_SEC,
                )
                logger.warning(
                    "Redis 연결 오류가 발생했습니다. 재연결을 시도합니다.",
                    retry_count=retry_count,
                    delay_sec=delay,
                    preserved_batch_size=len(self._batch),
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
                # 배치는 _batch에 보존됨 (clear하지 않음)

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
                    EVENT_CONSUMER_PENDING_BATCH.set(0)

    async def _consume_loop(self) -> None:
        """메시지 수신 + 배치 수집 루프.

        PubSub으로 메시지를 수신하고, 동적 배치 크기 도달 또는 타임아웃 시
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
                        if len(self._batch) >= self.MAX_PENDING_EVENTS:
                            logger.warning(
                                "대기 배치가 상한에 도달하여 이벤트를 드롭합니다.",
                                max_pending=self.MAX_PENDING_EVENTS,
                                dropped_session_id=str(event_request.session_id),
                            )
                            continue

                        self._batch.append(event_request)
                        EVENT_CONSUMER_PENDING_BATCH.set(len(self._batch))

                        if len(self._batch) >= self._batch_size:
                            await self._try_flush()
                else:
                    # 타임아웃 발동: 대기 중인 배치가 있으면 플러시
                    async with self._batch_lock:
                        if self._batch:
                            await self._try_flush()
        finally:
            await pubsub.unsubscribe(self.CHANNEL)
            await pubsub.close()

    async def _try_flush(self) -> None:
        """배치 플러시를 시도하고, 실패 시 최대 FLUSH_RETRY_LIMIT회 재시도한다.

        성공 시 배치를 비우고 배치 크기를 조절한다.
        모든 재시도 실패 시 배치를 보존하여 다음 기회에 재시도한다.
        """
        for attempt in range(self.FLUSH_RETRY_LIMIT):
            flushed = await self._flush_batch(list(self._batch))
            if flushed:
                self._batch.clear()
                EVENT_CONSUMER_PENDING_BATCH.set(0)
                self._adjust_batch_size()
                return

            if attempt < self.FLUSH_RETRY_LIMIT - 1:
                logger.warning(
                    "배치 플러시 재시도합니다.",
                    attempt=attempt + 1,
                    max_attempts=self.FLUSH_RETRY_LIMIT,
                    batch_size=len(self._batch),
                )
                await asyncio.sleep(0.5 * (attempt + 1))

        # 모든 재시도 실패 → 배치를 보존하여 다음 플러시 시 재시도
        logger.error(
            "배치 플러시 재시도 한도 초과. 배치를 보존합니다.",
            batch_size=len(self._batch),
        )

    def _adjust_batch_size(self) -> None:
        """최근 플러시 지연을 기반으로 배치 크기를 동적 조절한다.

        - 평균 지연 > 500ms → 배치 크기 감소
        - 평균 지연 < 100ms → 배치 크기 증가
        - 그 사이 → 유지
        """
        if len(self._flush_latencies) < 3:
            return

        avg_latency = sum(self._flush_latencies) / len(self._flush_latencies)
        prev_size = self._batch_size

        if avg_latency > self._LATENCY_HIGH_THRESHOLD:
            self._batch_size = max(self.MIN_BATCH_SIZE, self._batch_size - 2)
        elif avg_latency < self._LATENCY_LOW_THRESHOLD:
            self._batch_size = min(self.MAX_BATCH_SIZE, self._batch_size + 2)

        if self._batch_size != prev_size:
            logger.info(
                "배치 크기를 조절했습니다.",
                prev_size=prev_size,
                new_size=self._batch_size,
                avg_latency_ms=round(avg_latency * 1000, 1),
            )

    async def _flush_batch(self, batch: list[FittingEventCreateRequest]) -> bool:
        """배치를 DB에 저장한다.

        플러시 소요 시간을 측정하여 Prometheus 메트릭에 기록하고,
        배치 크기 동적 조절에 활용한다.

        Args:
            batch: 저장할 피팅 이벤트 요청 목록

        Returns:
            저장 성공 여부
        """
        if not batch:
            return True

        batch_size = len(batch)
        start_time = time.monotonic()
        logger.info("배치 플러시를 시작합니다.", batch_size=batch_size)

        try:
            async with self._session_factory() as session:
                service = FittingService(session)
                result = await service.create_events_batch(batch)

            elapsed = time.monotonic() - start_time
            created = result["created_count"]
            failed = result["failed_count"]

            # 메트릭 기록
            EVENT_CONSUMER_BATCH_TOTAL.labels(status="flushed").inc()
            EVENT_CONSUMER_BATCH_SIZE.observe(batch_size)
            EVENT_CONSUMER_FLUSH_DURATION.observe(elapsed)
            record_fitting_event("consumer_created", created)

            # 지연 히스토리에 추가 (동적 배치 크기 조절용)
            self._flush_latencies.append(elapsed)

            logger.info(
                "배치 플러시가 완료되었습니다.",
                batch_size=batch_size,
                created_count=created,
                failed_count=failed,
                elapsed_ms=round(elapsed * 1000, 1),
            )
            return True
        except Exception as exc:
            elapsed = time.monotonic() - start_time
            EVENT_CONSUMER_BATCH_TOTAL.labels(status="error").inc()
            EVENT_CONSUMER_FLUSH_DURATION.observe(elapsed)
            logger.error(
                "배치 플러시 중 오류가 발생했습니다.",
                batch_size=batch_size,
                error=str(exc),
                elapsed_ms=round(elapsed * 1000, 1),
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
