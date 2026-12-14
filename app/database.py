"""
Database setup.

Beginner note: we use SQLite (a single file, zero setup) by default.
To scale up, just point DATABASE_URL at PostgreSQL — no code changes needed:

    DATABASE_URL=postgresql+psycopg://user:pass@host:5432/inventory
"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Default: inventory.db in the project folder, no matter where you start the server from.
DEFAULT_DB = Path(__file__).resolve().parent.parent / "inventory.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB.as_posix()}")

# SQLite needs this flag so FastAPI's worker threads can share the connection.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """All our tables (models) inherit from this."""


def get_db():
    """Give each API request its own database session, and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
