"""
BPK Hub — Common response/request schemas following api-spec.md format.
"""
from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class MetaResponse(BaseModel):
    """Common metadata in all responses."""
    timestamp: datetime = Field(default_factory=lambda: datetime.utcnow())


class PaginationMeta(MetaResponse):
    """Pagination metadata for list responses."""
    page: int
    limit: int
    total: int
    total_pages: int = Field(alias="totalPages")
    has_next: bool = Field(alias="hasNext")
    has_prev: bool = Field(alias="hasPrev")

    model_config = {"populate_by_name": True}


class SuccessResponse(BaseModel, Generic[T]):
    """Wrapping for successful responses."""
    success: bool = True
    data: T
    meta: MetaResponse = Field(default_factory=MetaResponse)


class PaginatedResponse(BaseModel, Generic[T]):
    """Wrapping for paginated list responses."""
    success: bool = True
    data: list[T]
    meta: PaginationMeta


class ErrorDetail(BaseModel):
    """Individual validation error."""
    field: str
    message: str


class ErrorBody(BaseModel):
    """Error response body."""
    code: str
    message: str
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    """Wrapping for error responses."""
    success: bool = False
    error: ErrorBody
    meta: MetaResponse = Field(default_factory=MetaResponse)


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    version: str
    environment: str
