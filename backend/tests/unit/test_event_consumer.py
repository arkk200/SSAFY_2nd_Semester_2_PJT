"""Redis 이벤트 소비자 단위 테스트.

EventConsumer의 역직렬화, DTO 변환, 배치 플러시 로직을 검증한다.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import msgpack

from app.workers.event_consumer import EventConsumer

# --- 테스트 헬퍼 ---


def _make_valid_event_dict() -> dict:
    """유효한 피팅 이벤트 딕셔너리를 생성한다."""
    return {
        "session_id": str(uuid4()),
        "garment_id": str(uuid4()),
        "selected_size": "M",
        "fit_class": "regular",
        "fit_scores": {
            "chest": 0.72,
            "shoulder": 0.85,
            "waist": 0.78,
            "sleeve": 0.88,
        },
        "body_measurements": {
            "height_cm": 175.5,
            "shoulder_cm": 45.0,
            "chest_cm": 98.0,
            "waist_cm": 82.0,
            "hip_cm": 96.0,
            "sleeve_cm": 60.5,
        },
        "confidence": 0.92,
        "recommendation": "M",
    }


def _make_valid_msgpack_bytes() -> bytes:
    """유효한 msgpack 바이너리를 생성한다."""
    return msgpack.packb(_make_valid_event_dict(), use_bin_type=True)


def _make_mock_session_factory() -> tuple[MagicMock, AsyncMock]:
    """비동기 컨텍스트 매니저를 올바르게 지원하는 세션 팩토리 모킹을 생성한다."""
    mock_session = AsyncMock()
    mock_context = AsyncMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=False)

    mock_factory = MagicMock()
    mock_factory.return_value = mock_context

    return mock_factory, mock_session


# --- 역직렬화 테스트 ---


class TestDeserialize:
    """EventConsumer._deserialize 역직렬화 테스트."""

    def test_역직렬화_유효한_msgpack_데이터(self):
        """유효한 msgpack 바이너리를 딕셔너리로 변환해야 한다."""
        original = _make_valid_event_dict()
        raw = msgpack.packb(original, use_bin_type=True)

        result = EventConsumer._deserialize(raw)

        assert result is not None
        assert isinstance(result, dict)
        assert result["selected_size"] == "M"
        assert result["confidence"] == 0.92

    def test_역직렬화_잘못된_데이터_None_반환(self):
        """잘못된 바이너리 데이터를 역직렬화하면 None을 반환해야 한다."""
        invalid_bytes = b"\x00\x01\x02\xff\xfe\xfd"

        result = EventConsumer._deserialize(invalid_bytes)

        assert result is None

    def test_역직렬화_빈_바이트_None_반환(self):
        """빈 바이트를 역직렬화하면 None을 반환해야 한다."""
        result = EventConsumer._deserialize(b"")

        assert result is None

    def test_역직렬화_리스트_데이터_None_반환(self):
        """딕셔너리가 아닌 리스트 데이터는 None을 반환해야 한다."""
        raw = msgpack.packb([1, 2, 3], use_bin_type=True)

        result = EventConsumer._deserialize(raw)

        assert result is None

    def test_역직렬화_문자열_데이터_None_반환(self):
        """딕셔너리가 아닌 문자열 데이터는 None을 반환해야 한다."""
        raw = msgpack.packb("hello", use_bin_type=True)

        result = EventConsumer._deserialize(raw)

        assert result is None


# --- DTO 변환 테스트 ---


class TestToEventRequest:
    """EventConsumer._to_event_request DTO 변환 테스트."""

    def test_DTO_변환_유효한_데이터(self):
        """유효한 딕셔너리를 FittingEventCreateRequest로 변환해야 한다."""
        data = _make_valid_event_dict()

        result = EventConsumer._to_event_request(data)

        assert result is not None
        assert str(result.session_id) == data["session_id"]
        assert str(result.garment_id) == data["garment_id"]
        assert result.selected_size == "M"
        assert result.fit_class == "regular"
        assert result.confidence == 0.92
        assert result.recommendation == "M"
        assert result.fit_scores.chest == 0.72
        assert result.fit_scores.shoulder == 0.85

    def test_DTO_변환_누락_필드_None_반환(self):
        """필수 필드가 누락되면 None을 반환해야 한다."""
        data = _make_valid_event_dict()
        del data["session_id"]

        result = EventConsumer._to_event_request(data)

        assert result is None

    def test_DTO_변환_잘못된_사이즈_None_반환(self):
        """유효하지 않은 사이즈 라벨이면 None을 반환해야 한다."""
        data = _make_valid_event_dict()
        data["selected_size"] = "XXXL"

        result = EventConsumer._to_event_request(data)

        assert result is None

    def test_DTO_변환_잘못된_핏클래스_None_반환(self):
        """유효하지 않은 핏 클래스이면 None을 반환해야 한다."""
        data = _make_valid_event_dict()
        data["fit_class"] = "invalid_fit"

        result = EventConsumer._to_event_request(data)

        assert result is None

    def test_DTO_변환_신뢰도_범위_초과_None_반환(self):
        """신뢰도가 0~1 범위를 초과하면 None을 반환해야 한다."""
        data = _make_valid_event_dict()
        data["confidence"] = 1.5

        result = EventConsumer._to_event_request(data)

        assert result is None

    def test_DTO_변환_body_measurements_없이_성공(self):
        """body_measurements가 없어도 변환에 성공해야 한다."""
        data = _make_valid_event_dict()
        data["body_measurements"] = None

        result = EventConsumer._to_event_request(data)

        assert result is not None
        assert result.body_measurements is None

    def test_DTO_변환_빈_딕셔너리_None_반환(self):
        """빈 딕셔너리는 None을 반환해야 한다."""
        result = EventConsumer._to_event_request({})

        assert result is None


# --- 배치 플러시 테스트 ---


class TestFlushBatch:
    """EventConsumer._flush_batch 배치 플러시 테스트."""

    async def test_배치_크기_10건_도달_시_플러시(self):
        """10건의 이벤트가 수집되면 자동으로 플러시해야 한다."""
        mock_factory, mock_session = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        events = []
        for _ in range(10):
            data = _make_valid_event_dict()
            event_request = EventConsumer._to_event_request(data)
            assert event_request is not None
            events.append(event_request)

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            mock_service = AsyncMock()
            mock_service.create_events_batch.return_value = {
                "created_count": 10,
                "failed_count": 0,
                "results": [],
            }
            mock_service_cls.return_value = mock_service

            flushed = await consumer._flush_batch(events)

            mock_service.create_events_batch.assert_called_once()
            call_args = mock_service.create_events_batch.call_args
            assert len(call_args[0][0]) == 10
            assert flushed is True

    async def test_배치_타임아웃_발동(self):
        """배치가 꽉 차지 않아도 플러시해야 한다 (타임아웃 시나리오)."""
        mock_factory, mock_session = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        events = []
        for _ in range(3):
            data = _make_valid_event_dict()
            event_request = EventConsumer._to_event_request(data)
            assert event_request is not None
            events.append(event_request)

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            mock_service = AsyncMock()
            mock_service.create_events_batch.return_value = {
                "created_count": 3,
                "failed_count": 0,
                "results": [],
            }
            mock_service_cls.return_value = mock_service

            flushed = await consumer._flush_batch(events)

            mock_service.create_events_batch.assert_called_once()
            call_args = mock_service.create_events_batch.call_args
            assert len(call_args[0][0]) == 3
            assert flushed is True

    async def test_빈_배치_플러시_시_서비스_호출_안함(self):
        """빈 배치를 플러시하면 서비스를 호출하지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            flushed = await consumer._flush_batch([])

            mock_service_cls.assert_not_called()
            assert flushed is True

    async def test_플러시_실패_시_에러_로깅_후_계속_동작(self):
        """플러시 중 오류가 발생하면 로깅만 수행하고 예외를 전파하지 않아야 한다."""
        mock_factory, mock_session = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        events = []
        for _ in range(5):
            data = _make_valid_event_dict()
            event_request = EventConsumer._to_event_request(data)
            assert event_request is not None
            events.append(event_request)

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            mock_service = AsyncMock()
            mock_service.create_events_batch.side_effect = RuntimeError("DB 연결 실패")
            mock_service_cls.return_value = mock_service

            # 예외가 전파되지 않고 실패를 반환해야 한다
            flushed = await consumer._flush_batch(events)
            assert flushed is False


