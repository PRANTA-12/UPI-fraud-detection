"""Regression tests for the defects found in the project audit (each test pins one fix)."""
import json
import time

import fakeredis
import psycopg2
import pytest

from core import db
from core.cache import MAX_ENTRIES, _store, clear_cache, ttl_cache
from core.config import Settings, get_settings
from core.model_store import ModelStore
from streaming.common import encode_event
from streaming.consumer import Consumer
from streaming.replay_dlq import replay
from core.repository import fetch_transaction

S = get_settings


# ---- API wiring (previously defined but never registered) ---------------------------------------------------
def test_admin_is_seeded_from_environment_and_can_log_in(client):
    r = client.post("/auth/login", json={"username": "admin", "password": "Admin-test-pass-1"})
    assert r.status_code == 200 and r.json()["role"] == "admin"


def test_central_error_handler_and_request_id(client, admin):
    r = client.get("/transactions/1/explain?version=nope", headers=admin)
    assert r.status_code == 503 and r.json()["request_id"] == r.headers["x-request-id"]   # ModelNotAvailable -> 503, not 500


def test_security_headers_and_csp_on_dashboard(client):
    r = client.get("/app/")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/docs").headers          # Swagger UI needs its CDN


def test_cors_allows_only_configured_origins(client):
    ok = client.options("/health", headers={"Origin": "http://localhost:8001", "Access-Control-Request-Method": "GET"})
    bad = client.options("/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:8001"
    assert "access-control-allow-origin" not in bad.headers


def test_api_latency_is_recorded(client, admin):
    client.get("/health")
    assert client.get("/system/health", headers=admin).json()["components"]["api"]["latency"]["samples"] >= 1


@pytest.mark.parametrize("tid", [0, -1, 2_147_483_648, 99999999999])
def test_out_of_range_transaction_ids_are_422_not_500(client, admin, tid):
    for suffix in ("", "/explain", "/compare"):
        assert client.get(f"/transactions/{tid}{suffix}", headers=admin).status_code == 422


def test_predict_audit_records_the_authenticated_user(client, admin, monkeypatch):
    monkeypatch.setenv("LEGACY_ENDPOINTS_PUBLIC", "true"); S.cache_clear()
    assert client.post("/predict", json={"transaction_id": 5}, headers=admin).status_code == 200
    row = db.query_one("SELECT username FROM audit_log WHERE action = 'predict' ORDER BY audit_id DESC LIMIT 1")
    assert row["username"] == "admin"
    S.cache_clear()


def test_stream_status_uses_503_when_redis_is_down(client, monkeypatch):
    monkeypatch.setenv("LEGACY_ENDPOINTS_PUBLIC", "true"); S.cache_clear()
    async def boom(*a, **k): raise ConnectionError("down")
    monkeypatch.setattr(client.app.state.redis, "ping", boom)
    assert client.get("/stream/status").status_code == 503
    S.cache_clear()


def test_dashboard_kpis_expose_average_amount(client, admin):
    k = client.get("/dashboard/kpis", headers=admin).json()
    assert "average" in k["amounts"]


# ---- configuration safety ------------------------------------------------------------------------------------
def test_production_refuses_public_legacy_endpoints():
    with pytest.raises(ValueError, match="LEGACY_ENDPOINTS_PUBLIC"):
        Settings(app_env="production", jwt_secret="x" * 40, legacy_endpoints_public=True,
                 admin_password="Strong-pass-12345", db_password="p", redis_password="p")


def test_jwt_algorithm_none_is_rejected():
    with pytest.raises(ValueError):
        Settings(app_env="test", jwt_secret="x" * 40, jwt_algorithm="none")


# ---- cache is bounded ---------------------------------------------------------------------------------------
def test_ttl_cache_never_grows_without_bound():
    clear_cache()

    @ttl_cache(60)
    def f(i): return i
    for i in range(MAX_ENTRIES * 3):
        f(i)
    assert len(_store) <= MAX_ENTRIES


# ---- database / migrations ----------------------------------------------------------------------------------
def test_integrity_constraints_enforced(env):
    for sql in ("INSERT INTO fraud_predictions (transaction_id, fraud_probability, predicted_class, model_name, threshold) "
                "VALUES (5, 1.5, 0, 'x', 0.5)",
                "INSERT INTO fraud_predictions (transaction_id, fraud_probability, predicted_class, model_name, threshold) "
                "VALUES (5, 0.5, 7, 'x', 0.5)"):
        with pytest.raises(psycopg2.errors.CheckViolation):
            db.execute(sql)


def test_migrations_are_idempotent_and_downgrade_never_drops_data(env):
    from alembic import command
    from alembic.config import Config
    cfg = Config("alembic.ini")
    before = db.query_one("SELECT count(*) AS n FROM transactions")["n"]
    db.execute("INSERT INTO fraud_predictions (transaction_id, fraud_probability, predicted_class, model_name, threshold, model_version) "
               "VALUES (5, 0.1, 0, 'x', 0.5, 'keep')")
    command.downgrade(cfg, "0001")
    assert db.query_one("SELECT count(*) AS n FROM transactions")["n"] == before
    assert db.query_one("SELECT count(*) AS n FROM fraud_predictions WHERE model_version = 'keep'")["n"] == 1
    command.upgrade(cfg, "head"); command.upgrade(cfg, "head")                   # twice: idempotent
    idx = {r["indexname"] for r in db.query_all("SELECT indexname FROM pg_indexes WHERE tablename IN ('fraud_predictions','transactions')")}
    assert {"ix_fp_txn_time", "ix_fp_processed_at", "ux_fp_idempotency", "ix_tx_actual_class"} <= idx
    assert "uq_fraud_predictions_idempotency" not in idx                            # no duplicate unique index


def test_reconcile_migration_repairs_a_legacy_database(env):
    """Simulates the original project DB: only the five legacy columns, no auth tables, stamped at 0002."""
    from alembic import command
    from alembic.config import Config
    cfg = Config("alembic.ini")
    db.execute("DROP VIEW IF EXISTS latest_predictions")
    for c in ("model_version", "risk_level", "source", "status", "idempotency_key", "enqueued_at", "processed_at",
              "inference_ms", "latency_ms"):
        db.execute(f"ALTER TABLE fraud_predictions DROP COLUMN IF EXISTS {c}")
    db.execute("DROP TABLE IF EXISTS audit_log; DROP TABLE IF EXISTS app_settings")
    db.execute("INSERT INTO fraud_predictions (transaction_id, fraud_probability, predicted_class, model_name, threshold) "
               "VALUES (5, 0.9, 1, 'XGBoost', 0.5)")
    command.stamp(cfg, "0002")                                                      # legacy DB: marked 0002, objects missing
    command.upgrade(cfg, "head")
    row = db.query_one("SELECT model_version, source, status, processed_at FROM latest_predictions WHERE transaction_id = 5")
    assert row["model_version"] == "legacy" and row["source"] == "api" and row["status"] == "completed" and row["processed_at"]
    assert db.query_one("SELECT to_regclass('audit_log') AS t")["t"]


# ---- streaming reliability ----------------------------------------------------------------------------------
@pytest.fixture()
def r(fake_server):
    return fakeredis.FakeStrictRedis(server=fake_server, decode_responses=True)


@pytest.fixture()
def consumer(env, r):
    c = Consumer(r, ModelStore(), S().model_copy(update={"max_retries": 2, "retry_idle_ms": 0, "consumer_name": "c-h"}))
    c.ensure_group()
    return c


def test_database_outage_never_dead_letters_valid_messages(consumer, r, monkeypatch):
    def down(*a, **k): raise psycopg2.OperationalError("db down")
    monkeypatch.setattr(consumer, "process_one", down); monkeypatch.setattr(time, "sleep", lambda s: None)
    r.xadd(S().stream_name, encode_event(fetch_transaction(21)))
    for _ in range(6):                                           # far beyond max_retries=2
        consumer._last_reclaim = 0; consumer.step(block_ms=10)
    assert r.xlen(S().dlq_stream_name) == 0                      # still pending, not lost, not dead-lettered
    assert r.xpending(S().stream_name, S().consumer_group)["pending"] == 1


def test_message_is_processed_once_the_database_returns(consumer, r, monkeypatch):
    orig, state = consumer.process_one, {"down": True}
    def flaky(m, f):
        if state["down"]: raise psycopg2.OperationalError("db down")
        return orig(m, f)
    monkeypatch.setattr(consumer, "process_one", flaky); monkeypatch.setattr(time, "sleep", lambda s: None)
    r.xadd(S().stream_name, encode_event(fetch_transaction(22)))
    consumer.step(block_ms=10); state["down"] = False
    consumer._last_reclaim = 0; consumer.step(block_ms=10)
    assert db.query_one("SELECT count(*) AS n FROM fraud_predictions WHERE transaction_id = 22")["n"] == 1
    assert r.xpending(S().stream_name, S().consumer_group)["pending"] == 0


def test_alert_publish_failure_does_not_fail_a_committed_prediction(consumer, r, monkeypatch):
    import redis
    def boom(*a, **k): raise redis.ConnectionError("pubsub down")
    monkeypatch.setattr(consumer.r, "publish", boom)
    r.xadd(S().stream_name, encode_event(fetch_transaction(23)))
    consumer.step(block_ms=10)
    assert db.query_one("SELECT count(*) AS n FROM fraud_predictions WHERE transaction_id = 23")["n"] == 1
    assert r.xpending(S().stream_name, S().consumer_group)["pending"] == 0 and r.xlen(S().dlq_stream_name) == 0


def test_dlq_replay_requeues_and_consumer_scores_them(consumer, r):
    r.xadd(S().dlq_stream_name, {"data": json.dumps(fetch_transaction(24) | {}, default=str), "error": "x"})
    assert replay(r, S(), dry_run=True) == 1 and r.xlen(S().dlq_stream_name) == 1      # dry run changes nothing
    assert replay(r, S()) == 1 and r.xlen(S().dlq_stream_name) == 0 and r.xlen(S().stream_name) == 1


def test_unresolved_dlq_count_is_one_bounded_query(env, r, client, admin):
    for tid in (31, 32):
        r.xadd(S().dlq_stream_name, {"data": json.dumps({"transaction_id": tid}), "error": "x"})
    r.xadd(S().dlq_stream_name, {"data": "{broken", "error": "x"})
    from api.routers.system import count_unresolved_dlq
    assert count_unresolved_dlq(r, S()) == 3
