import logging

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db
from app.auth import AuthMiddleware

logger = logging.getLogger("checker")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger.info("Starting Checker — debug=%s", settings.debug)
    init_db()
    yield


app = FastAPI(title="Checker", lifespan=lifespan)

app.add_middleware(AuthMiddleware)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

from app.routers import pages, api_check, api_history, api_regulations  # noqa: E402

app.include_router(pages.router)
app.include_router(api_check.router, prefix="/api")
app.include_router(api_history.router, prefix="/api")
app.include_router(api_regulations.router, prefix="/api")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    if settings.debug:
        detail = f"{type(exc).__name__}: {str(exc)}"
    else:
        detail = "Внутренняя ошибка сервера"
    return JSONResponse(status_code=500, content={"detail": detail})