# --- 소비자 시작/종료 테스트 ---


class TestConsumerLifecycle:
    """EventConsumer 시작/종료 수명주기 테스트."""

    async def test_stop_남은_배치_플러시(self):
        """종료 시 남은 배치가 플러시되어야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        # 배치에 이벤트 추가
        data = _make_valid_event_dict()
        event_request = EventConsumer._to_event_request(data)
        assert event_request is not None
        consumer._batch.append(event_request)

        # _flush_batch 모킹
        consumer._flush_batch = AsyncMock(return_value=True)

        await consumer.stop()

        consumer._flush_batch.assert_called_once()
        assert len(consumer._batch) == 0

    async def test_stop_플러시_실패_시_배치_유지(self):
        """종료 시 플러시에 실패하면 배치를 유지해야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        data = _make_valid_event_dict()
        event_request = EventConsumer._to_event_request(data)
        assert event_request is not None
        consumer._batch.append(event_request)

        consumer._flush_batch = AsyncMock(return_value=False)

        await consumer.stop()

        consumer._flush_batch.assert_called_once()
        assert len(consumer._batch) == 1

    async def test_stop_빈_배치일_때_플러시_안함(self):
        """종료 시 배치가 비어있으면 플러시하지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        consumer._flush_batch = AsyncMock()

        await consumer.stop()

        consumer._flush_batch.assert_not_called()


# --- 통합 시나리오 테스트 (모킹 기반) ---


def _make_mock_pubsub_and_redis(messages: list[dict]) -> tuple[MagicMock, MagicMock]:
    """Redis + PubSub 모킹을 생성한다.

    ``pubsub()`` 는 동기 메서드이므로 MagicMock을 사용한다.
    """
    message_index_holder = [0]

    async def mock_get_message(ignore_subscribe_messages=True, timeout=None):
        idx = message_index_holder[0]
        if idx < len(messages):
            message_index_holder[0] += 1
            return messages[idx]
        return None

    mock_pubsub = MagicMock()
    mock_pubsub.subscribe = AsyncMock()
    mock_pubsub.unsubscribe = AsyncMock()
    mock_pubsub.close = AsyncMock()
    mock_pubsub.get_message = mock_get_message

    mock_redis = MagicMock()
    mock_redis.pubsub.return_value = mock_pubsub

    return mock_pubsub, mock_redis


class TestConsumeLoopIntegration:
    """소비 루프 통합 시나리오 테스트 (Redis 모킹 기반)."""

    async def test_배치_크기_도달_시_자동_플러시_통합(self):
        """10건의 메시지 수신 시 자동으로 배치가 플러시되어야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        flush_call_count = 0
        flushed_sizes: list[int] = []

        async def mock_flush(batch):
            nonlocal flush_call_count
            flush_call_count += 1
            flushed_sizes.append(len(batch))
            return True

        consumer._flush_batch = mock_flush

        # 10건의 유효한 메시지 생성
        messages = []
        for _ in range(10):
            raw = _make_valid_msgpack_bytes()
            messages.append({"type": "message", "data": raw})

        # 10건 수신 후 종료 신호
        original_messages = list(messages)

        call_count_holder = [0]

        async def mock_get_message(ignore_subscribe_messages=True, timeout=None):
            idx = call_count_holder[0]
            call_count_holder[0] += 1
            if idx < len(original_messages):
                return original_messages[idx]
            # 10건 수신 후 소비자 종료
            consumer._running = False
            return None

        mock_pubsub = MagicMock()
        mock_pubsub.subscribe = AsyncMock()
        mock_pubsub.unsubscribe = AsyncMock()
        mock_pubsub.close = AsyncMock()
        mock_pubsub.get_message = mock_get_message

        mock_redis = MagicMock()
        mock_redis.pubsub.return_value = mock_pubsub

        consumer._redis = mock_redis
        consumer._running = True

        await consumer._consume_loop()

        # 10건이 배치 크기에 도달하여 1회 플러시되어야 한다
        assert flush_call_count == 1
        assert flushed_sizes[0] == 10

    async def test_잘못된_메시지_수신_시_소비자_계속_동작(self):
        """잘못된 형식의 메시지를 수신해도 소비자가 중단되지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        consumer._flush_batch = AsyncMock()

        # 잘못된 메시지 + 유효한 메시지
        all_messages = [
            {"type": "message", "data": b"\xff\xfe\xfd"},  # 잘못된 msgpack
            {"type": "message", "data": _make_valid_msgpack_bytes()},  # 유효
        ]

        call_count_holder = [0]

        async def mock_get_message(ignore_subscribe_messages=True, timeout=None):
            idx = call_count_holder[0]
            call_count_holder[0] += 1
            if idx < len(all_messages):
                return all_messages[idx]
            consumer._running = False
            return None

        mock_pubsub = MagicMock()
        mock_pubsub.subscribe = AsyncMock()
        mock_pubsub.unsubscribe = AsyncMock()
        mock_pubsub.close = AsyncMock()
        mock_pubsub.get_message = mock_get_message

        mock_redis = MagicMock()
        mock_redis.pubsub.return_value = mock_pubsub

        consumer._redis = mock_redis
        consumer._running = True

        await consumer._consume_loop()

        # 잘못된 메시지를 건너뛰고 유효한 메시지 1건이 배치에 남아 타임아웃 플러시
        assert consumer._flush_batch.call_count == 1


# --- 동적 배치 크기 조절 테스트 ---


class TestAdjustBatchSize:
    """EventConsumer._adjust_batch_size 동적 배치 크기 조절 테스트."""

    def test_초기_배치_크기_기본값(self):
        """초기 배치 크기가 DEFAULT_BATCH_SIZE(10)이어야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        assert consumer.batch_size == EventConsumer.DEFAULT_BATCH_SIZE
        assert consumer.batch_size == 10

    def test_지연_샘플_부족_시_크기_유지(self):
        """플러시 지연 샘플이 3개 미만이면 배치 크기를 조절하지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        # 2개만 추가 (3개 미만)
        consumer._flush_latencies.append(0.01)
        consumer._flush_latencies.append(0.02)

        consumer._adjust_batch_size()

        assert consumer.batch_size == EventConsumer.DEFAULT_BATCH_SIZE

    def test_지연_낮으면_배치_크기_증가(self):
        """평균 지연이 100ms 미만이면 배치 크기가 2 증가해야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        initial_size = consumer.batch_size

        # 평균 50ms (< 100ms 임계값)
        for _ in range(5):
            consumer._flush_latencies.append(0.05)

        consumer._adjust_batch_size()

        assert consumer.batch_size == initial_size + 2

    def test_지연_높으면_배치_크기_감소(self):
        """평균 지연이 500ms 초과이면 배치 크기가 2 감소해야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        initial_size = consumer.batch_size

        # 평균 800ms (> 500ms 임계값)
        for _ in range(5):
            consumer._flush_latencies.append(0.8)

        consumer._adjust_batch_size()

        assert consumer.batch_size == initial_size - 2

    def test_지연_중간이면_배치_크기_유지(self):
        """평균 지연이 100ms~500ms 사이이면 배치 크기를 유지해야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        initial_size = consumer.batch_size

        # 평균 200ms (100ms~500ms 사이)
        for _ in range(5):
            consumer._flush_latencies.append(0.2)

        consumer._adjust_batch_size()

        assert consumer.batch_size == initial_size

    def test_배치_크기_최소값_하한(self):
        """배치 크기가 MIN_BATCH_SIZE(5) 아래로 내려가지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        consumer._batch_size = EventConsumer.MIN_BATCH_SIZE

        # 높은 지연으로 감소 시도
        for _ in range(5):
            consumer._flush_latencies.append(1.0)

        consumer._adjust_batch_size()

        assert consumer.batch_size == EventConsumer.MIN_BATCH_SIZE

    def test_배치_크기_최대값_상한(self):
        """배치 크기가 MAX_BATCH_SIZE(50)을 초과하지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )
        consumer._batch_size = EventConsumer.MAX_BATCH_SIZE

        # 낮은 지연으로 증가 시도
        for _ in range(5):
            consumer._flush_latencies.append(0.01)

        consumer._adjust_batch_size()

        assert consumer.batch_size == EventConsumer.MAX_BATCH_SIZE


