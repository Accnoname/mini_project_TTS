import logging
from time import perf_counter
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import database
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from routers.products import router as products_router
from routers.admin import router as admin_router
from routers.auth import router as auth_router
from routers.user import router as user_router

# Cấu hình logging chuẩn Python: ghi lại thời gian, mức độ (INFO/WARNING/ERROR), tên logger và nội dung.
# Giúp theo dõi luồng chạy và debug lỗi trên server thay vì dùng print().
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("auth_api")


# Lifespan quản lý vòng đời ứng dụng:
# Code trước `yield` chạy 1 lần khi server khởi động (startup); code sau `yield` chạy khi tắt server (shutdown).
@asynccontextmanager
async def lifespan(app: FastAPI):
    with database.engine.connect() as connection:
        connection.execute(text("SELECT version FROM catalog_state WHERE id = 1")).one()
    logger.info("Database ready (schema managed by Alembic)")
    yield


app = FastAPI(
    title="Mini Project TTS - Week 3 Database API",
    version="3.0.0",
    lifespan=lifespan,
)


# Custom Exception Handler cho HTTPException (401, 403, 404, 409...):
# Ép mọi lỗi HTTP trả về cùng một format JSON thống nhất để Frontend dễ parse.
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    logger.warning("HTTP %s on %s %s: %s", exc.status_code, request.method, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"status_code": exc.status_code, "detail": exc.detail}},
        headers=exc.headers,
    )


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    # Exception strings can contain SQL parameters; only log the failure class.
    logger.error("Database failure on %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(status_code=503, content={"error": {"status_code": 503, "detail": "Database is unavailable"}})


# Custom Exception Handler cho lỗi Validation (422):
# Kích hoạt tự động khi client gửi sai kiểu dữ liệu hoặc thiếu field so với Pydantic Schema.
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning("Validation error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "status_code": 422,
                "detail": "Validation failed",
                "errors": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()],
            }
        },
    )


# Gắn các router con vào app chính để tách module gọn gàng.
app.include_router(auth_router)
app.include_router(auth_router, prefix="/auth", include_in_schema=False)
app.include_router(user_router)
app.include_router(products_router)
app.include_router(admin_router)


@app.middleware("http")
async def request_timing(request: Request, call_next):
    started = perf_counter()
    response = await call_next(request)
    elapsed = (perf_counter() - started) * 1000
    response.headers["X-Response-Ms"] = f"{elapsed:.3f}"
    logger.info("request method=%s path=%s status=%s response_ms=%.3f", request.method, request.url.path, response.status_code, elapsed)
    return response


@app.get("/ping", tags=["health"])
def ping():
    """Health-check endpoint để kiểm tra server có đang sống hay không."""
    return {"message": "pong"}


@app.get("/ready", tags=["health"])
def ready():
    from services import redis_store
    from services.sync import mongo_db
    from redis import RedisError
    from pymongo.errors import PyMongoError
    try:
        with database.engine.connect() as connection:
            connection.execute(text("SELECT version FROM catalog_state WHERE id=1")).one()
        redis_store.client.ping()
        mongo_db.command("ping")
    except (RedisError, PyMongoError, SQLAlchemyError):
        raise HTTPException(503, "A backing service is unavailable") from None
    return {"status": "ready"}
