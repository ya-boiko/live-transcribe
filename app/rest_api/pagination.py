"""Pagination support for API endpoints.

The response side lives in ``response_envelope``: wrap the page in
``Envelope(data=items, meta=PaginationMeta(...))``.
"""

from fastapi import Query


class PaginationParams:
    """FastAPI Depends()-compatible pagination query parameters."""

    def __init__(
        self,
        limit: int = Query(20, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ):
        self.limit = limit
        self.offset = offset