# --- 플러시 재시도 테스트 ---


class TestTryFlush:
    """EventConsumer._try_flush 재시도 로직 테스트."""

    async def test_첫_시도_성공_시_배치_비움(self):
        """플러시가 첫 시도에 성공하면 배치를 비워야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        # 배치에 이벤트 추가
        for _ in range(3):
            event = EventConsumer._to_event_request(_make_valid_event_dict())
            assert event is not None
            consumer._batch.append(event)

        consumer._flush_batch = AsyncMock(return_value=True)

        await consumer._try_flush()

        assert len(consumer._batch) == 0
        assert consumer._flush_batch.call_count == 1

    async def test_실패_후_재시도_성공(self):
        """첫 플러시 실패 후 재시도에서 성공하면 배치를 비워야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        for _ in range(3):
            event = EventConsumer._to_event_request(_make_valid_event_dict())
            assert event is not None
            consumer._batch.append(event)

        # 첫 번째 실패, 두 번째 성공
        consumer._flush_batch = AsyncMock(side_effect=[False, True])

        await consumer._try_flush()

        assert len(consumer._batch) == 0
        assert consumer._flush_batch.call_count == 2

    async def test_모든_재시도_실패_시_배치_보존(self):
        """FLUSH_RETRY_LIMIT회 모두 실패하면 배치를 보존해야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        for _ in range(3):
            event = EventConsumer._to_event_request(_make_valid_event_dict())
            assert event is not None
            consumer._batch.append(event)

        consumer._flush_batch = AsyncMock(return_value=False)

        await consumer._try_flush()

        # 배치가 보존되어야 한다
        assert len(consumer._batch) == 3
        assert consumer._flush_batch.call_count == EventConsumer.FLUSH_RETRY_LIMIT

    async def test_성공_후_배치_크기_조절_호출(self):
        """플러시 성공 후 _adjust_batch_size가 호출되어야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        event = EventConsumer._to_event_request(_make_valid_event_dict())
        assert event is not None
        consumer._batch.append(event)

        consumer._flush_batch = AsyncMock(return_value=True)

        with patch.object(consumer, "_adjust_batch_size") as mock_adjust:
            await consumer._try_flush()

            mock_adjust.assert_called_once()


