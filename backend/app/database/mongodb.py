from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mongomock_motor import AsyncMongoMockClient
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING

from app.config.settings import settings
from app.database.supabase_adapter import SupabaseDatabase

logger = logging.getLogger("annam_ai.db")

COLLECTIONS = [
    "users",
    "donor_profiles",
    "ngo_profiles",
    "volunteer_profiles",
    "donations",
    "donation_requests",
    "matches",
    "collection_tasks",
    "notifications",
    "food_safety_records",
    "impact_reports",
    "audit_logs",
    "ai_predictions",
]


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return {"__dt__": obj.astimezone(timezone.utc).isoformat()}
    return str(obj)


def _json_object_hook(obj: dict[str, Any]) -> Any:
    if "__dt__" in obj and len(obj) == 1:
        return datetime.fromisoformat(obj["__dt__"])
    return obj


class PersistentCollectionProxy:
    """Thin async proxy over a mongomock-motor collection that persists snapshots to JSON."""

    def __init__(self, inner: Any, name: str, db_manager: "DatabaseManager") -> None:
        self._inner = inner
        self._name = name
        self._db_manager = db_manager

    def __getattr__(self, item: str) -> Any:
        return getattr(self._inner, item)

    async def insert_one(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.insert_one(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def insert_many(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.insert_many(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def update_one(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.update_one(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def update_many(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.update_many(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def replace_one(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.replace_one(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def delete_one(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.delete_one(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def delete_many(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.delete_many(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res

    async def find_one_and_update(self, *args: Any, **kwargs: Any) -> Any:
        res = await self._inner.find_one_and_update(*args, **kwargs)
        await self._db_manager.save_snapshot()
        return res


class PersistentDatabaseProxy:
    def __init__(self, inner_db: Any, db_manager: "DatabaseManager") -> None:
        self._inner_db = inner_db
        self._db_manager = db_manager
        self._proxies: dict[str, PersistentCollectionProxy] = {}

    def __getitem__(self, name: str) -> PersistentCollectionProxy:
        if name not in self._proxies:
            self._proxies[name] = PersistentCollectionProxy(
                self._inner_db[name], name, self._db_manager
            )
        return self._proxies[name]

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


class DatabaseManager:
    def __init__(self) -> None:
        self.client: Any = None
        self.raw_db: Any = None
        self.db: Any = None
        self.mode: str = "uninitialized"
        self.supabase_status: str = "not_configured"
        self._save_lock = asyncio.Lock()
        self.snapshot_path = Path(settings.DATA_DIR) / "db_snapshot.json"

    async def connect(self) -> None:
        # 1. Primary: Supabase PostgreSQL via PostgREST + Secret Key
        if settings.SUPABASE_URL and settings.SUPABASE_SECRET_KEY and settings.APP_ENV != "test":
            supa_db = SupabaseDatabase(settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY)
            ok, detail = await supa_db.ping_schema()
            if ok:
                self.client = supa_db
                self.raw_db = supa_db
                self.db = supa_db
                self.mode = "supabase_postgres"
                self.supabase_status = "connected_schema_ready"
                logger.info("Connected to Supabase PostgreSQL (%s)", settings.SUPABASE_URL)
                return
            else:
                await supa_db.close()
                self.supabase_status = f"schema_pending: {detail}"
                logger.warning(
                    "Supabase reachable at %s, but schema tables are not created yet (%s). "
                    "Run supabase/schema.sql in Supabase SQL Editor.",
                    settings.SUPABASE_URL,
                    detail,
                )
                if not settings.USE_LOCAL_DB_FALLBACK:
                    raise RuntimeError(
                        "Supabase tables missing. Execute supabase/schema.sql in Supabase SQL Editor."
                    )

        # 2. Alternative: MongoDB / MongoDB Atlas
        if settings.MONGODB_URI:
            try:
                motor_client = AsyncIOMotorClient(
                    settings.MONGODB_URI,
                    serverSelectionTimeoutMS=4000,
                )
                await motor_client.admin.command("ping")
                self.client = motor_client
                self.raw_db = motor_client[settings.MONGODB_DB_NAME]
                self.db = self.raw_db
                self.mode = "mongodb"
                logger.info("Connected to MongoDB (%s)", settings.MONGODB_DB_NAME)
                await self.ensure_indexes()
                return
            except Exception as exc:
                logger.warning("MongoDB connection failed (%s); checking fallback.", exc)
                if not settings.USE_LOCAL_DB_FALLBACK:
                    raise

        # 3. Local Development / Test Fallback
        mock_client = AsyncMongoMockClient()
        self.client = mock_client
        self.raw_db = mock_client[settings.MONGODB_DB_NAME]
        self.db = PersistentDatabaseProxy(self.raw_db, self)
        self.mode = "local_persistent_fallback"
        await self._load_snapshot()
        await self.ensure_indexes()
        logger.info("Using local persistent fallback store (%s)", self.snapshot_path)

    async def disconnect(self) -> None:
        if self.mode == "local_persistent_fallback":
            await self.save_snapshot()
        elif self.mode == "supabase_postgres" and self.client is not None:
            await self.client.close()
        elif self.client is not None and self.mode == "mongodb":
            self.client.close()

    async def _load_snapshot(self) -> None:
        if not self.snapshot_path.exists():
            return
        try:
            raw = self.snapshot_path.read_text(encoding="utf-8")
            if not raw.strip():
                return
            data = json.loads(raw, object_hook=_json_object_hook)
            for col_name in COLLECTIONS:
                docs = data.get(col_name, [])
                if docs:
                    await self.raw_db[col_name].insert_many(docs)
        except Exception as exc:
            logger.error("Failed to load DB snapshot: %s", exc)

    async def save_snapshot(self) -> None:
        if self.mode != "local_persistent_fallback":
            return
        async with self._save_lock:
            self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            payload: dict[str, list[dict[str, Any]]] = {}
            for col_name in COLLECTIONS:
                cursor = self.raw_db[col_name].find({})
                payload[col_name] = await cursor.to_list(length=None)
            tmp_path = self.snapshot_path.with_suffix(".json.tmp")
            tmp_path.write_text(
                json.dumps(payload, default=_json_default, indent=2),
                encoding="utf-8",
            )
            tmp_path.replace(self.snapshot_path)

    async def ensure_indexes(self) -> None:
        if self.mode == "supabase_postgres":
            return
        d = self.raw_db
        await d["users"].create_index([("email", ASCENDING)], unique=True)
        await d["users"].create_index([("role", ASCENDING), ("verification_status", ASCENDING)])
        await d["donor_profiles"].create_index([("user_id", ASCENDING)], unique=True)
        await d["ngo_profiles"].create_index([("user_id", ASCENDING)], unique=True)
        await d["ngo_profiles"].create_index([("verification_status", ASCENDING)])
        await d["volunteer_profiles"].create_index([("user_id", ASCENDING)], unique=True)
        await d["donations"].create_index([("donor_id", ASCENDING), ("created_at", DESCENDING)])
        await d["donations"].create_index([("status", ASCENDING), ("collection_deadline", ASCENDING)])
        await d["donations"].create_index([("city", ASCENDING), ("food_category", ASCENDING)])
        await d["donation_requests"].create_index([("donation_id", ASCENDING), ("ngo_id", ASCENDING)])
        await d["matches"].create_index([("donation_id", ASCENDING), ("match_score", DESCENDING)])
        await d["collection_tasks"].create_index([("volunteer_id", ASCENDING), ("status", ASCENDING)])
        await d["collection_tasks"].create_index([("donation_id", ASCENDING)])
        await d["notifications"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await d["food_safety_records"].create_index([("donation_id", ASCENDING)])
        await d["impact_reports"].create_index([("period", ASCENDING)])
        await d["audit_logs"].create_index([("created_at", DESCENDING)])
        await d["ai_predictions"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await d["ai_predictions"].create_index([("prediction_type", ASCENDING), ("created_at", DESCENDING)])


db_manager = DatabaseManager()


def get_db() -> Any:
    return db_manager.db
