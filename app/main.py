"""Точка входа: сборка приложения «Интернет-аптека»."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import pages
from .config import BASE_DIR
from .database import Base, SessionLocal, engine
from .routers import auth, cart, catalog, orders
from .seed import seed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="Интернет-аптека", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
for module in (auth, catalog, cart, orders, pages):
    app.include_router(module.router)


@app.exception_handler(HTTPException)
async def show_error(request: Request, exc: HTTPException):
    """Для API ошибка возвращается в JSON, для страниц - в виде HTML."""
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exc)
    message = "Страница не найдена" if exc.detail == "Not Found" else exc.detail
    return pages.templates.TemplateResponse(
        request,
        "error.html",
        {
            "user": None,
            "cart_count": 0,
            "code": exc.status_code,
            "message": message,
        },
        status_code=exc.status_code,
    )
