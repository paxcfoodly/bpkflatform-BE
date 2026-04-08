"""
BPK Hub — Product API Endpoints
GET    /api/products            — 제품 목록 (페이지네이션, 필터, 검색, 정렬)
GET    /api/products/categories — 카테고리 목록
GET    /api/products/{id}       — 제품 상세
POST   /api/admin/products      — 제품 등록 (admin)
PUT    /api/admin/products/{id} — 제품 수정 (admin)
DELETE /api/admin/products/{id} — 제품 삭제 (admin)
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import require_admin
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.product import (
    CategoryResponse,
    ProductCreateRequest,
    ProductDetailResponse,
    ProductImageResponse,
    ProductListItem,
    ProductUpdateRequest,
)
from app.services.product_service import ProductError, ProductService

logger = logging.getLogger("bpk.product.api")


# ── Public router (/api/products) ────────────────────────────────────────────
router = APIRouter(prefix="/api/products", tags=["Products"])


def _handle_product_error(e: ProductError) -> None:
    """Convert ProductError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "",
    response_model=PaginatedResponse[ProductListItem],
    summary="제품 목록 조회",
    description="페이지네이션, 카테고리 필터, 검색, 정렬을 지원하는 제품 목록 API.",
)
async def list_products(
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(12, ge=1, le=100, description="페이지당 항목 수"),
    category_id: str | None = Query(None, description="카테고리 ID 필터"),
    status: str | None = Query(None, description="상태 필터 (ACTIVE, DRAFT, INACTIVE, ALL)"),
    search: str | None = Query(None, description="검색어 (이름, 부제, 설명)"),
    sort_by: str = Query("created_at", description="정렬 기준 (created_at, name, price, view_count)"),
    sort_order: str = Query("desc", description="정렬 방향 (asc, desc)"),
    db: AsyncSession = Depends(get_db),
):
    # Validate sort_by
    allowed_sort = {"created_at", "name", "price", "view_count", "sort_order"}
    if sort_by not in allowed_sort:
        raise HTTPException(status_code=400, detail=f"sort_by는 {allowed_sort} 중 하나여야 합니다.")
    if sort_order not in ("asc", "desc"):
        raise HTTPException(status_code=400, detail="sort_order는 asc 또는 desc여야 합니다.")

    svc = ProductService(db)
    result = await svc.list_products(
        page=page,
        limit=limit,
        category_id=category_id,
        status=status,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[ProductListItem(**item) for item in result["items"]],
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@router.get(
    "/categories",
    response_model=SuccessResponse[list[CategoryResponse]],
    summary="카테고리 목록 조회",
    description="활성 카테고리 목록과 각 카테고리의 제품 수를 반환합니다.",
)
async def list_categories(db: AsyncSession = Depends(get_db)):
    svc = ProductService(db)
    categories = await svc.list_categories()
    return SuccessResponse(data=[CategoryResponse(**c) for c in categories])


@router.get(
    "/{product_id}",
    response_model=SuccessResponse[ProductDetailResponse],
    summary="제품 상세 조회",
    description="제품 ID로 상세 정보를 조회합니다. 조회 시 조회수가 1 증가합니다.",
)
async def get_product(product_id: str, db: AsyncSession = Depends(get_db)):
    try:
        svc = ProductService(db)
        product = await svc.get_product(product_id)

        detail = ProductDetailResponse(
            id=product.id,
            name=product.name,
            slug=product.slug,
            subtitle=product.subtitle,
            description=product.description,
            thumbnail_url=product.thumbnail_url,
            status=product.status.value if hasattr(product.status, "value") else product.status,
            category=CategoryResponse(
                id=product.category.id,
                name=product.category.name,
                slug=product.category.slug,
                description=product.category.description,
                image_url=product.category.image_url,
                sort_order=product.category.sort_order,
            ),
            specs=product.specs,
            video_url=product.video_url,
            price=product.price,
            price_label=product.price_label,
            ai_keywords=product.ai_keywords,
            view_count=product.view_count,
            sort_order=product.sort_order,
            author_id=product.author_id,
            images=[
                ProductImageResponse(
                    id=img.id, url=img.url, alt_text=img.alt_text, sort_order=img.sort_order
                )
                for img in sorted(product.images, key=lambda i: i.sort_order)
            ],
            created_at=product.created_at,
            updated_at=product.updated_at,
        )
        return SuccessResponse(data=detail)
    except ProductError as e:
        _handle_product_error(e)


# ── Admin router (/api/admin/products) ───────────────────────────────────────
admin_router = APIRouter(prefix="/api/admin/products", tags=["Admin - Products"])


@admin_router.get(
    "",
    response_model=PaginatedResponse[ProductListItem],
    summary="제품 목록 조회 (관리자)",
    description="관리자 전용. 모든 상태의 제품을 조회합니다.",
)
async def admin_list_products(
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(20, ge=1, le=100, description="페이지당 항목 수"),
    category_id: str | None = Query(None, description="카테고리 ID 필터"),
    status: str | None = Query(None, description="상태 필터 (ACTIVE, DRAFT, INACTIVE, ALL)"),
    search: str | None = Query(None, description="검색어"),
    sort_by: str = Query("created_at", description="정렬 기준"),
    sort_order: str = Query("desc", description="정렬 방향"),
    admin: Annotated[dict, Depends(require_admin)] = None,
    db: AsyncSession = Depends(get_db),
):
    allowed_sort = {"created_at", "name", "price", "view_count", "sort_order"}
    if sort_by not in allowed_sort:
        raise HTTPException(status_code=400, detail=f"sort_by는 {allowed_sort} 중 하나여야 합니다.")

    # Default to ALL for admin listing
    effective_status = status if status else "ALL"

    svc = ProductService(db)
    result = await svc.list_products(
        page=page,
        limit=limit,
        category_id=category_id,
        status=effective_status,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[ProductListItem(**item) for item in result["items"]],
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@admin_router.post(
    "",
    response_model=SuccessResponse[ProductDetailResponse],
    status_code=201,
    summary="제품 등록 (관리자)",
    description="관리자만 접근 가능. 새 제품을 등록합니다.",
)
async def create_product(
    req: ProductCreateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = ProductService(db)
        product = await svc.create_product(req.model_dump(), author_id=admin["id"])
        detail = _product_to_detail(product)
        return SuccessResponse(data=detail)
    except ProductError as e:
        _handle_product_error(e)


@admin_router.put(
    "/{product_id}",
    response_model=SuccessResponse[ProductDetailResponse],
    summary="제품 수정 (관리자)",
    description="관리자만 접근 가능. 기존 제품 정보를 수정합니다.",
)
async def update_product(
    product_id: str,
    req: ProductUpdateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = ProductService(db)
        product = await svc.update_product(
            product_id, req.model_dump(exclude_unset=True)
        )
        detail = _product_to_detail(product)
        return SuccessResponse(data=detail)
    except ProductError as e:
        _handle_product_error(e)


@admin_router.delete(
    "/{product_id}",
    status_code=200,
    summary="제품 삭제 (관리자)",
    description="관리자만 접근 가능. 제품을 삭제합니다.",
)
async def delete_product(
    product_id: str,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = ProductService(db)
        await svc.delete_product(product_id)
        return SuccessResponse(data={"message": "제품이 삭제되었습니다."})
    except ProductError as e:
        _handle_product_error(e)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _product_to_detail(product) -> ProductDetailResponse:
    """Convert ORM Product to ProductDetailResponse."""
    return ProductDetailResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        subtitle=product.subtitle,
        description=product.description,
        thumbnail_url=product.thumbnail_url,
        status=product.status.value if hasattr(product.status, "value") else product.status,
        category=CategoryResponse(
            id=product.category.id,
            name=product.category.name,
            slug=product.category.slug,
            description=product.category.description,
            image_url=product.category.image_url,
            sort_order=product.category.sort_order,
        ),
        specs=product.specs,
        video_url=product.video_url,
        price=product.price,
        price_label=product.price_label,
        ai_keywords=product.ai_keywords,
        view_count=product.view_count,
        sort_order=product.sort_order,
        author_id=product.author_id,
        images=[
            ProductImageResponse(
                id=img.id, url=img.url, alt_text=img.alt_text, sort_order=img.sort_order
            )
            for img in sorted(product.images, key=lambda i: i.sort_order)
        ],
        created_at=product.created_at,
        updated_at=product.updated_at,
    )
