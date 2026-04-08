"""
BPK Hub — SQLAlchemy ORM Models
Mirrors the Prisma schema exactly. 17 tables, 13 enums.
Uses cuid-style string PKs and snake_case column names.
"""
import uuid
from datetime import datetime, date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship, Mapped, mapped_column

from app.core.database import Base, _is_sqlite
from app.models.enums import (
    UserRole,
    UserStatus,
    ProductStatus,
    AnnouncementStatus,
    CommodityType,
    InquiryType,
    InquiryStatus,
    BoardType,
    PostStatus,
    ScrapTargetType,
    NotificationType,
    NewsType,
    FileTargetType,
    AiPackagingType,
    AiContentType,
)


def _cuid() -> str:
    """Generate a cuid-compatible unique id."""
    return str(uuid.uuid4().hex[:25])


# =============================================================================
# 1. User
# =============================================================================
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    company_name: Mapped[str | None] = mapped_column(String(100))
    business_number: Mapped[str | None] = mapped_column(String(20))
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="userrole", create_constraint=True),
        default=UserRole.USER,
        nullable=False,
    )
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, name="userstatus", create_constraint=True),
        default=UserStatus.PENDING,
        nullable=False,
    )
    profile_image_url: Mapped[str | None] = mapped_column(String(500))

    # Email verification
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    email_verify_token: Mapped[str | None] = mapped_column(String(255))
    email_verify_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Password reset
    reset_password_token: Mapped[str | None] = mapped_column(String(255))
    reset_password_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Account locking
    login_fail_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Refresh token
    refresh_token: Mapped[str | None] = mapped_column(Text)

    # Withdrawal
    withdraw_reason: Mapped[str | None] = mapped_column(Text)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    products = relationship("Product", back_populates="author", lazy="selectin")
    posts = relationship("Post", back_populates="author", lazy="selectin")
    comments = relationship("Comment", back_populates="author", lazy="selectin")
    likes = relationship("Like", back_populates="user", lazy="selectin")
    scraps = relationship("Scrap", back_populates="user", lazy="selectin")
    inquiries = relationship("Inquiry", back_populates="user", lazy="selectin")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    files = relationship("File", back_populates="uploader", lazy="selectin")
    admin_logs = relationship("AdminLog", back_populates="admin", lazy="selectin")


# =============================================================================
# 2. Category
# =============================================================================
class Category(Base):
    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    products = relationship("Product", back_populates="category", lazy="selectin")


# =============================================================================
# 3. Product
# =============================================================================
class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    category_id: Mapped[str] = mapped_column(String(30), ForeignKey("categories.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[ProductStatus] = mapped_column(
        Enum(ProductStatus, name="productstatus", create_constraint=True),
        default=ProductStatus.DRAFT,
        nullable=False,
    )
    specs: Mapped[dict | None] = mapped_column(JSON)
    video_url: Mapped[str | None] = mapped_column(String(500))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 0))
    price_label: Mapped[str | None] = mapped_column(String(100))
    ai_keywords: Mapped[list[str] | None] = mapped_column(JSON if _is_sqlite else ARRAY(String), default=list)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    author_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    author = relationship("User", back_populates="products")
    category = relationship("Category", back_populates="products")
    images = relationship("ProductImage", back_populates="product", cascade="all, delete-orphan")
    inquiries = relationship("Inquiry", back_populates="product")
    scraps = relationship("Scrap", back_populates="product")

    __table_args__ = (
        Index("ix_products_category_id", "category_id"),
        Index("ix_products_status", "status"),
    )


