from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from pathlib import Path
import os

from backend.api.router import router

app = FastAPI(title="BeautyVids API")
app.include_router(router)


@app.on_event("startup")
def run_database_migrations() -> None:
    # Keep the service schema current on deployment, including existing databases.
    migration_config = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    command.upgrade(migration_config, "head")
