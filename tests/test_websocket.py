import json
import time

import pytest
from starlette.websockets import WebSocketDisconnect

from core.config import get_settings


def _assert_rejected(client, url):
    """Server accepts, then closes with 4401 so browsers can read the reason code."""
    with client.websocket_connect(url) as ws:
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4401


def _ticket(client, admin):
    r = client.post("/auth/ws-ticket", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["ticket"]


def test_ws_rejects_missing_bad_or_jwt_in_url(client, admin):
    jwt_token = admin["Authorization"].split()[1]
    for url in ("/ws/live", "/ws/live?ticket=garbage", f"/ws/live?token={jwt_token}"):   # JWT in URL is NOT accepted
        _assert_rejected(client, url)


def test_ws_ticket_requires_authentication(client):
    assert client.post("/auth/ws-ticket").status_code == 401


def test_ws_accepts_valid_ticket_and_pings(client, admin):
    with client.websocket_connect(f"/ws/live?ticket={_ticket(client, admin)}") as ws:
        assert ws.receive_json()["type"] == "hello"
        ws.send_text("ping"); assert ws.receive_json() == {"type": "pong"}


def test_ws_ticket_is_single_use(client, admin):
    t = _ticket(client, admin)
    with client.websocket_connect(f"/ws/live?ticket={t}") as ws:
        assert ws.receive_json()["type"] == "hello"
    _assert_rejected(client, f"/ws/live?ticket={t}")


def test_ws_broadcasts_published_predictions(client, admin, fake_server):
    import fakeredis
    pub = fakeredis.FakeStrictRedis(server=fake_server, decode_responses=True)
    with client.websocket_connect(f"/ws/live?ticket={_ticket(client, admin)}") as ws:
        ws.receive_json()
        got = None
        for _ in range(40):                                  # wait for the background subscriber to attach
            pub.publish(get_settings().alert_channel, json.dumps({"type": "prediction", "transaction_id": 42, "alert": True}))
            time.sleep(0.05)
            try:
                got = ws.receive_json(); break
            except Exception:
                continue
        assert got and got["transaction_id"] == 42
