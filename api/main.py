import asyncio
import json
import logging
import os
from pathlib import Path

import redis
import redis.asyncio as aioredis
from core.config import get_settings
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

load_dotenv()
get_settings.cache_clear()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

# =========================================================
# FASTAPI APP
# =========================================================

app = FastAPI(
    title="UPI Fraud Detection API",
    description="Fraud detection API using XGBoost, PostgreSQL and a real-time Redis Streams pipeline",
    version="2.0"
)

from api.routers.auth import router as auth_router
from api.routers.settings import router as settings_router
from api.routers.dashboard import router as dashboard_router
from api.routers.system import router as system_router
from api.routers.analytics import router as analytics_router
from api.routers.models import router as models_router
from api.routers.transactions import router as transactions_router
from api.routers.legacy import router as legacy_router
from api.ws import router as ws_router, manager

app.include_router(auth_router)
app.include_router(settings_router)
app.include_router(dashboard_router)
app.include_router(system_router)
app.include_router(analytics_router)
app.include_router(models_router)
app.include_router(transactions_router)
app.include_router(legacy_router)
app.include_router(ws_router)


# =========================================================
# LOAD ML MODEL
# =========================================================

BASE_DIR = Path(__file__).resolve().parents[1]

STATIC_DIR = BASE_DIR / "static"

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    from fastapi.responses import FileResponse

    @app.get("/app/", include_in_schema=False)
    def dashboard():
        return FileResponse(STATIC_DIR / "index.html")

# =========================================================
# Redis / Streaming Configuration


settings = get_settings()

REDIS_HOST = settings.redis_host
REDIS_PORT = settings.redis_port
REDIS_PASSWORD = settings.redis_password or None
REDIS_SSL = settings.redis_ssl
STREAM_NAME = settings.stream_name
CONSUMER_GROUP = settings.consumer_group
ALERT_CHANNEL = settings.alert_channel
# =========================================================
# Authenticated WebSocket uses the shared Redis alert manager.

async def alert_listener():
    """Background task: relay Redis pub/sub alerts to WebSocket clients."""

    redis_client = None
    pubsub = None

    try:
        redis_client = aioredis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            password=REDIS_PASSWORD,
            ssl=REDIS_SSL,
            decode_responses=True,
        )

        pubsub = redis_client.pubsub()

        await pubsub.subscribe(ALERT_CHANNEL)

        logger.info(
            "Subscribed to '%s' for live alert broadcasting",
            ALERT_CHANNEL,
        )

        while True:
            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=1.0,
            )

            if message is not None:
                if message["type"] == "message":
                    await manager.broadcast(message["data"])

            await asyncio.sleep(0.01)

    except asyncio.CancelledError:
        logger.info("Alert listener cancelled")

    except Exception:
        logger.exception("Alert listener stopped")

    finally:
        try:
            if pubsub is not None:
                await pubsub.unsubscribe(ALERT_CHANNEL)
                await pubsub.aclose()
        except Exception:
            pass

        try:
            if redis_client is not None:
                await redis_client.aclose()
        except Exception:
            pass

        logger.info("Redis alert listener closed")


# =========================================================
# APPLICATION STARTUP / SHUTDOWN
# =========================================================


alert_listener_task = None


@app.on_event("startup")
async def on_startup():
    global alert_listener_task

    # Async Redis connection for system health and stream monitoring
    app.state.redis = aioredis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        ssl=REDIS_SSL,
        decode_responses=True,
    )

    # Synchronous Redis connection for heartbeat monitoring
    app.state.sync_redis = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        ssl=REDIS_SSL,
        decode_responses=True,
    )

    # Verify Redis connectivity
    await app.state.redis.ping()
    app.state.sync_redis.ping()

    alert_listener_task = asyncio.create_task(alert_listener())

    logger.info("Redis connections initialized")
    logger.info("Redis alert listener started")


@app.on_event("shutdown")
async def on_shutdown():
    global alert_listener_task

    if alert_listener_task is not None:
        alert_listener_task.cancel()

        try:
            await alert_listener_task
        except asyncio.CancelledError:
            pass

        logger.info("Redis alert listener stopped")

    if hasattr(app.state, "redis"):
        await app.state.redis.aclose()

    if hasattr(app.state, "sync_redis"):
        app.state.sync_redis.close()

    logger.info("Redis connections closed")

