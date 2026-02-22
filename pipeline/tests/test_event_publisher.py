"""EventPublisher 단위 테스트.

파이프라인 이벤트 발행 모듈의 직렬화, 발행, 에러 처리를 검증한다.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch
from uuid import uuid4

from redis.exceptions import ConnectionError as RedisConnectionError

import msgpack
import pytest

from core.event_publisher import EventPublisher
from core.types import FitResult

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_fit_result(**overrides) -> FitResult:
    """테스트용 FitResult를 생성한다."""
    defaults = {
        "fit_scores": {
            "chest": 0.72,
            "shoulder": 0.85,
            "waist": 0.78,
            "sleeve": 0.88,
        },
        "fit_classes": {
            "chest": "regular",
            "shoulder": "regular",
            "waist": "regular",
            "sleeve": "regular",
        },
        "overall_class": "regular",
        "confidence": 0.92,
        "recommendation": "M",
    }
    defaults.update(overrides)
    return FitResult(**defaults)


def _make_empty_fit_result() -> FitResult:
    """기본값만 가진 빈 FitResult를 생성한다."""
    return FitResult()


# BE-026 소비자가 기대하는 필수 키 목록
BE026_REQUIRED_KEYS = {
    "session_id",
    "garment_id",
    "selected_size",
    "fit_class",
    "fit_scores",
    "confidence",
    "recommendation",
}


# ===========================================================================
# 직렬화 테스트
# ===========================================================================


class TestSerialize:
    """EventPublisher._serialize 직렬화 테스트."""

    def test_직렬화_유효한_FitResult(self) -> None:
        """FitResult → msgpack → unpackb 시 원본 데이터와 일치해야 한다."""
        fit_result = _make_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())
        selected_size = "M"

        raw = EventPublisher._serialize(fit_result, session_id, garment_id, selected_size)
        decoded = msgpack.unpackb(raw, raw=False)

        assert decoded["session_id"] == session_id
        assert decoded["garment_id"] == garment_id
        assert decoded["selected_size"] == "M"
        assert decoded["fit_class"] == "regular"
        assert decoded["confidence"] == pytest.approx(0.92)
        assert decoded["recommendation"] == "M"
        assert decoded["fit_scores"]["chest"] == pytest.approx(0.72)
        assert decoded["fit_scores"]["shoulder"] == pytest.approx(0.85)
        assert decoded["fit_scores"]["waist"] == pytest.approx(0.78)
        assert decoded["fit_scores"]["sleeve"] == pytest.approx(0.88)

    def test_직렬화_빈_FitResult(self) -> None:
        """기본값만 가진 FitResult도 직렬화에 성공해야 한다."""
        fit_result = _make_empty_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())

        raw = EventPublisher._serialize(fit_result, session_id, garment_id, "M")
        decoded = msgpack.unpackb(raw, raw=False)

        assert decoded["session_id"] == session_id
        assert decoded["garment_id"] == garment_id
        assert decoded["fit_class"] == "regular"
        assert decoded["fit_scores"] == {}
        assert decoded["confidence"] == 0.0
        assert decoded["recommendation"] == "M"

    def test_발행_메시지_BE026_호환(self) -> None:
        """직렬화된 메시지가 BE-026 소비자가 기대하는 키를 모두 포함해야 한다."""
        fit_result = _make_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())

        raw = EventPublisher._serialize(fit_result, session_id, garment_id, "L")
        decoded = msgpack.unpackb(raw, raw=False)

        # BE-026 소비자 필수 키 검증
        assert BE026_REQUIRED_KEYS.issubset(decoded.keys()), (
            f"누락된 키: {BE026_REQUIRED_KEYS - decoded.keys()}"
        )

        # fit_scores 내부 키 검증 (BE-026 FitScoresDTO 요구사항)
        fit_score_keys = set(decoded["fit_scores"].keys())
        expected_score_keys = {"chest", "shoulder", "waist", "sleeve"}
        assert expected_score_keys.issubset(fit_score_keys), (
            f"fit_scores 누락 키: {expected_score_keys - fit_score_keys}"
        )

    def test_직렬화_fit_scores_값_타입(self) -> None:
        """직렬화된 fit_scores의 값이 숫자 타입이어야 한다."""
        fit_result = _make_fit_result()
        raw = EventPublisher._serialize(fit_result, str(uuid4()), str(uuid4()), "M")
        decoded = msgpack.unpackb(raw, raw=False)

        for key, value in decoded["fit_scores"].items():
            assert isinstance(value, (int, float)), (
                f"fit_scores[{key}]의 타입이 숫자가 아님: {type(value)}"
            )


# ===========================================================================
# 발행 테스트
# ===========================================================================


class TestPublish:
    """EventPublisher.publish 비동기 발행 테스트."""

    async def test_발행_성공(self) -> None:
        """mock Redis에 publish가 정확히 1회 호출되어야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        mock_redis = AsyncMock()
        mock_redis.publish = AsyncMock(return_value=1)
        publisher._redis = mock_redis

        fit_result = _make_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())

        result = await publisher.publish(fit_result, session_id, garment_id, "M")

        assert result is True
        mock_redis.publish.assert_called_once()

        # 호출 인자 검증: 채널명과 바이너리 페이로드
        call_args = mock_redis.publish.call_args
        assert call_args[0][0] == EventPublisher.CHANNEL
        assert isinstance(call_args[0][1], bytes)

    async def test_발행_실패_시_로그만_남김(self) -> None:
        """mock Redis가 예외를 발생시키면 False를 반환하고 예외를 전파하지 않아야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        mock_redis = AsyncMock()
        mock_redis.publish = AsyncMock(side_effect=RedisConnectionError("Redis 연결 실패"))
        publisher._redis = mock_redis

        fit_result = _make_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())

        # 예외가 전파되지 않아야 한다
        result = await publisher.publish(fit_result, session_id, garment_id, "M")

        assert result is False

    async def test_발행_Redis_미연결_시_False_반환(self) -> None:
        """Redis 연결이 없을 때 False를 반환해야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")
        # _redis가 None인 상태 (connect 미호출)

        fit_result = _make_fit_result()
        result = await publisher.publish(fit_result, str(uuid4()), str(uuid4()), "M")

        assert result is False

    async def test_발행_페이로드_역직렬화_검증(self) -> None:
        """발행된 페이로드를 역직렬화하면 원본 데이터와 일치해야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        captured_payload: list[bytes] = []

        async def capture_publish(channel: str, data: bytes) -> int:
            """발행 호출을 가로채 페이로드를 저장한다."""
            captured_payload.append(data)
            return 1

        mock_redis = AsyncMock()
        mock_redis.publish = capture_publish
        publisher._redis = mock_redis

        fit_result = _make_fit_result()
        session_id = str(uuid4())
        garment_id = str(uuid4())

        await publisher.publish(fit_result, session_id, garment_id, "L")

        assert len(captured_payload) == 1
        decoded = msgpack.unpackb(captured_payload[0], raw=False)
        assert decoded["session_id"] == session_id
        assert decoded["garment_id"] == garment_id
        assert decoded["selected_size"] == "L"
        assert decoded["fit_class"] == "regular"


# ===========================================================================
# 연결/종료 테스트
# ===========================================================================


class TestConnectionLifecycle:
    """EventPublisher 연결 수명주기 테스트."""

    async def test_connect_Redis_연결_성공(self) -> None:
        """connect 호출 시 Redis.from_url과 ping이 실행되어야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        mock_redis_instance = AsyncMock()
        mock_redis_instance.ping = AsyncMock(return_value=True)

        with patch(
            "core.event_publisher.Redis.from_url",
            return_value=mock_redis_instance,
        ) as mock_from_url:
            await publisher.connect()

            mock_from_url.assert_called_once_with(
                "redis://localhost:6379/0",
                decode_responses=False,
            )
            mock_redis_instance.ping.assert_called_once()
            assert publisher._redis is mock_redis_instance

    async def test_close_Redis_연결_종료(self) -> None:
        """close 호출 시 Redis 연결이 종료되고 _redis가 None이 되어야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        mock_redis = AsyncMock()
        publisher._redis = mock_redis

        await publisher.close()

        mock_redis.close.assert_called_once()
        assert publisher._redis is None

    async def test_close_연결없을_때_안전(self) -> None:
        """Redis 연결이 없는 상태에서 close를 호출해도 에러가 발생하지 않아야 한다."""
        publisher = EventPublisher(redis_url="redis://localhost:6379/0")

        # _redis가 None인 상태에서 호출
        await publisher.close()  # 예외 없이 통과해야 함
