"""SQLAlchemy table definitions."""

from sqlalchemy import Boolean, Column, DateTime, MetaData, String, Table, func, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import registry

# Portable UUID type: native on PostgreSQL, string on other dialects.
UUID = String().with_variant(postgresql.UUID(as_uuid=True), "postgresql")

metadata = MetaData()
mapper_registry = registry(metadata=metadata)

users_table = Table(
    "users",
    metadata,
    Column("id", UUID, primary_key=True),
    Column("email", String(320), nullable=False, unique=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("password_hash", String(128), nullable=False),
    Column("is_active", Boolean, nullable=False, server_default=text("true")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
