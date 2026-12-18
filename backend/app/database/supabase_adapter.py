from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import re
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger("annam_ai.supabase")

JSONB_ARRAY_CONTAINS_FIELDS = {"assigned_ngo_ids"}


def _serialize_value(val: Any) -> Any:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val.isoformat()
    if isinstance(val, dict):
        return {k: _serialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_serialize_value(v) for v in val]
    return val


def _to_pg_doc(doc: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in doc.items():
        col = "id" if k == "_id" else k
        out[col] = _serialize_value(v)
    return out


def _from_pg_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    out = dict(doc)
    if "id" in out and "_id" not in out:
        out["_id"] = out["id"]
    return out


def _unescape_regex(pattern: str) -> str:
    # Convert re.escape() text back to plain substring for PostgREST ilike
    return re.sub(r"\\(.)", r"\1", pattern)


def _format_scalar(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, datetime):
        return _serialize_value(v)
    return str(v)


def _encode_postgrest_expr(col: str, cond: Any) -> str:
    """Encode a single field condition into PostgREST expression syntax (without leading '?')."""
    col = "id" if col == "_id" else col
    if cond is None:
        return f"{col}.is.null"
    if isinstance(cond, dict):
        parts = []
        for op, val in cond.items():
            if op == "$in":
                joined = ",".join(_format_scalar(x) for x in val)
                parts.append(f"{col}.in.({joined})")
            elif op == "$ne":
                if val is None:
                    parts.append(f"{col}.not.is.null")
                else:
                    parts.append(f"{col}.neq.{_format_scalar(val)}")
            elif op == "$gte":
                parts.append(f"{col}.gte.{_format_scalar(val)}")
            elif op == "$lte":
                parts.append(f"{col}.lte.{_format_scalar(val)}")
            elif op == "$gt":
                parts.append(f"{col}.gt.{_format_scalar(val)}")
            elif op == "$lt":
                parts.append(f"{col}.lt.{_format_scalar(val)}")
            elif op == "$regex":
                plain = _unescape_regex(str(val)).replace("*", "")
                parts.append(f"{col}.ilike.*{plain}*")
        return ",".join(parts)
    if col in JSONB_ARRAY_CONTAINS_FIELDS and isinstance(cond, str):
        return f"{col}.cs.{json.dumps([cond])}"
    return f"{col}.eq.{_format_scalar(cond)}"


def _build_query_params(query: dict[str, Any] | None) -> list[tuple[str, str]]:
    if not query:
        return []
    params: list[tuple[str, str]] = []
    for k, v in query.items():
        if k == "$or" and isinstance(v, list):
            inner = []
            for branch in v:
                if len(branch) == 1:
                    bk, bv = next(iter(branch.items()))
                    inner.append(_encode_postgrest_expr(bk, bv))
                else:
                    sub = ",".join(_encode_postgrest_expr(bk, bv) for bk, bv in branch.items())
                    inner.append(f"and({sub})")
            params.append(("or", f"({','.join(inner)})"))
        elif k == "$and" and isinstance(v, list):
            for item in v:
                params.extend(_build_query_params(item))
        else:
            col = "id" if k == "_id" else k
            if v is None:
                params.append((col, "is.null"))
            elif isinstance(v, dict):
                for op, val in v.items():
                    if op == "$in":
                        joined = ",".join(_format_scalar(x) for x in val)
                        params.append((col, f"in.({joined})"))
                    elif op == "$ne":
                        if val is None:
                            params.append((col, "not.is.null"))
                        else:
                            params.append((col, f"neq.{_format_scalar(val)}"))
                    elif op == "$gte":
                        params.append((col, f"gte.{_format_scalar(val)}"))
                    elif op == "$lte":
                        params.append((col, f"lte.{_format_scalar(val)}"))
                    elif op == "$gt":
                        params.append((col, f"gt.{_format_scalar(val)}"))
                    elif op == "$lt":
                        params.append((col, f"lt.{_format_scalar(val)}"))
                    elif op == "$regex":
                        plain = _unescape_regex(str(val)).replace("*", "")
                        params.append((col, f"ilike.*{plain}*"))
            elif col in JSONB_ARRAY_CONTAINS_FIELDS and isinstance(v, str):
                params.append((col, f"cs.{json.dumps([v])}"))
            else:
                params.append((col, f"eq.{_format_scalar(v)}"))
    return params


class SupabaseUpdateResult:
    def __init__(self, modified_count: int) -> None:
        self.modified_count = modified_count
        self.matched_count = modified_count


class SupabaseInsertResult:
    def __init__(self, inserted_id: str) -> None:
        self.inserted_id = inserted_id


class SupabaseCursor:
    def __init__(self, col: "SupabaseCollection", query: dict[str, Any] | None) -> None:
        self._col = col
        self._query = query or {}
        self._sorts: list[tuple[str, int]] = []
        self._limit: int | None = None

    def sort(self, key_or_list: str | list[tuple[str, int]], direction: int = 1) -> "SupabaseCursor":
        if isinstance(key_or_list, list):
            self._sorts = key_or_list
        else:
            self._sorts = [(key_or_list, direction)]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        params = _build_query_params(self._query)
        params.append(("select", "*"))
        if self._sorts:
            order_parts = []
            for field, direction in self._sorts:
                col = "id" if field == "_id" else field
                order_parts.append(f"{col}.{'desc' if direction == -1 else 'asc'}")
            params.append(("order", ",".join(order_parts)))
        if length is not None:
            params.append(("limit", str(length)))

        resp = await self._col._db.client.get(
            f"{self._col._db.rest_url}/{self._col.name}",
            params=params,
        )
        resp.raise_for_status()
        rows = resp.json()
        return [_from_pg_doc(r) for r in rows if r is not None]  # type: ignore[misc]


class SupabaseCollection:
    def __init__(self, db: "SupabaseDatabase", name: str) -> None:
        self._db = db
        self.name = name

    def find(self, query: dict[str, Any] | None = None) -> SupabaseCursor:
        return SupabaseCursor(self, query)

    async def find_one(self, query: dict[str, Any] | None = None) -> dict[str, Any] | None:
        rows = await self.find(query).to_list(length=1)
        return rows[0] if rows else None

    async def count_documents(self, query: dict[str, Any] | None = None) -> int:
        params = _build_query_params(query)
        params.append(("select", "id"))
        resp = await self._db.client.get(
            f"{self._db.rest_url}/{self.name}",
            params=params,
            headers={"Prefer": "count=exact", "Range-Unit": "items", "Range": "0-0"},
        )
        resp.raise_for_status()
        content_range = resp.headers.get("content-range", "")
        if "/" in content_range:
            total = content_range.split("/")[-1]
            if total.isdigit():
                return int(total)
        return len(resp.json())

    async def insert_one(self, doc: dict[str, Any]) -> SupabaseInsertResult:
        pg_doc = _to_pg_doc(doc)
        resp = await self._db.client.post(
            f"{self._db.rest_url}/{self.name}",
            json=pg_doc,
            headers={"Prefer": "return=representation"},
        )
        if resp.status_code >= 400:
            logger.error("Supabase insert_one error on %s: %s %s", self.name, resp.status_code, resp.text)
            resp.raise_for_status()
        inserted = resp.json()
        row_id = inserted[0]["id"] if inserted else pg_doc.get("id", "")
        return SupabaseInsertResult(str(row_id))

    async def insert_many(self, docs: list[dict[str, Any]]) -> list[str]:
        if not docs:
            return []
        pg_docs = [_to_pg_doc(d) for d in docs]
        key_sets = {frozenset(d.keys()) for d in pg_docs}
        if len(key_sets) > 1:
            # PostgREST PGRST102 requires identical keys per batch; insert individually when heterogeneous
            ids: list[str] = []
            for d in docs:
                res = await self.insert_one(d)
                ids.append(res.inserted_id)
            return ids

        resp = await self._db.client.post(
            f"{self._db.rest_url}/{self.name}",
            json=pg_docs,
            headers={"Prefer": "return=representation"},
        )
        if resp.status_code >= 400:
            logger.error("Supabase insert_many error on %s: %s %s", self.name, resp.status_code, resp.text)
            resp.raise_for_status()
        return [str(r["id"]) for r in resp.json()]

    async def _apply_update(self, query: dict[str, Any], update: dict[str, Any], multi: bool = False) -> SupabaseUpdateResult:
        set_payload: dict[str, Any] = {}
        if "$set" in update:
            for k, v in update["$set"].items():
                if "." in k and k.startswith("details."):
                    # Nested JSONB field update on audit_logs.details
                    pass
                else:
                    set_payload["id" if k == "_id" else k] = _serialize_value(v)

        # Handle nested JSONB dot notation, $inc, $push, $addToSet cleanly
        has_special = (
            "$inc" in update
            or "$push" in update
            or "$addToSet" in update
            or any("." in k for k in update.get("$set", {}))
        )

        if has_special:
            targets = await self.find(query).to_list(length=None if multi else 1)
            modified = 0
            for doc in targets:
                merged_patch = dict(set_payload)
                for k, v in update.get("$set", {}).items():
                    if "." in k:
                        root_col, sub_key = k.split(".", 1)
                        existing_obj = dict(doc.get(root_col) or {})
                        existing_obj[sub_key] = _serialize_value(v)
                        merged_patch[root_col] = existing_obj
                for k, delta in update.get("$inc", {}).items():
                    merged_patch[k] = (doc.get(k) or 0) + delta
                for k, item in update.get("$push", {}).items():
                    arr = list(doc.get(k) or [])
                    arr.append(_serialize_value(item))
                    merged_patch[k] = arr
                for k, item in update.get("$addToSet", {}).items():
                    arr = list(doc.get(k) or [])
                    sv = _serialize_value(item)
                    if sv not in arr:
                        arr.append(sv)
                    merged_patch[k] = arr

                resp = await self._db.client.patch(
                    f"{self._db.rest_url}/{self.name}",
                    params=[("id", f"eq.{doc['id']}"), *_build_query_params(query)],
                    json=merged_patch,
                    headers={"Prefer": "return=representation"},
                )
                resp.raise_for_status()
                modified += len(resp.json())
            return SupabaseUpdateResult(modified)

        if not set_payload:
            return SupabaseUpdateResult(0)

        params = _build_query_params(query)
        resp = await self._db.client.patch(
            f"{self._db.rest_url}/{self.name}",
            params=params,
            json=set_payload,
            headers={"Prefer": "return=representation"},
        )
        if resp.status_code >= 400:
            logger.error("Supabase update error on %s: %s %s", self.name, resp.status_code, resp.text)
            resp.raise_for_status()
        return SupabaseUpdateResult(len(resp.json()))

    async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> SupabaseUpdateResult:
        return await self._apply_update(query, update, multi=False)

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]) -> SupabaseUpdateResult:
        return await self._apply_update(query, update, multi=True)

    async def delete_one(self, query: dict[str, Any]) -> int:
        doc = await self.find_one(query)
        if not doc:
            return 0
        resp = await self._db.client.delete(
            f"{self._db.rest_url}/{self.name}",
            params=[("id", f"eq.{doc['id']}")],
            headers={"Prefer": "return=representation"},
        )
        resp.raise_for_status()
        return len(resp.json())

    async def delete_many(self, query: dict[str, Any]) -> int:
        params = _build_query_params(query)
        if not params:
            # PostgREST blocks unconditional DELETE unless a filter is passed
            params = [("id", "not.is.null")]
        resp = await self._db.client.delete(
            f"{self._db.rest_url}/{self.name}",
            params=params,
            headers={"Prefer": "return=representation"},
        )
        resp.raise_for_status()
        return len(resp.json())

    async def create_index(self, *args: Any, **kwargs: Any) -> None:
        # Indexes are created in PostgreSQL via supabase/schema.sql
        return None


class SupabaseDatabase:
    def __init__(self, supabase_url: str, secret_key: str) -> None:
        base = supabase_url.rstrip("/")
        self.base_url = base
        self.rest_url = f"{base}/rest/v1"
        self.storage_url = f"{base}/storage/v1"
        self.secret_key = secret_key
        self.client = httpx.AsyncClient(
            timeout=15.0,
            headers={
                "apikey": secret_key,
                "User-Agent": "AnnamAI-Backend/1.1",
                "Content-Type": "application/json",
            },
        )
        self._collections: dict[str, SupabaseCollection] = {}

    def __getitem__(self, name: str) -> SupabaseCollection:
        if name not in self._collections:
            self._collections[name] = SupabaseCollection(self, name)
        return self._collections[name]

    def __getattr__(self, name: str) -> SupabaseCollection:
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]

    async def ping_schema(self) -> tuple[bool, str]:
        try:
            resp = await self.client.get(f"{self.rest_url}/users", params={"select": "id", "limit": "1"})
            if resp.status_code == 200:
                return True, "ok"
            return False, f"HTTP {resp.status_code}: {resp.text}"
        except Exception as exc:
            return False, str(exc)

    async def close(self) -> None:
        await self.client.aclose()
