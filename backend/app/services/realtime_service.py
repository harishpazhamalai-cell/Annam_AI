from __future__ import annotations

import asyncio
from collections import defaultdict
import logging
from typing import Any

from fastapi import WebSocket

from app.utils.helpers import to_iso, utc_now

logger = logging.getLogger("annam_ai.realtime")


class RealtimeHub:
    """Manages authenticated and public WebSocket connections for live updates."""

    def __init__(self) -> None:
        self._user_sockets: dict[str, set[WebSocket]] = defaultdict(set)
        self._role_sockets: dict[str, set[WebSocket]] = defaultdict(set)
        self._socket_meta: dict[WebSocket, tuple[str, str]] = {}
        self._public_sockets: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect_user(self, websocket: WebSocket, user_id: str, role: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._user_sockets[user_id].add(websocket)
            self._role_sockets[role].add(websocket)
            self._socket_meta[websocket] = (user_id, role)
        await self._safe_send(
            websocket,
            {
                "type": "connected",
                "user_id": user_id,
                "role": role,
                "ts": to_iso(utc_now()),
            },
        )

    async def connect_public(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._public_sockets.add(websocket)
        await self._safe_send(
            websocket,
            {"type": "public_connected", "ts": to_iso(utc_now())},
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._public_sockets.discard(websocket)
            meta = self._socket_meta.pop(websocket, None)
            if meta:
                uid, role = meta
                self._user_sockets[uid].discard(websocket)
                if not self._user_sockets[uid]:
                    self._user_sockets.pop(uid, None)
                self._role_sockets[role].discard(websocket)
                if not self._role_sockets[role]:
                    self._role_sockets.pop(role, None)

    async def _safe_send(self, ws: WebSocket, payload: dict[str, Any]) -> bool:
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            await self.disconnect(ws)
            return False

    async def send_to_user(self, user_id: str, event_type: str, data: dict[str, Any] | None = None) -> None:
        async with self._lock:
            targets = list(self._user_sockets.get(user_id, ()))
        if not targets:
            return
        payload = {"type": event_type, "data": data or {}, "ts": to_iso(utc_now())}
        await asyncio.gather(*(self._safe_send(ws, payload) for ws in targets), return_exceptions=True)

    async def send_to_roles(self, roles: list[str], event_type: str, data: dict[str, Any] | None = None) -> None:
        async with self._lock:
            targets: list[WebSocket] = []
            for role in roles:
                targets.extend(self._role_sockets.get(role, ()))
        if not targets:
            return
        payload = {"type": event_type, "data": data or {}, "ts": to_iso(utc_now())}
        unique_targets = list(dict.fromkeys(targets))
        await asyncio.gather(*(self._safe_send(ws, payload) for ws in unique_targets), return_exceptions=True)

    async def broadcast_public(self, event_type: str, data: dict[str, Any] | None = None) -> None:
        async with self._lock:
            targets = list(self._public_sockets) + list(self._socket_meta.keys())
        if not targets:
            return
        payload = {"type": event_type, "data": data or {}, "ts": to_iso(utc_now())}
        unique_targets = list(dict.fromkeys(targets))
        await asyncio.gather(*(self._safe_send(ws, payload) for ws in unique_targets), return_exceptions=True)

    def stats(self) -> dict[str, int]:
        return {
            "authenticated_users": len(self._user_sockets),
            "authenticated_connections": len(self._socket_meta),
            "public_connections": len(self._public_sockets),
        }


realtime_hub = RealtimeHub()