# =============================================================================
# 4. ProductImage
# =============================================================================
class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    product_id: Mapped[str] = mapped_column(
        String(30), ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    alt_text: Mapped[str | None] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    product = relationship("Product", back_populates="images")

    __table_args__ = (
        Index("ix_product_images_product_id", "product_id"),
    )


# =============================================================================
# 5. Announcement
# =============================================================================
class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)
    organization: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100))
    content: Mapped[str | None] = mapped_column(Text)
    status: Mapped[AnnouncementStatus] = mapped_column(
        Enum(AnnouncementStatus, name="announcementstatus", create_constraint=True),
        default=AnnouncementStatus.OPEN,
        nullable=False,
    )
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    raw_data: Mapped[dict | None] = mapped_column(JSON)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    scraps = relationship("Scrap", back_populates="announcement")

    __table_args__ = (
        Index("ix_announcements_status", "status"),
        Index("ix_announcements_end_date", "end_date"),
    )


# =============================================================================
# 6. MarketPrice
# =============================================================================
class MarketPrice(Base):
    __tablename__ = "market_prices"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    commodity: Mapped[CommodityType] = mapped_column(
        Enum(CommodityType, name="commoditytype", create_constraint=True), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    change_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    change_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    source: Mapped[str] = mapped_column(String(50), default="KAMIS")
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("commodity", "date", name="uq_market_prices_commodity_date"),
        Index("ix_market_prices_commodity", "commodity"),
        Index("ix_market_prices_date", "date"),
    )


