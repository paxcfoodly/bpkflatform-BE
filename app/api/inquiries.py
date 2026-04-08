"""
BPK Hub — Inquiry API Endpoints
POST  /api/inquiries/estimate        — 견적 요청
POST  /api/inquiries/contact         — 1:1 문의
POST  /api/inquiries/as              — A/S 신청
GET   /api/admin/inquiries           — 문의 목록 (admin)
GET   /api/admin/inquiries/{id}      — 문의 상세 (admin)
PATCH /api/admin/inquiries/{id}/status — 문의 상태 변경 (admin)

Rate limit: 3 requests per 10 minutes per IP (configurable via RATE_LIMIT_INQUIRY).
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.middleware.auth import get_current_user_optional, require_admin
from app.schemas.admin import InquiryDetailResponse, InquiryListItem, InquiryStatusUpdateRequest
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.inquiry import (
    ASRequest,
    ContactRequest,
    EstimateRequest,
    InquiryResponse,
)
from app.services.inquiry_service import InquiryError, InquiryService

logger = logging.getLogger("bpk.inquiry.api")
settings = get_settings()

router = APIRouter(prefix="/api/inquiries", tags=["Inquiries"])


def _handle_inquiry_error(e: InquiryError) -> None:
    """Convert InquiryError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post(
    "/estimate",
    response_model=SuccessResponse[InquiryResponse],
    summary="견적 요청",
    description="포장장비 견적을 요청합니다. 10분 내 3회 제한.",
)
@limiter.limit(settings.RATE_LIMIT_INQUIRY)
async def create_estimate(
    request: Request,
    body: EstimateRequest,
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_current_user_optional),
):
    svc = InquiryService(db)
    try:
        inquiry = await svc.create_estimate(
            company_name=body.company_name,
            name=body.name,
            phone=body.phone,
            email=body.email,
            product_id=body.product_id,
            equipment_interest=body.equipment_interest,
            title=body.title,
            content=body.content,
            privacy_agreed=body.privacy_agreed,
            user_id=user["id"] if user else None,
        )
    except InquiryError as e:
        _handle_inquiry_error(e)

    return SuccessResponse(
        data=InquiryResponse(
            id=inquiry.id,
            type=inquiry.type.value,
            status=inquiry.status.value,
            message="견적 요청이 접수되었습니다. 영업일 기준 1~2일 이내 회신드리겠습니다.",
            created_at=inquiry.created_at,
        ),
    )


@router.post(
    "/contact",
    response_model=SuccessResponse[InquiryResponse],
    summary="1:1 문의",
    description="1:1 문의를 접수합니다. 10분 내 3회 제한.",
)
@limiter.limit(settings.RATE_LIMIT_INQUIRY)
async def create_contact(
    request: Request,
    body: ContactRequest,
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_current_user_optional),
):
    svc = InquiryService(db)
    try:
        inquiry = await svc.create_contact(
            name=body.name,
            phone=body.phone,
            email=body.email,
            company_name=body.company_name,
            title=body.title,
            content=body.content,
            privacy_agreed=body.privacy_agreed,
            user_id=user["id"] if user else None,
        )
    except InquiryError as e:
        _handle_inquiry_error(e)

    return SuccessResponse(
        data=InquiryResponse(
            id=inquiry.id,
            type=inquiry.type.value,
            status=inquiry.status.value,
            message="문의가 접수되었습니다. 영업일 기준 1~2일 이내 회신드리겠습니다.",
            created_at=inquiry.created_at,
        ),
    )


@router.post(
    "/as",
    response_model=SuccessResponse[InquiryResponse],
    summary="A/S 신청",
    description="A/S 서비스를 신청합니다. 10분 내 3회 제한.",
)
@limiter.limit(settings.RATE_LIMIT_INQUIRY)
async def create_as(
    request: Request,
    body: ASRequest,
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_current_user_optional),
):
    svc = InquiryService(db)
    try:
        inquiry = await svc.create_as(
            name=body.name,
            phone=body.phone,
            email=body.email,
            company_name=body.company_name,
            equipment_model=body.equipment_model,
            purchase_date=body.purchase_date,
            symptom=body.symptom,
            preferred_visit_date=body.preferred_visit_date,
            privacy_agreed=body.privacy_agreed,
            user_id=user["id"] if user else None,
        )
    except InquiryError as e:
        _handle_inquiry_error(e)

    return SuccessResponse(
        data=InquiryResponse(
            id=inquiry.id,
            type=inquiry.type.value,
            status=inquiry.status.value,
            message="A/S 신청이 접수되었습니다. 영업일 기준 1~2일 이내 연락드리겠습니다.",
            created_at=inquiry.created_at,
        ),
    )


# ── Admin router (/api/admin/inquiries) ──────────────────────────────────────
admin_router = APIRouter(prefix="/api/admin/inquiries", tags=["Admin - Inquiries"])


@admin_router.get(
    "",
    response_model=PaginatedResponse[InquiryListItem],
    summary="문의 목록 조회 (관리자)",
    description="관리자용 문의 목록. 유형·상태 필터, 검색, 페이지네이션 지원.",
)
async def list_inquiries(
    admin: Annotated[dict, Depends(require_admin)],
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(20, ge=1, le=100, description="페이지당 항목 수"),
    type: str | None = Query(None, description="문의 유형 필터 (QUOTE, CONTACT, AS)"),
    status: str | None = Query(None, description="상태 필터 (RECEIVED, IN_PROGRESS, COMPLETED, CANCELLED)"),
    search: str | None = Query(None, description="검색어 (이름, 이메일, 제목, 회사명)"),
    db: AsyncSession = Depends(get_db),
):
    svc = InquiryService(db)
    result = await svc.list_inquiries(
        page=page,
        limit=limit,
        type_filter=type,
        status_filter=status,
        search=search,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[InquiryListItem(**item) for item in result["items"]],
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@admin_router.get(
    "/{inquiry_id}",
    response_model=SuccessResponse[InquiryDetailResponse],
    summary="문의 상세 조회 (관리자)",
    description="관리자용 문의 상세 정보 조회.",
)
async def get_inquiry(
    inquiry_id: str,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = InquiryService(db)
        detail = await svc.get_inquiry(inquiry_id)
        return SuccessResponse(data=InquiryDetailResponse(**detail))
    except InquiryError as e:
        _handle_inquiry_error(e)


@admin_router.patch(
    "/{inquiry_id}/status",
    response_model=SuccessResponse[InquiryDetailResponse],
    summary="문의 상태 변경 (관리자)",
    description="관리자가 문의 상태를 변경합니다. processed_at, processed_by 자동 갱신.",
)
async def update_inquiry_status(
    inquiry_id: str,
    body: InquiryStatusUpdateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = InquiryService(db)
        result = await svc.update_inquiry_status(
            inquiry_id=inquiry_id,
            status=body.status,
            admin_note=body.admin_note,
            admin_id=admin["id"],
        )
        return SuccessResponse(data=InquiryDetailResponse(**result))
    except InquiryError as e:
        _handle_inquiry_error(e)
