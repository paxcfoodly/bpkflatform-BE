"""
BPK Hub — 알림 Pydantic Schemas
"""
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import NotificationType


class NotificationListItem(BaseModel):
    """알림 목록 아이템."""
    id: str
    type: NotificationType
    title: str
    message: str
    link_url: str | None = None
    is_read: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationReadResponse(BaseModel):
    """알림 읽음 처리 응답."""
    id: str
    is_read: bool = True


class UnreadCountResponse(BaseModel):
    """읽지 않은 알림 수 응답."""
    unread_count: int = 0
