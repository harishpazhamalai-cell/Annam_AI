import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.database.mongodb import get_db
from app.services.realtime_service import realtime_hub
from app.utils.security import decode_token

router = APIRouter(tags=["Realtime WebSockets"])


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(default="")) -> None:
    if not token:
        await websocket.close(code=4401, reason="Missing authentication token")
        return

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=4401, reason="Invalid token type")
            return
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=4401, reason="Invalid token subject")
            return
    except jwt.PyJWTError:
        await websocket.close(code=4401, reason="Invalid or expired token")
        return

    db = get_db()
    user = await db["users"].find_one({"_id": user_id})
    if not user or user.get("is_suspended"):
        await websocket.close(code=4403, reason="User not found or suspended")
        return

    await realtime_hub.connect_user(websocket, str(user["_id"]), str(user["role"]))
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await realtime_hub.disconnect(websocket)
    except Exception:
        await realtime_hub.disconnect(websocket)


@router.websocket("/ws/public")
async def public_websocket_endpoint(websocket: WebSocket) -> None:
    await realtime_hub.connect_public(websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await realtime_hub.disconnect(websocket)
    except Exception:
        await realtime_hub.disconnect(websocket)
