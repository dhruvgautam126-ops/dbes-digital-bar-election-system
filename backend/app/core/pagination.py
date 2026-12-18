"""Standard pagination query parameters and paginated response envelope."""

from math import ceil
from typing import Generic, List, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    """Validated pagination parameters."""

    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginatedResponse(BaseModel, Generic[T]):
    """Consistent paginated collection response."""

    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


def build_paginated_response(items: List[T], total: int, params: PageParams) -> dict:
    total_pages = max(1, ceil(total / params.page_size)) if total > 0 else 1
    return {
        "items": items,
        "total": total,
        "page": params.page,
        "page_size": params.page_size,
        "total_pages": total_pages,
    }
