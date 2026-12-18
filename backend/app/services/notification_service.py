import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from app.config.settings import settings
from app.database.mongodb import get_db
from app.services.realtime_service import realtime_hub
from app.utils.helpers import new_id, sanitize_doc, utc_now

logger = logging.getLogger("annam_ai.notifications")


def send_email_notification(to_email: str, subject: str, body: str) -> dict[str, Any]:
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.info("[Email Preview - SMTP not configured] To: %s | Subject: %s", to_email, subject)
        return {"sent": False, "mode": "development_preview", "to": to_email, "subject": subject}

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return {"sent": True, "mode": "smtp", "to": to_email}
    except Exception as exc:
        logger.warning("Failed to send SMTP email to %s: %s", to_email, exc)
        return {"sent": False, "mode": "smtp_error", "error": str(exc)}


async def create_notification(
    user_id: str,
    notif_type: str,
    title_en: str,
    message_en: str,
    title_ta: str | None = None,
    message_ta: str | None = None,
    related_id: str | None = None,
    email_to: str | None = None,
) -> dict[str, Any]:
    db = get_db()
    now = utc_now()
    email_status = None
    if email_to:
        email_status = send_email_notification(email_to, f"[Annam AI] {title_en}", message_en)

    doc = {
        "_id": new_id("ntf"),
        "user_id": user_id,
        "type": notif_type,
        "title_en": title_en,
        "title_ta": title_ta or title_en,
        "message_en": message_en,
        "message_ta": message_ta or message_en,
        "related_id": related_id,
        "is_read": False,
        "email_status": email_status,
        "created_at": now,
        "updated_at": now,
    }
    await db["notifications"].insert_one(doc)
    await realtime_hub.send_to_user(
        user_id,
        "notification_created",
        {"notification": sanitize_doc(doc)},
    )
    return doc
