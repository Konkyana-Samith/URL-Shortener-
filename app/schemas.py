"""
schemas.py — Pydantic models for request validation

Pydantic is FastAPI's built-in validation library. When a form or JSON body
arrives at a route, FastAPI feeds it through the relevant Pydantic model first.
If the data doesn't match, FastAPI automatically returns a 422 Unprocessable
Entity error with a clear message — before your route function even runs.

Think of schemas as "contracts":
  - SQLAlchemy models  → describe the database shape
  - Pydantic schemas   → describe what data is allowed IN and OUT of the API

Interview talking point:
  "I separate DB models from API schemas deliberately. The SQLAlchemy model
   has internal fields like `id` and `created_at` that I don't want users to
   send. Pydantic schemas let me control exactly what goes in and out."
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl, field_validator


class URLCreate(BaseModel):
    """
    Schema for the 'create short URL' form submission.

    Fields:
      original_url  — the long URL to shorten (required)
      custom_alias  — optional user-chosen short code (e.g. "my-blog")
      expires_in_days — optional integer: how many days until the link expires
    """

    original_url: HttpUrl  # Pydantic validates this is a real URL format
    custom_alias: Optional[str] = None
    expires_in_days: Optional[int] = None

    @field_validator("custom_alias")
    @classmethod
    def alias_must_be_alphanumeric(cls, v: Optional[str]) -> Optional[str]:
        """
        Custom aliases can only contain letters, digits, and hyphens.
        This prevents SQL injection vectors through the short_code path parameter
        and keeps URLs clean.

        Why not just rely on the DB unique constraint?
        The DB catches duplicates, but it won't catch invalid characters.
        Defense in depth: validate early, fail fast.
        """
        if v is None:
            return v
        if not all(c.isalnum() or c == "-" for c in v):
            raise ValueError("Custom alias may only contain letters, numbers, and hyphens.")
        if len(v) < 3 or len(v) > 50:
            raise ValueError("Custom alias must be between 3 and 50 characters.")
        return v

    @field_validator("expires_in_days")
    @classmethod
    def expiry_must_be_positive(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v < 1:
            raise ValueError("Expiry must be at least 1 day.")
        return v


class URLResponse(BaseModel):
    """
    Schema for what we send BACK to the user after creating a short URL.
    Only exposes fields that are safe and useful to share.
    """

    short_code: str
    original_url: str
    clicks: int
    created_at: datetime
    expires_at: Optional[datetime]

    # orm_mode (now called from_attributes in Pydantic v2) lets Pydantic
    # read data directly from a SQLAlchemy model object (attribute access)
    # instead of requiring a plain dict.
    model_config = {"from_attributes": True}
