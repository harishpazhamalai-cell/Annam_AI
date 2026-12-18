from datetime import datetime, timezone
import re
from typing import Any
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(dt: datetime | str | None) -> str | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def parse_dt(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def new_id(prefix: str = "") -> str:
    raw = str(uuid.uuid4())
    return f"{prefix}_{raw}" if prefix else raw


def sanitize_text(value: str | None, max_len: int = 500) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value))
    cleaned = cleaned.replace("$", "").strip()
    return cleaned[:max_len]


def safe_regex_filter(query_str: str | None) -> dict[str, Any] | None:
    cleaned = sanitize_text(query_str, max_len=100)
    if not cleaned:
        return None
    return {"$regex": re.escape(cleaned), "$options": "i"}


def sanitize_doc(doc: dict[str, Any] | None, strip_keys: set[str] | None = None) -> dict[str, Any] | None:
    if doc is None:
        return None
    out: dict[str, Any] = {}
    blocked = strip_keys or {"password_hash"}
    for k, v in doc.items():
        if k in blocked:
            continue
        if k == "_id":
            out["id"] = str(v)
        elif isinstance(v, datetime):
            out[k] = to_iso(v)
        else:
            out[k] = v
    if "id" not in out and "_id" in doc:
        out["id"] = str(doc["_id"])
    return out
