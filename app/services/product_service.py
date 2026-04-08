"""
BPK Hub — Product Service (async CRUD + business logic)
"""
import logging
from typing import Any

from sqlalchemy import select, func, or_, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import ProductStatus
from app.models.models import Category, Product, ProductImage

logger = logging.getLogger("bpk.product")


class ProductError(Exception):
    """Domain error for product operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ProductService:
    """Product CRUD service using async SQLAlchemy."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── List ─────────────────────────────────────────────────────────────

    async def list_products(
        self,
        *,
        page: int = 1,
        limit: int = 12,
        category_id: str | None = None,
        status: str | None = None,
        search: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> dict[str, Any]:
        """
        Paginated product list with filters.
        Returns {"items": [...], "total": int, "page": int, "limit": int}.
        """
        # Base query — only ACTIVE for public unless status filter given
        base = select(Product).options(selectinload(Product.category))

        if status and status.upper() == "ALL":
            pass  # no status filter — return all statuses for admin
        elif status:
            base = base.where(Product.status == ProductStatus(status))
        else:
            base = base.where(Product.status == ProductStatus.ACTIVE)

        if category_id:
            base = base.where(Product.category_id == category_id)

        if search:
            pattern = f"%{search}%"
            base = base.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.subtitle.ilike(pattern),
                    Product.description.ilike(pattern),
                )
            )

        # Count
        count_q = select(func.count()).select_from(base.subquery())
        total_result = await self.db.execute(count_q)
        total = total_result.scalar() or 0

        # Sorting
        sort_column = getattr(Product, sort_by, Product.created_at)
        if sort_order == "asc":
            base = base.order_by(sort_column.asc())
        else:
            base = base.order_by(sort_column.desc())

        # Pagination
        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        result = await self.db.execute(base)
        products = result.scalars().all()

        items = []
        for p in products:
            items.append({
                "id": p.id,
                "name": p.name,
                "slug": p.slug,
                "subtitle": p.subtitle,
                "thumbnail_url": p.thumbnail_url,
                "status": p.status.value if hasattr(p.status, "value") else p.status,
                "category_id": p.category_id,
                "category_name": p.category.name if p.category else None,
                "price": p.price,
                "price_label": p.price_label,
                "view_count": p.view_count,
                "created_at": p.created_at,
            })

        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
        }

    # ── Detail ───────────────────────────────────────────────────────────

    async def get_product(self, product_id: str) -> Product:
        """Get product by ID with category and images. Increments view count."""
        q = (
            select(Product)
            .where(Product.id == product_id)
        )
        result = await self.db.execute(q)
        product = result.scalar_one_or_none()

        if not product:
            raise ProductError("제품을 찾을 수 없습니다.", status_code=404)

        # Increment view count
        product.view_count = (product.view_count or 0) + 1
        self.db.add(product)
        await self.db.flush()

        # Reload with all relations after flush
        return await self._reload_product(product.id)

    async def get_product_by_slug(self, slug: str) -> Product:
        """Get product by slug."""
        q = (
            select(Product)
            .where(Product.slug == slug)
        )
        result = await self.db.execute(q)
        product = result.scalar_one_or_none()

        if not product:
            raise ProductError("제품을 찾을 수 없습니다.", status_code=404)

        product.view_count = (product.view_count or 0) + 1
        self.db.add(product)
        await self.db.flush()

        return await self._reload_product(product.id)

    # ── Create ───────────────────────────────────────────────────────────

    async def create_product(
        self, data: dict[str, Any], author_id: str
    ) -> Product:
        """Create a new product (admin only)."""
        # Verify category exists
        cat_result = await self.db.execute(
            select(Category).where(Category.id == data["category_id"])
        )
        if not cat_result.scalar_one_or_none():
            raise ProductError("카테고리를 찾을 수 없습니다.", status_code=400)

        # Check slug uniqueness
        slug_result = await self.db.execute(
            select(Product).where(Product.slug == data["slug"])
        )
        if slug_result.scalar_one_or_none():
            raise ProductError("이미 사용 중인 slug입니다.", status_code=409)

        images_data = data.pop("images", None) or []

        product = Product(
            author_id=author_id,
            category_id=data["category_id"],
            name=data["name"],
            slug=data["slug"],
            subtitle=data.get("subtitle"),
            description=data["description"],
            thumbnail_url=data.get("thumbnail_url"),
            status=ProductStatus(data.get("status", "DRAFT")),
            specs=data.get("specs"),
            video_url=data.get("video_url"),
            price=data.get("price"),
            price_label=data.get("price_label"),
            ai_keywords=data.get("ai_keywords", []),
            sort_order=data.get("sort_order", 0),
        )
        self.db.add(product)
        await self.db.flush()

        # Add images
        for idx, img in enumerate(images_data):
            pi = ProductImage(
                product_id=product.id,
                url=img["url"],
                alt_text=img.get("alt_text"),
                sort_order=idx,
            )
            self.db.add(pi)

        await self.db.flush()

        # Reload with relations
        return await self._reload_product(product.id)

    # ── Update ───────────────────────────────────────────────────────────

    async def update_product(
        self, product_id: str, data: dict[str, Any]
    ) -> Product:
        """Update an existing product (admin only)."""
        q = select(Product).where(Product.id == product_id)
        result = await self.db.execute(q)
        product = result.scalar_one_or_none()

        if not product:
            raise ProductError("제품을 찾을 수 없습니다.", status_code=404)

        # Validate category if changing
        if data.get("category_id"):
            cat_result = await self.db.execute(
                select(Category).where(Category.id == data["category_id"])
            )
            if not cat_result.scalar_one_or_none():
                raise ProductError("카테고리를 찾을 수 없습니다.", status_code=400)

        # Validate slug uniqueness if changing
        if data.get("slug") and data["slug"] != product.slug:
            slug_result = await self.db.execute(
                select(Product).where(Product.slug == data["slug"])
            )
            if slug_result.scalar_one_or_none():
                raise ProductError("이미 사용 중인 slug입니다.", status_code=409)

        images_data = data.pop("images", None)

        # Update scalar fields
        updatable = {
            "category_id", "name", "slug", "subtitle", "description",
            "thumbnail_url", "specs", "video_url", "price", "price_label",
            "ai_keywords", "sort_order",
        }
        for key in updatable:
            if key in data and data[key] is not None:
                val = data[key]
                if key == "status":
                    val = ProductStatus(val)
                setattr(product, key, val)

        # Handle status separately (could be "DRAFT", etc.)
        if "status" in data and data["status"] is not None:
            product.status = ProductStatus(data["status"])

        self.db.add(product)

        # Replace images if provided
        if images_data is not None:
            await self.db.execute(
                sa_delete(ProductImage).where(
                    ProductImage.product_id == product_id
                )
            )
            for idx, img in enumerate(images_data):
                pi = ProductImage(
                    product_id=product_id,
                    url=img["url"],
                    alt_text=img.get("alt_text"),
                    sort_order=idx,
                )
                self.db.add(pi)

        await self.db.flush()
        return await self._reload_product(product_id)

    # ── Delete ───────────────────────────────────────────────────────────

    async def delete_product(self, product_id: str) -> None:
        """Delete a product (admin only)."""
        q = select(Product).where(Product.id == product_id)
        result = await self.db.execute(q)
        product = result.scalar_one_or_none()

        if not product:
            raise ProductError("제품을 찾을 수 없습니다.", status_code=404)

        await self.db.delete(product)
        await self.db.flush()

    # ── Categories ───────────────────────────────────────────────────────

    async def list_categories(self) -> list[dict[str, Any]]:
        """List all active categories with product counts."""
        q = (
            select(
                Category,
                func.count(Product.id).label("product_count"),
            )
            .outerjoin(
                Product,
                (Product.category_id == Category.id)
                & (Product.status == ProductStatus.ACTIVE),
            )
            .where(Category.is_active == True)  # noqa: E712
            .group_by(Category.id)
            .order_by(Category.sort_order.asc(), Category.name.asc())
        )
        result = await self.db.execute(q)
        rows = result.all()

        return [
            {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "description": cat.description,
                "image_url": cat.image_url,
                "sort_order": cat.sort_order,
                "product_count": count,
            }
            for cat, count in rows
        ]

    # ── Helpers ──────────────────────────────────────────────────────────

    async def _reload_product(self, product_id: str) -> Product:
        """Reload a product with all relations."""
        q = (
            select(Product)
            .options(
                selectinload(Product.category),
                selectinload(Product.images),
            )
            .where(Product.id == product_id)
        )
        result = await self.db.execute(q)
        return result.scalar_one()
