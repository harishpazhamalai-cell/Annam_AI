from typing import Any
from app.database.mongodb import get_db
from app.utils.helpers import new_id, utc_now


async def log_audit(
    actor_id: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    db = get_db()
    now = utc_now()
    doc = {
        "_id": new_id("aud"),
        "actor_id": actor_id,
        "actor_role": actor_role,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "details": details or {},
        "created_at": now,
    }
    await db["audit_logs"].insert_one(doc)
