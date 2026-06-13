"""SQLAlchemy engine, session factory, and declarative base.

A single ``Base`` is shared by every model so Alembic can autogenerate
migrations from ``Base.metadata``.
"""

from collections.abc import Generator
from datetime import datetime

from sqlalchemy import create_engine, func
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    sessionmaker,
)

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    """Adds a server-set ``created_at`` to a model."""

    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
