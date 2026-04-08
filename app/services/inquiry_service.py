"""
BPK Hub — Inquiry Service.
Handles DB persistence + email dispatch for all inquiry types.
Email failures are logged but don't fail the request (DB record is always saved).
"""
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import InquiryType, InquiryStatus
from app.models.models import Inquiry
from app.services.inquiry_email import (
    send_inquiry_admin_email,
    send_inquiry_customer_email,
)

logger = logging.getLogger("bpk.inquiry.service")


class InquiryError(Exception):
    """Domain error for inquiry operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class InquiryService:
    """Inquiry business logic."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_estimate(
        self,
        *,
        company_name: str,
        name: str,
        phone: str,
        email: str,
        product_id: str | None,
        equipment_interest: str | None,
        title: str,
        content: str,
        privacy_agreed: bool,
        user_id: str | None = None,
    ) -> Inquiry:
        """Create a quote/estimate inquiry."""
        if not privacy_agreed:
            raise InquiryError("개인정보 수집에 동의해주세요.", 400)

        inquiry = Inquiry(
            type=InquiryType.QUOTE,
            status=InquiryStatus.RECEIVED,
            user_id=user_id,
            name=name,
            email=email,
            phone=phone,
            company_name=company_name,
            product_id=product_id,
            title=title,
            content=content,
            privacy_agreed=True,
            equipment_model=equipment_interest,
        )
        self.db.add(inquiry)
        await self.db.commit()
        await self.db.refresh(inquiry)

        # Fire-and-forget emails (failures are logged, not raised)
        await self._send_emails(
            inquiry=inquiry,
            extra_fields={"관심 장비": equipment_interest or "-"},
        )

        logger.info("Estimate inquiry created: id=%s email=%s", inquiry.id, email)
        return inquiry

    async def create_contact(
        self,
        *,
        name: str,
        phone: str,
        email: str,
        company_name: str | None,
        title: str,
        content: str,
        privacy_agreed: bool,
        user_id: str | None = None,
    ) -> Inquiry:
        """Create a general contact inquiry."""
        if not privacy_agreed:
            raise InquiryError("개인정보 수집에 동의해주세요.", 400)

        inquiry = Inquiry(
            type=InquiryType.CONTACT,
            status=InquiryStatus.RECEIVED,
            user_id=user_id,
            name=name,
            email=email,
            phone=phone,
            company_name=company_name,
            title=title,
            content=content,
            privacy_agreed=True,
        )
        self.db.add(inquiry)
        await self.db.commit()
        await self.db.refresh(inquiry)

        await self._send_emails(inquiry=inquiry)

        logger.info("Contact inquiry created: id=%s email=%s", inquiry.id, email)
        return inquiry

    async def create_as(
        self,
        *,
        name: str,
        phone: str,
        email: str,
        company_name: str | None,
        equipment_model: str,
        purchase_date: str | None,
        symptom: str,
        preferred_visit_date: str | None,
        privacy_agreed: bool,
        user_id: str | None = None,
    ) -> Inquiry:
        """Create an after-service (A/S) inquiry."""
        if not privacy_agreed:
            raise InquiryError("개인정보 수집에 동의해주세요.", 400)

        # Build title from equipment model
        title = f"A/S 신청 — {equipment_model}"

        # Build content with structured info
        content_parts = [f"증상: {symptom}"]
        if purchase_date:
            content_parts.append(f"구매 연도: {purchase_date}")
        if preferred_visit_date:
            content_parts.append(f"희망 방문일: {preferred_visit_date}")
        full_content = "\n".join(content_parts)

        inquiry = Inquiry(
            type=InquiryType.AS,
            status=InquiryStatus.RECEIVED,
            user_id=user_id,
            name=name,
            email=email,
            phone=phone,
            company_name=company_name,
            title=title,
            content=full_content,
            privacy_agreed=True,
            equipment_model=equipment_model,
        )
        self.db.add(inquiry)
        await self.db.commit()
        await self.db.refresh(inquiry)

        extra = {
            "장비명/모델": equipment_model,
            "구매 연도": purchase_date,
            "희망 방문일": preferred_visit_date,
        }
        await self._send_emails(inquiry=inquiry, extra_fields=extra)

        logger.info("AS inquiry created: id=%s email=%s model=%s", inquiry.id, email, equipment_model)
        return inquiry

    # ── Admin methods ────────────────────────────────────────────────────────

    async def list_inquiries(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        type_filter: str | None = None,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        """
        Admin paginated inquiry list with filters.
        Returns {"items": [...], "total": int, "page": int, "limit": int}.
        """
        base = select(Inquiry)

        if type_filter:
            try:
                base = base.where(Inquiry.type == InquiryType(type_filter))
            except ValueError:
                pass

        if status_filter:
            try:
                base = base.where(Inquiry.status == InquiryStatus(status_filter))
            except ValueError:
                pass

        if search:
            pattern = f"%{search}%"
            base = base.where(
                or_(
                    Inquiry.name.ilike(pattern),
                    Inquiry.email.ilike(pattern),
                    Inquiry.title.ilike(pattern),
                    Inquiry.company_name.ilike(pattern),
                )
            )

        # Count
        count_q = select(func.count()).select_from(base.subquery())
        total_result = await self.db.execute(count_q)
        total = total_result.scalar() or 0

        # Sort by newest first
        base = base.order_by(Inquiry.created_at.desc())

        # Pagination
        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        result = await self.db.execute(base)
        inquiries = result.scalars().all()

        items = []
        for inq in inquiries:
            items.append({
                "id": inq.id,
                "type": inq.type.value if hasattr(inq.type, "value") else inq.type,
                "status": inq.status.value if hasattr(inq.status, "value") else inq.status,
                "name": inq.name,
                "email": inq.email,
                "phone": inq.phone,
                "company_name": inq.company_name,
                "product_id": inq.product_id,
                "title": inq.title,
                "created_at": inq.created_at,
                "processed_at": inq.processed_at,
            })

        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_inquiry(self, inquiry_id: str) -> dict[str, Any]:
        """Get inquiry detail by ID (admin)."""
        result = await self.db.execute(
            select(Inquiry).where(Inquiry.id == inquiry_id)
        )
        inquiry = result.scalar_one_or_none()
        if not inquiry:
            raise InquiryError("문의를 찾을 수 없습니다.", status_code=404)

        return {
            "id": inquiry.id,
            "type": inquiry.type.value if hasattr(inquiry.type, "value") else inquiry.type,
            "status": inquiry.status.value if hasattr(inquiry.status, "value") else inquiry.status,
            "user_id": inquiry.user_id,
            "name": inquiry.name,
            "email": inquiry.email,
            "phone": inquiry.phone,
            "company_name": inquiry.company_name,
            "product_id": inquiry.product_id,
            "title": inquiry.title,
            "content": inquiry.content,
            "privacy_agreed": inquiry.privacy_agreed,
            "equipment_model": inquiry.equipment_model,
            "purchase_date": inquiry.purchase_date,
            "admin_note": inquiry.admin_note,
            "processed_at": inquiry.processed_at,
            "processed_by": inquiry.processed_by,
            "created_at": inquiry.created_at,
            "updated_at": inquiry.updated_at,
        }

    async def update_inquiry_status(
        self,
        inquiry_id: str,
        status: str,
        admin_note: str | None,
        admin_id: str,
    ) -> dict[str, Any]:
        """Update inquiry status (admin). Sets processed_at and processed_by."""
        result = await self.db.execute(
            select(Inquiry).where(Inquiry.id == inquiry_id)
        )
        inquiry = result.scalar_one_or_none()
        if not inquiry:
            raise InquiryError("문의를 찾을 수 없습니다.", status_code=404)

        try:
            new_status = InquiryStatus(status)
        except ValueError:
            raise InquiryError(f"유효하지 않은 상태입니다: {status}", status_code=400)

        inquiry.status = new_status
        if admin_note is not None:
            inquiry.admin_note = admin_note
        inquiry.processed_at = datetime.now(timezone.utc)
        inquiry.processed_by = admin_id

        self.db.add(inquiry)
        await self.db.flush()

        # Reload to get updated values
        await self.db.refresh(inquiry)

        return {
            "id": inquiry.id,
            "type": inquiry.type.value if hasattr(inquiry.type, "value") else inquiry.type,
            "status": inquiry.status.value if hasattr(inquiry.status, "value") else inquiry.status,
            "admin_note": inquiry.admin_note,
            "processed_at": inquiry.processed_at,
            "processed_by": inquiry.processed_by,
            "updated_at": inquiry.updated_at,
        }

    # ── Internal helpers ─────────────────────────────────────────────────────

    async def _send_emails(
        self,
        inquiry: Inquiry,
        extra_fields: dict | None = None,
    ) -> None:
        """Send admin + customer emails. Failures are logged, never raised."""
        try:
            admin_ok = await send_inquiry_admin_email(
                inquiry_type=inquiry.type.value,
                inquiry_id=inquiry.id,
                name=inquiry.name,
                email=inquiry.email,
                phone=inquiry.phone,
                company_name=inquiry.company_name,
                title=inquiry.title,
                content=inquiry.content,
                extra_fields=extra_fields,
            )
        except Exception:
            admin_ok = False
            logger.exception("Admin email dispatch failed for inquiry %s", inquiry.id)

        try:
            customer_ok = await send_inquiry_customer_email(
                inquiry_type=inquiry.type.value,
                inquiry_id=inquiry.id,
                name=inquiry.name,
                email=inquiry.email,
            )
        except Exception:
            customer_ok = False
            logger.exception("Customer email dispatch failed for inquiry %s", inquiry.id)

        if not admin_ok or not customer_ok:
            logger.warning(
                "Email dispatch incomplete for inquiry %s: admin=%s customer=%s",
                inquiry.id,
                admin_ok,
                customer_ok,
            )
