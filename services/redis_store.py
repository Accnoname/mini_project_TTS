from fastapi import HTTPException
from redis import Redis, RedisError
from config import REDIS_URL

client = Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)


def auth_call(method, *args, **kwargs):
    try:
        return getattr(client, method)(*args, **kwargs)
    except RedisError:
        raise HTTPException(503, "Authentication session store is unavailable") from None
