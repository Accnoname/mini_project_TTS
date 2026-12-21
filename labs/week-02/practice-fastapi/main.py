import os
import pymysql
import redis
from fastapi import FastAPI, HTTPException

app = FastAPI(title="Docker Practice API", root_path="/api")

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


@app.get("/database")
def database_status():
    try:
        with pymysql.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            user=os.getenv("MYSQL_USER", "practice"),
            password=os.environ["MYSQL_PASSWORD"],
            database=os.getenv("MYSQL_DATABASE", "docker_practice"),
            connect_timeout=3,
            read_timeout=3,
            write_timeout=3,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
    except (pymysql.MySQLError, KeyError):
        raise HTTPException(status_code=503, detail="MySQL is unavailable") from None
    return {"database": "mysql", "status": "connected"}
