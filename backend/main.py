from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import os

from backend.api.router import router
from backend.settings import FRONTEND_ORIGINS

app = FastAPI(title="BeautyVids API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)
app.include_router(router)


@app.on_event("startup")
def run_database_migrations() -> None:
    # Keep the service schema current on deployment, including existing databases.
    migration_config = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    command.upgrade(migration_config, "head")
