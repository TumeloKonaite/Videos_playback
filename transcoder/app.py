from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from transcoder.api.router import router

app = FastAPI(title="BeautyVids Transcoding Service")
app.include_router(router)


@app.on_event("startup")
def apply_schema_migration() -> None:
    config = Config(str(Path(__file__).resolve().parent / "alembic.ini"))
    command.upgrade(config, "head")


