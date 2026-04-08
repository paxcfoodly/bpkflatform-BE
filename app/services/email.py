"""
BPK Hub — Email Service (Resend)
"""
import logging

from app.core.config import get_settings

logger = logging.getLogger("bpk.email")
settings = get_settings()


async def send_email(
    to: str | list[str],
    subject: str,
    html: str,
) -> dict | None:
    """
    Send an email via Resend API.
    Returns the Resend response dict on success, None if API key is not configured.
    """
    if not settings.RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not set — email not sent to %s", to)
        return None

    try:
        import resend

        resend.api_key = settings.RESEND_API_KEY

        params = {
            "from": settings.EMAIL_FROM,
            "to": to if isinstance(to, list) else [to],
            "subject": subject,
            "html": html,
        }

        result = resend.Emails.send(params)
        logger.info("Email sent: %s → %s", subject, to)
        return result

    except Exception as e:
        logger.error("Failed to send email: %s", e, exc_info=True)
        return None
