from typing import Any

from fastapi import APIRouter, Depends

from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.utils.helpers import sanitize_doc, utc_now

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
async def list_notifications(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    items = (
        await db["notifications"]
        .find({"user_id": current_user["id"]})
        .sort("created_at", -1)
        .to_list(length=50)
    )
    unread = sum(1 for i in items if not i.get("is_read"))
    return {"notifications": [sanitize_doc(i) for i in items], "unread_count": unread}


@router.patch("/{notification_id}/read")
async def mark_read(
    notification_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    await db["notifications"].update_one(
        {"_id": notification_id, "user_id": current_user["id"]},
        {"$set": {"is_read": True, "updated_at": utc_now()}},
    )
    return {"message": "Marked as read."}


@router.post("/read-all")
async def mark_all_read(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    await db["notifications"].update_many(
        {"user_id": current_user["id"], "is_read": False},
        {"$set": {"is_read": True, "updated_at": utc_now()}},
    )
    return {"message": "All notifications marked as read."}
