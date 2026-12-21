import os
import redis
from fastapi import FastAPI

app = FastAPI(title="Docker Practice API")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


@app.get("/ping")
def ping():
    return {
        "message": "pong",
        "env": os.getenv("APP_ENV", "dev"),
    }


@app.get("/visit")
def visit():
    count = r.incr("visits")
    return {"visits": count, "redis_host": REDIS_HOST}
