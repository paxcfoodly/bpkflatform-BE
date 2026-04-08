"""
BPK Hub — Inquiry Email Templates & Senders.
Sends two emails per inquiry:
  1. Admin notification (full details)
  2. Customer confirmation (receipt + expected response time)
"""
import logging
from datetime import datetime

from app.core.config import get_settings
from app.services.email import send_email

logger = logging.getLogger("bpk.inquiry.email")
settings = get_settings()

# ── Inquiry type display names ───────────────────────────────────────────────

_TYPE_LABELS = {
    "QUOTE": "견적 요청",
    "CONTACT": "1:1 문의",
    "AS": "A/S 신청",
}


def _type_label(inquiry_type: str) -> str:
    return _TYPE_LABELS.get(inquiry_type, inquiry_type)


# ── Admin notification email ─────────────────────────────────────────────────


def _build_admin_html(
    inquiry_type: str,
    name: str,
    email: str,
    phone: str,
    company_name: str | None,
    title: str,
    content: str,
    extra_fields: dict | None = None,
    inquiry_id: str = "",
) -> str:
    """Build HTML email for admin with all inquiry details."""
    label = _type_label(inquiry_type)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    extra_rows = ""
    if extra_fields:
        for k, v in extra_fields.items():
            if v:
                extra_rows += f"""
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;width:120px;">{k}</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{v}</td>
                </tr>"""

    return f"""
    <div style="font-family:'Pretendard',sans-serif;max-width:640px;margin:0 auto;padding:24px;">
        <div style="background:#2563eb;color:#fff;padding:16px 24px;border-radius:8px 8px 0 0;">
            <h2 style="margin:0;font-size:18px;">📋 새 {label} 접수</h2>
            <p style="margin:4px 0 0;font-size:13px;opacity:0.85;">접수번호: {inquiry_id} | {now}</p>
        </div>
        <div style="border:1px solid #e5e7eb;border-top:none;border-radius:0 0 8px 8px;padding:24px;">
            <table style="width:100%;border-collapse:collapse;font-size:14px;">
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;width:120px;">유형</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{label}</td>
                </tr>
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">이름</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{name}</td>
                </tr>
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">이메일</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{email}</td>
                </tr>
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">연락처</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{phone}</td>
                </tr>
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">회사명</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{company_name or '-'}</td>
                </tr>
                {extra_rows}
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">제목</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;">{title}</td>
                </tr>
                <tr>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;background:#f9fafb;font-weight:600;">내용</td>
                    <td style="padding:8px 12px;border:1px solid #e5e7eb;white-space:pre-wrap;">{content}</td>
                </tr>
            </table>
        </div>
    </div>
    """


# ── Customer confirmation email ──────────────────────────────────────────────


def _build_customer_html(
    inquiry_type: str,
    name: str,
    inquiry_id: str,
) -> str:
    """Build HTML confirmation email for the customer."""
    label = _type_label(inquiry_type)

    return f"""
    <div style="font-family:'Pretendard',sans-serif;max-width:600px;margin:0 auto;padding:24px;">
        <h2 style="color:#1a1a1a;margin-bottom:8px;">BPK Hub {label} 접수 확인</h2>
        <p style="color:#374151;line-height:1.7;">
            안녕하세요, <strong>{name}</strong>님.<br>
            {label}이 정상적으로 접수되었습니다.
        </p>
        <div style="background:#f0f9ff;border-left:4px solid #2563eb;padding:16px;border-radius:4px;margin:16px 0;">
            <p style="margin:0;font-size:14px;color:#1e40af;">
                <strong>접수번호:</strong> {inquiry_id}<br>
                <strong>예상 회신:</strong> 영업일 기준 1~2일 이내
            </p>
        </div>
        <p style="color:#6b7280;font-size:13px;">
            추가 문의사항이 있으시면 <a href="mailto:info@bpkhub.co.kr" style="color:#2563eb;">info@bpkhub.co.kr</a>로 연락 부탁드립니다.
        </p>
        <hr style="border:none;border-top:1px solid #e5e7eb;margin:24px 0;">
        <p style="color:#9ca3af;font-size:12px;">
            본 메일은 발신 전용입니다. 회신하지 마세요.
        </p>
    </div>
    """


# ── Public send functions ────────────────────────────────────────────────────


async def send_inquiry_admin_email(
    inquiry_type: str,
    inquiry_id: str,
    name: str,
    email: str,
    phone: str,
    company_name: str | None,
    title: str,
    content: str,
    extra_fields: dict | None = None,
) -> bool:
    """Send inquiry notification to admin. Returns True if sent."""
    label = _type_label(inquiry_type)
    admin_email = settings.INQUIRY_ADMIN_EMAIL

    html = _build_admin_html(
        inquiry_type=inquiry_type,
        name=name,
        email=email,
        phone=phone,
        company_name=company_name,
        title=title,
        content=content,
        extra_fields=extra_fields,
        inquiry_id=inquiry_id,
    )

    result = await send_email(
        to=admin_email,
        subject=f"[BPK Hub] 새 {label} 접수 — {title}",
        html=html,
    )
    if result:
        logger.info("Admin inquiry email sent for %s (id=%s)", inquiry_type, inquiry_id)
        return True
    else:
        logger.warning("Admin inquiry email NOT sent for %s (id=%s)", inquiry_type, inquiry_id)
        return False


async def send_inquiry_customer_email(
    inquiry_type: str,
    inquiry_id: str,
    name: str,
    email: str,
) -> bool:
    """Send confirmation email to the customer. Returns True if sent."""
    label = _type_label(inquiry_type)

    html = _build_customer_html(
        inquiry_type=inquiry_type,
        name=name,
        inquiry_id=inquiry_id,
    )

    result = await send_email(
        to=email,
        subject=f"[BPK Hub] {label} 접수가 완료되었습니다",
        html=html,
    )
    if result:
        logger.info("Customer confirmation email sent to %s (id=%s)", email, inquiry_id)
        return True
    else:
        logger.warning("Customer confirmation email NOT sent to %s (id=%s)", email, inquiry_id)
        return False