# =============================================================================
# 7. Inquiry
# =============================================================================
class Inquiry(Base):
    __tablename__ = "inquiries"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    type: Mapped[InquiryType] = mapped_column(
        Enum(InquiryType, name="inquirytype", create_constraint=True), nullable=False
    )
    status: Mapped[InquiryStatus] = mapped_column(
        Enum(InquiryStatus, name="inquirystatus", create_constraint=True),
        default=InquiryStatus.RECEIVED,
        nullable=False,
    )
    user_id: Mapped[str | None] = mapped_column(String(30), ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(100))
    product_id: Mapped[str | None] = mapped_column(String(30), ForeignKey("products.id"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    privacy_agreed: Mapped[bool] = mapped_column(Boolean, default=False)
    equipment_model: Mapped[str | None] = mapped_column(String(100))
    purchase_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    admin_note: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_by: Mapped[str | None] = mapped_column(String(30))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user = relationship("User", back_populates="inquiries")
    product = relationship("Product", back_populates="inquiries")
    files = relationship("File", back_populates="inquiry")

    __table_args__ = (
        Index("ix_inquiries_type", "type"),
        Index("ix_inquiries_status", "status"),
        Index("ix_inquiries_user_id", "user_id"),
    )


# =============================================================================
# 8. Post
# =============================================================================
class Post(Base):
    __tablename__ = "posts"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    board_type: Mapped[BoardType] = mapped_column(
        Enum(BoardType, name="boardtype", create_constraint=True), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[PostStatus] = mapped_column(
        Enum(PostStatus, name="poststatus", create_constraint=True),
        default=PostStatus.ACTIVE,
        nullable=False,
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    author_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    like_count: Mapped[int] = mapped_column(Integer, default=0)
    comment_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    author = relationship("User", back_populates="posts")
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    likes = relationship("Like", back_populates="post", cascade="all, delete-orphan")
    scraps = relationship("Scrap", back_populates="post")
    files = relationship("File", back_populates="post")

    __table_args__ = (
        Index("ix_posts_board_type_status", "board_type", "status"),
        Index("ix_posts_author_id", "author_id"),
        Index("ix_posts_created_at", "created_at"),
    )


# =============================================================================
# 9. Comment
# =============================================================================
class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    post_id: Mapped[str] = mapped_column(
        String(30), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("comments.id")
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    post = relationship("Post", back_populates="comments")
    author = relationship("User", back_populates="comments")
    parent = relationship("Comment", remote_side="Comment.id", back_populates="replies")
    replies = relationship("Comment", back_populates="parent")

    __table_args__ = (
        Index("ix_comments_post_id", "post_id"),
        Index("ix_comments_author_id", "author_id"),
    )


# =============================================================================
# 10. Like
# =============================================================================
class Like(Base):
    __tablename__ = "likes"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    user_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    post_id: Mapped[str] = mapped_column(
        String(30), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="likes")
    post = relationship("Post", back_populates="likes")

    __table_args__ = (
        UniqueConstraint("user_id", "post_id", name="uq_likes_user_post"),
    )


# =============================================================================
# 11. Scrap
# =============================================================================
class Scrap(Base):
    __tablename__ = "scraps"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    user_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    target_type: Mapped[ScrapTargetType] = mapped_column(
        Enum(ScrapTargetType, name="scraptargettype", create_constraint=True), nullable=False
    )
    announcement_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("announcements.id", ondelete="CASCADE")
    )
    product_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("products.id", ondelete="CASCADE")
    )
    post_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("posts.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="scraps")
    announcement = relationship("Announcement", back_populates="scraps")
    product = relationship("Product", back_populates="scraps")
    post = relationship("Post", back_populates="scraps")

    __table_args__ = (
        UniqueConstraint("user_id", "target_type", "announcement_id", name="uq_scraps_ann"),
        UniqueConstraint("user_id", "target_type", "product_id", name="uq_scraps_prod"),
        UniqueConstraint("user_id", "target_type", "post_id", name="uq_scraps_post"),
        Index("ix_scraps_user_id", "user_id"),
    )


# =============================================================================
# 12. Notification
# =============================================================================
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    user_id: Mapped[str] = mapped_column(
        String(30), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notificationtype", create_constraint=True), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(500))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="notifications")

    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read"),
        Index("ix_notifications_created_at", "created_at"),
    )


# =============================================================================
# 13. NotificationSetting
# =============================================================================
class NotificationSetting(Base):
    __tablename__ = "notification_settings"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    user_id: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    email_notification: Mapped[bool] = mapped_column(Boolean, default=True)
    announcement_alert: Mapped[bool] = mapped_column(Boolean, default=True)
    price_alert: Mapped[bool] = mapped_column(Boolean, default=False)
    comment_reply_alert: Mapped[bool] = mapped_column(Boolean, default=True)
    inquiry_status_alert: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# =============================================================================
# 14. HaccpInstitution
# =============================================================================
class HaccpInstitution(Base):
    __tablename__ = "haccp_institutions"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(20))
    fax: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    website: Mapped[str | None] = mapped_column(String(500))
    region: Mapped[str | None] = mapped_column(String(50))
    category: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_haccp_institutions_region", "region"),
    )


# =============================================================================
# 15. News
# =============================================================================
class News(Base):
    __tablename__ = "news"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    type: Mapped[NewsType] = mapped_column(
        Enum(NewsType, name="newstype", create_constraint=True), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500))
    thumbnail_url: Mapped[str | None] = mapped_column(String(500))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    author_id: Mapped[str | None] = mapped_column(String(30))
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    files = relationship("File", back_populates="news")

    __table_args__ = (
        Index("ix_news_type_published", "type", "is_published"),
        Index("ix_news_created_at", "created_at"),
    )


# =============================================================================
# 16. File
# =============================================================================
class File(Base):
    __tablename__ = "files"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    target_type: Mapped[FileTargetType] = mapped_column(
        Enum(FileTargetType, name="filetargettype", create_constraint=True), nullable=False
    )
    original_name: Mapped[str] = mapped_column(String(500), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    inquiry_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("inquiries.id", ondelete="CASCADE")
    )
    post_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("posts.id", ondelete="CASCADE")
    )
    news_id: Mapped[str | None] = mapped_column(
        String(30), ForeignKey("news.id", ondelete="CASCADE")
    )
    uploader_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    uploader = relationship("User", back_populates="files")
    inquiry = relationship("Inquiry", back_populates="files")
    post = relationship("Post", back_populates="files")
    news = relationship("News", back_populates="files")

    __table_args__ = (
        Index("ix_files_target_inquiry", "target_type", "inquiry_id"),
        Index("ix_files_target_post", "target_type", "post_id"),
        Index("ix_files_target_news", "target_type", "news_id"),
    )


