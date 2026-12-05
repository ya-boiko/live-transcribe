"""Standard response envelope.

Every endpoint should wrap its return value explicitly:
    return Envelope(data=user)
    return Envelope(data=items, meta=PaginationMeta(total=100, limit=20, offset=0))
"""

from typing import Generic, TypeVar

from pydantic import BaseModel

DataT = TypeVar("DataT")
MetaT = TypeVar("MetaT")


class Envelope(BaseModel, Generic[DataT, MetaT]):
    data: DataT
    meta: MetaT = None  # type: ignore[assignment]


class PaginationMeta(BaseModel):
    total: int
    limit: int
    offset: int