# --- 플러시 메트릭 기록 테스트 ---


class TestFlushMetrics:
    """_flush_batch의 Prometheus 메트릭 기록 검증."""

    async def test_성공_시_지연_히스토리_기록(self):
        """플러시 성공 시 지연이 _flush_latencies에 기록되어야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        events = []
        for _ in range(3):
            event = EventConsumer._to_event_request(_make_valid_event_dict())
            assert event is not None
            events.append(event)

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            mock_service = AsyncMock()
            mock_service.create_events_batch.return_value = {
                "created_count": 3,
                "failed_count": 0,
                "results": [],
            }
            mock_service_cls.return_value = mock_service

            assert len(consumer._flush_latencies) == 0

            await consumer._flush_batch(events)

            # 지연 히스토리에 1개 기록
            assert len(consumer._flush_latencies) == 1
            assert consumer._flush_latencies[0] >= 0

    async def test_실패_시_지연_히스토리_미기록(self):
        """플러시 실패 시 지연이 _flush_latencies에 기록되지 않아야 한다."""
        mock_factory, _ = _make_mock_session_factory()
        consumer = EventConsumer(
            redis_url="redis://localhost:6379/0",
            session_factory=mock_factory,
        )

        events = []
        for _ in range(3):
            event = EventConsumer._to_event_request(_make_valid_event_dict())
            assert event is not None
            events.append(event)

        with patch("app.workers.event_consumer.FittingService") as mock_service_cls:
            mock_service = AsyncMock()
            mock_service.create_events_batch.side_effect = RuntimeError("DB 오류")
            mock_service_cls.return_value = mock_service

            await consumer._flush_batch(events)

            # 실패 시 지연 히스토리에 기록하지 않음
            assert len(consumer._flush_latencies) == 0