# =============================================================================
# 17. AdminLog
# =============================================================================
class AdminLog(Base):
    __tablename__ = "admin_logs"

    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=_cuid)
    admin_id: Mapped[str] = mapped_column(String(30), ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(50))
    target_id: Mapped[str | None] = mapped_column(String(30))
    detail: Mapped[dict | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    admin = relationship("User", back_populates="admin_logs")

    __table_args__ = (
        Index("ix_admin_logs_admin_id", "admin_id"),
        Index("ix_admin_logs_created_at", "created_at"),
    )


# =============================================================================
# 18. AiEquipment — AI 매칭용 장비 카탈로그 (구 bpk.db → equipment)
# =============================================================================
class AiEquipment(Base):
    __tablename__ = "ai_equipment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)           # 코리아팩 | 대원오토팩 | 베스트팩코리아
    category_major: Mapped[str] = mapped_column(String(100), nullable=False)  # 대분류
    category_minor: Mapped[str] = mapped_column(String(100), nullable=False)  # 소분류
    name: Mapped[str] = mapped_column(String(300), nullable=False)            # 제품명
    price_regular: Mapped[int | None] = mapped_column(Integer)                # 정상가 (원)
    price_sale: Mapped[int | None] = mapped_column(Integer)                   # 판매가 (원)
    note: Mapped[str | None] = mapped_column(Text)                            # 비고
    volume_range: Mapped[str | None] = mapped_column(String(100))             # 용량 범위 문자열
    volume_min_ml: Mapped[float | None] = mapped_column(Numeric(10, 2))       # 최소 용량 (ml)
    volume_max_ml: Mapped[float | None] = mapped_column(Numeric(10, 2))       # 최대 용량 (ml)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_ai_equipment_minor", "category_minor"),
        Index("ix_ai_equipment_source", "source"),
    )


# =============================================================================
# 19. AiPackagingEquipmentMap — 포장형태 → 장비 소분류 매핑
# =============================================================================
class AiPackagingEquipmentMap(Base):
    __tablename__ = "ai_packaging_equipment_map"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    packaging_type: Mapped[str] = mapped_column(String(50), nullable=False)   # stand_pouch 등
    match_keyword: Mapped[str] = mapped_column(String(100), nullable=False)   # 매칭 키워드
    match_target: Mapped[str] = mapped_column(String(20), nullable=False, default="minor")  # minor | name
    priority: Mapped[int] = mapped_column(Integer, default=0)                 # 높을수록 우선

    __table_args__ = (
        Index("ix_ai_pkg_map_type", "packaging_type"),
    )


# =============================================================================
# 20. AiQuotation — AI 매칭용 견적 이력
# =============================================================================
class AiQuotation(Base):
    __tablename__ = "ai_quotations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quote_no: Mapped[int | None] = mapped_column(Integer)                     # 원본 견적 번호
    quote_date: Mapped[str | None] = mapped_column(String(20))                # 견적일
    client: Mapped[str | None] = mapped_column(String(200))                   # 거래처
    category: Mapped[str | None] = mapped_column(String(100))                 # 카테고리
    item_detail: Mapped[str | None] = mapped_column(Text)                     # 품목 상세
    product_type: Mapped[str | None] = mapped_column(String(200))             # 제품 종류
    bag_size: Mapped[str | None] = mapped_column(String(100))                 # Bag/챔버 Size
    amount: Mapped[int | None] = mapped_column(Integer)                       # 금액 (VAT 별도)
    note: Mapped[str | None] = mapped_column(Text)                            # 비고
    file_format: Mapped[str | None] = mapped_column(String(50))               # 파일형식
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_ai_quotations_category", "category"),
    )
