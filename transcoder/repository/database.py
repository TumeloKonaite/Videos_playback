import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://beautyvids:dev-only-db-password@localhost:5432/beautyvids"
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def session_scope():
    """Yield a transaction-scoped session for repository operations."""
    return SessionLocal.begin()
