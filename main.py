import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from database import create_db_and_tables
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
    create_db_and_tables()
    logger.info("Database initialized and app started")
    yield


app = FastAPI(
    title="Auth API Demo",
    root_path=os.getenv("ROOT_PATH", ""),
    version="1.0.0",
    lifespan=lifespan,
)


# Custom Exception Handler cho HTTPException (401, 403, 404, 409...):
# Ép mọi lỗi HTTP trả về cùng một format JSON thống nhất để Frontend dễ parse.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning("HTTP %s on %s %s: %s", exc.status_code, request.method, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"status_code": exc.status_code, "detail": exc.detail}},
        headers=exc.headers,
    )


# Custom Exception Handler cho lỗi Validation (422):
# Kích hoạt tự động khi client gửi sai kiểu dữ liệu hoặc thiếu field so với Pydantic Schema.
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning("Validation error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "status_code": status.HTTP_422_UNPROCESSABLE_ENTITY,
                "detail": "Validation failed",
                "errors": exc.errors(),
            }
        },
    )


# Gắn các router con vào app chính để tách module gọn gàng.
app.include_router(auth_router)
app.include_router(auth_router, prefix="/auth", include_in_schema=False)
app.include_router(user_router)


@app.get("/ping", tags=["health"])
def ping():
    """Health-check endpoint để kiểm tra server có đang sống hay không."""
    return {"message": "pong"}
