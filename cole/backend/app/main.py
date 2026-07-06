"""COLE API entrypoint.

UNCLASSIFIED prototype. All data is SYNTHETIC / TRAINING DATA — NOT ACCREDITED.
No outbound network calls at runtime (air-gap friendly).
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .api import routers
from .config import settings
from .db import SessionLocal, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.seed_on_start:
        from .seed.loader import seed_all

        db = SessionLocal()
        try:
            seed_all(db)
        finally:
            db.close()
    yield


app = FastAPI(title="COLE API", version=__version__, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in routers:
    app.include_router(r)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": __version__,
        "classification": settings.classification,
        "data_notice": settings.data_notice,
    }
