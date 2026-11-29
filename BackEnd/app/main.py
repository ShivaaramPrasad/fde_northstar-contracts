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


# Interactive docs only where it is safe: local and staging. Anything else (production) serves no /docs, /redoc or /openapi.json.
_docs_on = settings.environment in ("local", "staging")
app = FastAPI(
    title="Northstar CLM API",
    version="4.0.0",
    lifespan=lifespan,
    description="Supplier and contract lifecycle management. Sign in at POST /api/v1/auth/login, then send the token as a Bearer header.",
    openapi_url="/openapi.json" if _docs_on else None,
    docs_url="/docs" if _docs_on else None,
    redoc_url=None,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(Refusal)
async def refusal(_: Request, exc: Refusal):
    return JSONResponse(status_code=exc.status, content={"detail": {"code": exc.code, "message": exc.message, **exc.extra}})


app.include_router(router)
