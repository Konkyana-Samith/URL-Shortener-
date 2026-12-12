"""
database.py — SQLite connection via SQLAlchemy

Why SQLAlchemy instead of raw sqlite3?
  - Gives us an ORM (Object Relational Mapper): we write Python classes,
    SQLAlchemy translates them into SQL.
  - Handles connection pooling and session lifecycle for us.
  - If we ever migrate to PostgreSQL, we only change the DATABASE_URL string —
    zero other code changes.

Interview talking point:
  "SQLite stores the entire database in a single file (url_shortener.db).
   It's perfect for development and low-traffic apps. The bottleneck would be
   concurrent writes — SQLite locks the whole file per write. At that point
   I'd switch to PostgreSQL, changing only the connection string here."
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# SQLite URL format: sqlite:///relative/path/to/file.db
# The three slashes mean "relative path from current working directory".
# For an absolute path you'd use four slashes: sqlite:////absolute/path/...
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./url_shortener.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

# check_same_thread=False is required for SQLite when used with FastAPI.
# By default SQLite only allows the thread that created the connection to use it.
# FastAPI can handle requests on different threads, so we disable that check.
# This is safe because SQLAlchemy manages its own connection-per-session logic.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)

# SessionLocal is a factory. Each call to SessionLocal() gives us a fresh
# database session (transaction). We open one per request and close it after.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Base class that all our ORM models will inherit from.
# SQLAlchemy uses this to discover which classes map to which tables.
class Base(DeclarativeBase):
    pass


def get_db():
    """
    FastAPI dependency: yields a database session for one request, then closes it.

    Usage in a route:
        @app.get("/example")
        def example(db: Session = Depends(get_db)):
            ...

    The try/finally guarantees the session is closed even if the route raises
    an exception — no leaked connections.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
