"""
models.py — SQLAlchemy ORM model for the URL table

This is where we define the database schema using Python classes.
Each class → one table. Each class attribute → one column.

Interview talking point:
  "I keep my schema minimal on purpose. Every column has a clear job:
   short_code is the key, original_url is the value, clicks is a simple
   counter, and expires_at is an optional datetime I check on every redirect.
   No background jobs needed."
"""

from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, func

from app.database import Base


class URL(Base):
    """
    Represents one shortened URL record.

    Table name: urls
    """

    __tablename__ = "urls"

    # Primary key — auto-incrementing integer. SQLite handles this natively.
    # We don't expose this ID to users; it's internal bookkeeping only.
    id = Column(Integer, primary_key=True, index=True)

    # The original long URL the user submitted.
    # nullable=False means the database enforces this — can't insert a row without it.
    original_url = Column(String, nullable=False)

    # The 6-character code we generate (e.g. "aB3x9Z") or the user's custom alias.
    # unique=True creates a UNIQUE index in SQLite — fast lookups + no duplicates.
    # index=True alone would allow duplicates; unique=True implies an index too.
    short_code = Column(String, unique=True, index=True, nullable=False)

    # How many times this short link has been clicked.
    # default=0 is a Python-side default (SQLAlchemy sets it before INSERT).
    # server_default would set it at the DB level — either works for SQLite.
    clicks = Column(Integer, default=0, nullable=False)

    # When this link was created. func.now() calls the DB's current timestamp.
    # This records server time, not the user's local time.
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Optional expiry datetime. NULL means the link never expires.
    # We check this in the redirect route: if expires_at < now → return 410 Gone.
    expires_at = Column(DateTime, nullable=True)
