"""
BPK Hub — Community Pydantic schemas for request/response.
Covers Post CRUD, Comment CRUD, Like toggle, Scrap toggle, File upload.
"""
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import BoardType


# ── Post schemas ─────────────────────────────────────────────────────────────

class PostCreate(BaseModel):
    """게시글 작성 요청."""
    board_type: BoardType
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)


class PostUpdate(BaseModel):
    """게시글 수정 요청 (board_type 변경 불가)."""
    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = Field(None, min_length=1)


class PostAuthor(BaseModel):
    """게시글/댓글 작성자 정보."""
    id: str
    name: str
    company_name: str | None = None

    model_config = {"from_attributes": True}


class FileItem(BaseModel):
    """게시글 첨부파일."""
    id: str
    url: str
    original_name: str
    mime_type: str
    size: int

    model_config = {"from_attributes": True}


class PostListItem(BaseModel):
    """게시글 목록 항목."""
    id: str
    board_type: str
    title: str
    status: str
    is_pinned: bool = False
    author_nickname: str
    author_company: str | None = None
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    is_liked: bool = False
    is_scrapped: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class PostDetail(BaseModel):
    """게시글 상세."""
    id: str
    board_type: str
    title: str
    content: str
    status: str
    is_pinned: bool = False
    author: PostAuthor
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    is_liked: bool = False
    is_scrapped: bool = False
    files: list[FileItem] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Comment schemas ──────────────────────────────────────────────────────────

class CommentCreate(BaseModel):
    """댓글/대댓글 작성 요청."""
    content: str = Field(..., min_length=1, max_length=1000)
    parent_id: str | None = None


class CommentUpdate(BaseModel):
    """댓글 수정 요청."""
    content: str = Field(..., min_length=1, max_length=1000)


class CommentResponse(BaseModel):
    """댓글 응답 (대댓글 포함)."""
    id: str
    content: str
    author_nickname: str
    author_company: str | None = None
    is_deleted: bool = False
    parent_id: str | None = None
    replies: list["CommentResponse"] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Like / Scrap schemas ────────────────────────────────────────────────────

class LikeResponse(BaseModel):
    """좋아요 토글 응답."""
    is_liked: bool
    like_count: int


class ScrapResponse(BaseModel):
    """스크랩 토글 응답."""
    is_scrapped: bool
    message: str


# ── File upload schema ───────────────────────────────────────────────────────

class FileUploadResponse(BaseModel):
    """파일 업로드 응답."""
    id: str
    url: str
    original_name: str
    mime_type: str
    size: int
