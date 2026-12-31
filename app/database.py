"""Database connection and tables (similar to JPA entities in Java)."""
import os
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# SQLite by default. Set DATABASE_URL to use PostgreSQL.
url = os.getenv("DATABASE_URL", "sqlite:///apiwatch.db")
url = url.replace("postgres://", "postgresql://", 1)
url = url.replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(url)
Session = sessionmaker(engine)


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]


class Monitor(Base):
    __tablename__ = "monitors"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    url: Mapped[str]
    fail_count: Mapped[int] = mapped_column(default=0)
    alerted: Mapped[bool] = mapped_column(default=False)


class Check(Base):
    __tablename__ = "checks"
    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[int] = mapped_column(ForeignKey("monitors.id"))
    status_code: Mapped[int | None]
    response_ms: Mapped[int]
    is_up: Mapped[bool]
    checked_at: Mapped[datetime] = mapped_column(default=now)


Base.metadata.create_all(engine)
