"""Redis 캐시 레이어 모듈.

의류 상세 조회 등에서 응답 DTO를 캐싱하여 DB 부하를 줄인다.
"""

import json

from redis.asyncio import Redis

from app.config import settings

_redis: Redis | None = None


async def get_redis() -> Redis:
    """Redis 클라이언트 싱글턴을 반환한다.

    최초 호출 시 연결을 생성하고 이후 재사용한다.

    Returns:
        비동기 Redis 클라이언트
    """
    global _redis
    if _redis is None:
        _redis = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
        )
    return _redis


async def close_redis() -> None:
    """Redis 연결을 종료한다.

    앱 종료 시 lifespan에서 호출한다.
    """
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None


async def get_cached(prefix: str, key: str) -> dict | None:
    """캐시에서 데이터를 조회한다.

    Args:
        prefix: 캐시 키 접두사 (예: "garment")
        key: 캐시 키 (예: SKU 코드)

    Returns:
        캐시된 딕셔너리 또는 None (미스 시)
    """
    redis = await get_redis()
    cache_key = f"autofit:{prefix}:{key}"
    data = await redis.get(cache_key)
    if data is None:
        return None
    return json.loads(data)


async def set_cached(prefix: str, key: str, value: dict, ttl: int = 300) -> None:
    """데이터를 캐시에 저장한다.

    Args:
        prefix: 캐시 키 접두사
        key: 캐시 키
        value: 저장할 딕셔너리 (JSON 직렬화 가능해야 함)
        ttl: 캐시 유효 시간 (초, 기본 5분)
    """
    redis = await get_redis()
    cache_key = f"autofit:{prefix}:{key}"
    await redis.set(cache_key, json.dumps(value, default=str), ex=ttl)


async def invalidate(prefix: str, key: str) -> None:
    """특정 캐시 항목을 삭제한다.

    Args:
        prefix: 캐시 키 접두사
        key: 삭제할 캐시 키
    """
    redis = await get_redis()
    cache_key = f"autofit:{prefix}:{key}"
    await redis.delete(cache_key)


async def invalidate_pattern(prefix: str) -> None:
    """접두사에 해당하는 모든 캐시를 일괄 삭제한다.

    SCAN을 사용하여 키를 순회하므로 프로덕션에서 안전하다.

    Args:
        prefix: 삭제할 캐시 키 접두사 패턴
    """
    redis = await get_redis()
    pattern = f"autofit:{prefix}:*"
    cursor = 0
    while True:
        cursor, keys = await redis.scan(cursor=cursor, match=pattern, count=100)
        if keys:
            await redis.delete(*keys)
        if cursor == 0:
            break
