
"""WebSocket fan-out using short-lived, single-use Redis tickets."""
import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from core.config import get_settings
from core.security import ROLE_RANK

log = logging.getLogger("api.ws")
router = APIRouter()
MAX_CONNECTIONS = 200

CONSUME_TICKET = """
local value = redis.call('GET', KEYS[1])
if value then
    redis.call('DEL', KEYS[1])
end
return value
"""


class ConnectionManager:
    def __init__(self):
        self.clients: set[WebSocket] = set()
        self.messages_sent = 0
        self.last_message_at: float | None = None

    async def broadcast(self, text: str) -> None:
        dead = []
        for ws in list(self.clients):
            try:
                await asyncio.wait_for(ws.send_text(text), timeout=2)
                self.messages_sent += 1
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


manager = ConnectionManager()


async def pubsub_listener(app) -> None:
    """Runs for the life of the app; reconnects on Redis failure."""
    channel = get_settings().alert_channel
    while True:
        ps = None
        try:
            ps = app.state.redis.pubsub()
            await ps.subscribe(channel)
            async for msg in ps.listen():
                if msg.get("type") == "message":
                    manager.last_message_at = asyncio.get_running_loop().time()
                    if manager.clients:
                        await manager.broadcast(msg["data"])
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Redis Pub/Sub listener error; retrying")
            await asyncio.sleep(2)
        finally:
            if ps is not None:
                try:
                    await ps.unsubscribe(channel)
                    await ps.aclose()
                except Exception:
                    pass


@router.websocket("/ws/live")
async def live(ws: WebSocket, ticket: str | None = None):
    settings = get_settings()

    if settings.ws_require_auth and settings.auth_required:
        if not ticket:
            await ws.accept()
            await ws.close(code=4401)
            return

        try:
            key = f"sentinel:ws_ticket:{ticket}"
            raw = await ws.app.state.redis.eval(CONSUME_TICKET, 1, key)

            if not raw:
                await ws.accept()
                await ws.close(code=4401)
                return

            payload = json.loads(raw)
            if ROLE_RANK.get(payload.get("role"), 0) < ROLE_RANK["viewer"]:
                await ws.accept()
                await ws.close(code=4401)
                return

        except Exception:
            log.exception("WebSocket ticket validation failed")
            await ws.accept()
            await ws.close(code=1013)
            return

    if len(manager.clients) >= MAX_CONNECTIONS:
        await ws.close(code=4429)
        return

    await ws.accept()
    manager.clients.add(ws)

    await ws.send_text(json.dumps({
        "type": "hello",
        "channel": settings.alert_channel,
        "connections": len(manager.clients),
    }))

    try:
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        manager.clients.discard(ws)
