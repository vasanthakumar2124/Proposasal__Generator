import logging

import redis.asyncio as redis
from typing import Optional
from app.config.settings import settings

logger = logging.getLogger("proposalcraft.cache.redis")

redis_client: Optional[redis.Redis] = None


async def connect_to_redis() -> None:
    global redis_client
    if not settings.REDIS_URL:
        return
    redis_client = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        max_connections=20,
        protocol=2,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        await redis_client.ping()
    except Exception as e:
        logger.warning("Redis unavailable, continuing without it: %s", e)
        await redis_client.close()
        redis_client = None


async def close_redis_connection() -> None:
    global redis_client
    if redis_client:
        try:
            await redis_client.close()
        except Exception as e:
            logger.debug("Redis close failed: %s", e)
        redis_client = None


async def get_redis() -> Optional[redis.Redis]:
    return redis_client
