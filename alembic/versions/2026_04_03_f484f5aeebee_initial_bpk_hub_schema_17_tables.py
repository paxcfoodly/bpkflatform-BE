"""Initial BPK Hub schema 17 tables

Revision ID: f484f5aeebee
Revises:
Create Date: 2026-04-03

17 tables, 13 PostgreSQL enum types.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "f484f5aeebee"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ---------------------------------------------------------------------------
# Enum type definitions
# ---------------------------------------------------------------------------
userrole = postgresql.ENUM(
    "USER", "ADMIN", "SUPER_ADMIN", name="userrole", create_type=False
)
userstatus = postgresql.ENUM(
    "PENDING", "ACTIVE", "SUSPENDED", "WITHDRAWN", name="userstatus", create_type=False
)
productstatus = postgresql.ENUM(
    "DRAFT", "ACTIVE", "INACTIVE", name="productstatus", create_type=False
)
announcementstatus = postgresql.ENUM(
    "OPEN", "CLOSED", "UPCOMING", name="announcementstatus", create_type=False
)
commoditytype = postgresql.ENUM(
    "WHEAT_FLOUR", "SUGAR", "SOYBEAN_OIL", "RICE", "MILK", "EGG", "PORK", "CHICKEN",
    name="commoditytype", create_type=False,
)
inquirytype = postgresql.ENUM(
    "QUOTE", "CONTACT", "AS", name="inquirytype", create_type=False
)
inquirystatus = postgresql.ENUM(
    "RECEIVED", "IN_PROGRESS", "COMPLETED", "CANCELLED", name="inquirystatus", create_type=False
)
boardtype = postgresql.ENUM(
    "FREE", "QUESTION", "INFO", "JOB", name="boardtype", create_type=False
)
poststatus = postgresql.ENUM(
    "ACTIVE", "HIDDEN", "DELETED", name="poststatus", create_type=False
)
scraptargettype = postgresql.ENUM(
    "ANNOUNCEMENT", "PRODUCT", "POST", name="scraptargettype", create_type=False
)
notificationtype = postgresql.ENUM(
    "ANNOUNCEMENT_NEW", "INQUIRY_STATUS", "COMMENT_REPLY", "SYSTEM", "PRICE_ALERT",
    name="notificationtype", create_type=False,
)
newstype = postgresql.ENUM(
    "NEWS", "NOTICE", name="newstype", create_type=False
)
filetargettype = postgresql.ENUM(
    "INQUIRY", "POST", "NEWS", "PRODUCT", name="filetargettype", create_type=False
)


def upgrade() -> None:
    # ── Create enum types ─────────────────────────────────────────────────
    userrole.create(op.get_bind(), checkfirst=True)
    userstatus.create(op.get_bind(), checkfirst=True)
    productstatus.create(op.get_bind(), checkfirst=True)
    announcementstatus.create(op.get_bind(), checkfirst=True)
    commoditytype.create(op.get_bind(), checkfirst=True)
    inquirytype.create(op.get_bind(), checkfirst=True)
    inquirystatus.create(op.get_bind(), checkfirst=True)
    boardtype.create(op.get_bind(), checkfirst=True)
    poststatus.create(op.get_bind(), checkfirst=True)
    scraptargettype.create(op.get_bind(), checkfirst=True)
    notificationtype.create(op.get_bind(), checkfirst=True)
    newstype.create(op.get_bind(), checkfirst=True)
    filetargettype.create(op.get_bind(), checkfirst=True)

    # ── 1. users ──────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("company_name", sa.String(100), nullable=True),
        sa.Column("business_number", sa.String(20), nullable=True),
        sa.Column("role", userrole, nullable=False, server_default="USER"),
        sa.Column("status", userstatus, nullable=False, server_default="PENDING"),
        sa.Column("profile_image_url", sa.String(500), nullable=True),
        sa.Column("email_verified", sa.Boolean(), default=False),
        sa.Column("email_verify_token", sa.String(255), nullable=True),
        sa.Column("email_verify_expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reset_password_token", sa.String(255), nullable=True),
        sa.Column("reset_password_expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("login_fail_count", sa.Integer(), default=0),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refresh_token", sa.Text(), nullable=True),
        sa.Column("withdraw_reason", sa.Text(), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── 2. categories ─────────────────────────────────────────────────────
    op.create_table(
        "categories",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("sort_order", sa.Integer(), default=0),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 3. products ───────────────────────────────────────────────────────
    op.create_table(
        "products",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("category_id", sa.String(30), sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(200), unique=True, nullable=False),
        sa.Column("subtitle", sa.String(500), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("thumbnail_url", sa.String(500), nullable=True),
        sa.Column("status", productstatus, nullable=False, server_default="DRAFT"),
        sa.Column("specs", sa.JSON(), nullable=True),
        sa.Column("video_url", sa.String(500), nullable=True),
        sa.Column("price", sa.Numeric(12, 0), nullable=True),
        sa.Column("price_label", sa.String(100), nullable=True),
        sa.Column("ai_keywords", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("view_count", sa.Integer(), default=0),
        sa.Column("sort_order", sa.Integer(), default=0),
        sa.Column("author_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_products_category_id", "products", ["category_id"])
    op.create_index("ix_products_status", "products", ["status"])

    # ── 4. product_images ─────────────────────────────────────────────────
    op.create_table(
        "product_images",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("product_id", sa.String(30), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("alt_text", sa.String(200), nullable=True),
        sa.Column("sort_order", sa.Integer(), default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_product_images_product_id", "product_images", ["product_id"])

    # ── 5. announcements ──────────────────────────────────────────────────
    op.create_table(
        "announcements",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("source_url", sa.String(1000), unique=True, nullable=False),
        sa.Column("organization", sa.String(200), nullable=False),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("status", announcementstatus, nullable=False, server_default="OPEN"),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("raw_data", sa.JSON(), nullable=True),
        sa.Column("view_count", sa.Integer(), default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_announcements_status", "announcements", ["status"])
    op.create_index("ix_announcements_end_date", "announcements", ["end_date"])

    # ── 6. market_prices ──────────────────────────────────────────────────
    op.create_table(
        "market_prices",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("commodity", commoditytype, nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("change_rate", sa.Numeric(8, 4), nullable=True),
        sa.Column("change_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("source", sa.String(50), server_default="KAMIS"),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("commodity", "date", name="uq_market_prices_commodity_date"),
    )
    op.create_index("ix_market_prices_commodity", "market_prices", ["commodity"])
    op.create_index("ix_market_prices_date", "market_prices", ["date"])

    # ── 7. inquiries ──────────────────────────────────────────────────────
    op.create_table(
        "inquiries",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("type", inquirytype, nullable=False),
        sa.Column("status", inquirystatus, nullable=False, server_default="RECEIVED"),
        sa.Column("user_id", sa.String(30), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("company_name", sa.String(100), nullable=True),
        sa.Column("product_id", sa.String(30), sa.ForeignKey("products.id"), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("privacy_agreed", sa.Boolean(), default=False),
        sa.Column("equipment_model", sa.String(100), nullable=True),
        sa.Column("purchase_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_by", sa.String(30), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_inquiries_type", "inquiries", ["type"])
    op.create_index("ix_inquiries_status", "inquiries", ["status"])
    op.create_index("ix_inquiries_user_id", "inquiries", ["user_id"])

    # ── 8. posts ──────────────────────────────────────────────────────────
    op.create_table(
        "posts",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("board_type", boardtype, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", poststatus, nullable=False, server_default="ACTIVE"),
        sa.Column("is_pinned", sa.Boolean(), default=False),
        sa.Column("author_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("view_count", sa.Integer(), default=0),
        sa.Column("like_count", sa.Integer(), default=0),
        sa.Column("comment_count", sa.Integer(), default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_posts_board_type_status", "posts", ["board_type", "status"])
    op.create_index("ix_posts_author_id", "posts", ["author_id"])
    op.create_index("ix_posts_created_at", "posts", ["created_at"])

    # ── 9. comments ───────────────────────────────────────────────────────
    op.create_table(
        "comments",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("post_id", sa.String(30), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("parent_id", sa.String(30), sa.ForeignKey("comments.id"), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_comments_post_id", "comments", ["post_id"])
    op.create_index("ix_comments_author_id", "comments", ["author_id"])

    # ── 10. likes ─────────────────────────────────────────────────────────
    op.create_table(
        "likes",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("user_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("post_id", sa.String(30), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "post_id", name="uq_likes_user_post"),
    )

    # ── 11. scraps ────────────────────────────────────────────────────────
    op.create_table(
        "scraps",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("user_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("target_type", scraptargettype, nullable=False),
        sa.Column("announcement_id", sa.String(30), sa.ForeignKey("announcements.id", ondelete="CASCADE"), nullable=True),
        sa.Column("product_id", sa.String(30), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=True),
        sa.Column("post_id", sa.String(30), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "target_type", "announcement_id", name="uq_scraps_ann"),
        sa.UniqueConstraint("user_id", "target_type", "product_id", name="uq_scraps_prod"),
        sa.UniqueConstraint("user_id", "target_type", "post_id", name="uq_scraps_post"),
    )
    op.create_index("ix_scraps_user_id", "scraps", ["user_id"])

    # ── 12. notifications ─────────────────────────────────────────────────
    op.create_table(
        "notifications",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("user_id", sa.String(30), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", notificationtype, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("link_url", sa.String(500), nullable=True),
        sa.Column("is_read", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_notifications_user_read", "notifications", ["user_id", "is_read"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])

    # ── 13. notification_settings ─────────────────────────────────────────
    op.create_table(
        "notification_settings",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("user_id", sa.String(30), unique=True, nullable=False),
        sa.Column("email_notification", sa.Boolean(), default=True),
        sa.Column("announcement_alert", sa.Boolean(), default=True),
        sa.Column("price_alert", sa.Boolean(), default=False),
        sa.Column("comment_reply_alert", sa.Boolean(), default=True),
        sa.Column("inquiry_status_alert", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 14. haccp_institutions ────────────────────────────────────────────
    op.create_table(
        "haccp_institutions",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("address", sa.String(500), nullable=True),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("fax", sa.String(20), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("website", sa.String(500), nullable=True),
        sa.Column("region", sa.String(50), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_haccp_institutions_region", "haccp_institutions", ["region"])

    # ── 15. news ──────────────────────────────────────────────────────────
    op.create_table(
        "news",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("type", newstype, nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("summary", sa.String(500), nullable=True),
        sa.Column("thumbnail_url", sa.String(500), nullable=True),
        sa.Column("is_published", sa.Boolean(), default=False),
        sa.Column("is_pinned", sa.Boolean(), default=False),
        sa.Column("author_id", sa.String(30), nullable=True),
        sa.Column("view_count", sa.Integer(), default=0),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_news_type_published", "news", ["type", "is_published"])
    op.create_index("ix_news_created_at", "news", ["created_at"])

    # ── 16. files ─────────────────────────────────────────────────────────
    op.create_table(
        "files",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("target_type", filetargettype, nullable=False),
        sa.Column("original_name", sa.String(500), nullable=False),
        sa.Column("stored_name", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("inquiry_id", sa.String(30), sa.ForeignKey("inquiries.id", ondelete="CASCADE"), nullable=True),
        sa.Column("post_id", sa.String(30), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=True),
        sa.Column("news_id", sa.String(30), sa.ForeignKey("news.id", ondelete="CASCADE"), nullable=True),
        sa.Column("uploader_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_files_target_inquiry", "files", ["target_type", "inquiry_id"])
    op.create_index("ix_files_target_post", "files", ["target_type", "post_id"])
    op.create_index("ix_files_target_news", "files", ["target_type", "news_id"])

    # ── 17. admin_logs ────────────────────────────────────────────────────
    op.create_table(
        "admin_logs",
        sa.Column("id", sa.String(30), primary_key=True),
        sa.Column("admin_id", sa.String(30), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(50), nullable=True),
        sa.Column("target_id", sa.String(30), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_admin_logs_admin_id", "admin_logs", ["admin_id"])
    op.create_index("ix_admin_logs_created_at", "admin_logs", ["created_at"])


def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.drop_table("admin_logs")
    op.drop_table("files")
    op.drop_table("news")
    op.drop_table("haccp_institutions")
    op.drop_table("notification_settings")
    op.drop_table("notifications")
    op.drop_table("scraps")
    op.drop_table("likes")
    op.drop_table("comments")
    op.drop_table("posts")
    op.drop_table("inquiries")
    op.drop_table("market_prices")
    op.drop_table("announcements")
    op.drop_table("product_images")
    op.drop_table("products")
    op.drop_table("categories")
    op.drop_table("users")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS filetargettype")
    op.execute("DROP TYPE IF EXISTS newstype")
    op.execute("DROP TYPE IF EXISTS notificationtype")
    op.execute("DROP TYPE IF EXISTS scraptargettype")
    op.execute("DROP TYPE IF EXISTS poststatus")
    op.execute("DROP TYPE IF EXISTS boardtype")
    op.execute("DROP TYPE IF EXISTS inquirystatus")
    op.execute("DROP TYPE IF EXISTS inquirytype")
    op.execute("DROP TYPE IF EXISTS commoditytype")
    op.execute("DROP TYPE IF EXISTS announcementstatus")
    op.execute("DROP TYPE IF EXISTS productstatus")
    op.execute("DROP TYPE IF EXISTS userstatus")
    op.execute("DROP TYPE IF EXISTS userrole")
