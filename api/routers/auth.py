
import logging
import json
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request

from api.deps import audit
from api.schemas import LoginRequest, TokenResponse
from core import db
from core.ratelimit import rate_limit
from core.security import User, create_token, hash_password, require_role, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("api.auth")
_DUMMY_HASH = hash_password("dummy-password-for-timing")

TICKET_TTL = 30


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit(10, 60, "login"))])
def login(body: LoginRequest, request: Request):
    user = db.query_one("SELECT username, password_hash, role, active FROM users WHERE username = %s",
                        (body.username,))
    ok = verify_password(body.password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not ok or not user["active"]:
        audit(request, body.username, "login_failed")
        raise HTTPException(401, "Incorrect username or password")
    db.execute("UPDATE users SET last_login_at = now() WHERE username = %s", (user["username"],))
    token, ttl = create_token(user["username"], user["role"])
    audit(request, user["username"], "login_success")
    return TokenResponse(access_token=token, expires_in=ttl, username=user["username"], role=user["role"])


@router.post("/ws-ticket", dependencies=[Depends(rate_limit(30, 60, "ws_ticket"))])
async def create_ws_ticket(
    request: Request,
    user: User = Depends(require_role("viewer")),
):
    redis_client = getattr(request.app.state, "redis", None)
    if redis_client is None:
        raise HTTPException(503, "Redis is unavailable")

    ticket = secrets.token_urlsafe(32)
    key = f"sentinel:ws_ticket:{ticket}"
    payload = json.dumps({"sub": user.name, "role": user.role})

    try:
        await redis_client.set(key, payload, ex=TICKET_TTL, nx=True)
    except Exception:
        log.exception("Unable to create WebSocket ticket")
        raise HTTPException(503, "Unable to create WebSocket ticket")

    return {"ticket": ticket, "expires_in": TICKET_TTL}


@router.get("/me")
def me(user: User = Depends(require_role("viewer"))):
    return {"username": user.name, "role": user.role}
