"""Shared database base class and JSON helper type."""

from __future__ import annotations

from sqlalchemy import JSON, MetaData
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase

# Dialect-responsive JSON type (JSONB on Postgres, JSON on SQLite/others)
JSON_TYPE = JSON().with_variant(JSONB, "postgresql")

# Naming convention — produces deterministic, human-readable constraint names
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared declarative base with a naming convention applied to metadata."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
