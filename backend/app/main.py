import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import router
from .audit import Refusal
from .config import settings
from .db import Base, SessionLocal, engine
from .seed import seed_if_empty
from .worker import tick

log = logging.getLogger("northstar")


async def _embedded_worker() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("worker tick failed")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db, workflow=settings.seed_workflow)
    task = asyncio.create_task(_embedded_worker()) if settings.embed_worker else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Northstar CLM API", version="4.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(Refusal)
async def refusal(_: Request, exc: Refusal):
    return JSONResponse(status_code=exc.status, content={"detail": {"code": exc.code, "message": exc.message, **exc.extra}})


app.include_router(router)
