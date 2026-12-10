# SENTINEL - Audit report (December 2026)

Method: every file supplied was read; behaviour was verified by running it. "Verified" below means executed, not inferred.
Environment: Python 3.12, **real PostgreSQL** (pgserver), fakeredis (tests) / TCP Redis stand-in (end-to-end), real `creditcard.csv`.

## Verification summary
| Check | Result |
|---|---|
| Test-suite | **81 passed**, 88 % line coverage of `api/ core/ streaming/` |
| Fresh `alembic upgrade head` -> `0003` | passed; idempotent when run twice |
| Legacy DB (stamped 0002, columns/tables missing) repaired by `0003` | passed (test) |
| Downgrade keeps all data | passed (test) |
| `load_data.py` on the real CSV | 284,807 rows / 492 fraud in ~13 s |
| End-to-end: producer -> Redis Stream -> consumer -> model -> PostgreSQL -> WebSocket | passed over real sockets; 0 duplicate predictions; 8/8 components `operational` |
| `docker compose up` | **NOT executed** (no Docker here). YAML parses; Dockerfile/compose reviewed line by line. |
| Browser rendering of the dashboard | **NOT executed** (no browser here). JS syntax-checked; API contracts and WebSocket flow verified over HTTP/WS. |
| Your trained model (`models/`, `ml/train.py`) | **NOT audited** - not in the uploads. |

## Critical defects found and fixed
1. **`api/main.py` was a regression.** `register_exception_handlers`, `setup_logging`, CORS, request-id and latency middleware existed but were never wired in; no admin seeding existed anywhere (fresh install = nobody can log in); tests target `create_app()` which did not exist. Rebuilt as a factory: handlers, request-id, security headers + CSP, CORS allow-list, latency metrics, admin seeding, reconnecting Redis->WebSocket relay, tolerant of Redis being down at boot.
2. **Live Monitoring could never connect.** The frontend sent the JWT as `?token=`; the backend only accepts single-use `?ticket=` (the frontend never requested one). Frontend now fetches a ticket per connection; backend consumes it atomically (`GETDEL`); JWT-in-URL rejected.
3. **Migration `0002.downgrade()` ran `DROP TABLE transactions`** (data loss). It also skipped existing databases entirely, so they never received indexes, CHECKs, the view or auth tables (hence the hand-written `create_missing_auth_tables.sql`). New `0003` reconciles any state idempotently; downgrades are non-destructive; duplicate unique index removed; legacy rows back-filled (`model_version='legacy'`, original timestamps kept).
4. **Docker could not work from a clean clone:** `trainer` passed `EXTRAS=ml` but the Dockerfile had no such arg and no `ml/`; `loader` ran `load_data.py`, which was never copied into the image; Redis used an `external` volume with a machine-specific name; port story was 10000 / 8000 / 8001. Fixed; API healthcheck added; log rotation added.
5. **`.env` + 8 backups with live cloud credentials** shipped in the archive -> **rotate them** (see `CLEANUP.md`).

## Other fixes
* DLQ health check read the *whole* DLQ and ran one SQL query per message on every poll -> one bounded query.
* Database/Redis outage burned the retry budget and dead-lettered valid messages after ~2.5 min -> infrastructure errors no longer count; alert publishing is best-effort after the durable commit; producer backs off when Redis restarts.
* New `streaming/replay_dlq.py` (failure recovery).
* `/transactions/{id}` with an out-of-range integer raised a database error -> 422. `ModelNotAvailable` is now a clean 503 instead of 500.
* `/predict` audited every call as anonymous -> records the authenticated user. `/stream/status` opened a new Redis client per request.
* `ttl_cache` never evicted (memory growth with varying date ranges) -> bounded.
* Settings: `LEGACY_ENDPOINTS_PUBLIC=true` is refused in production; `JWT_ALGORITHM` restricted to HS256/384/512; Redis username and IPv4-forcing are configurable; dead validator removed; `.dockerignore` had two lines merged by a missing newline.
* Frontend: audit-log "Time" column always blank (`ts` vs `created_at`); Overview lacked **average transaction amount** (spec) - added; duplicate KPI request per refresh removed; faint text colour raised from 4.14:1 to 5.68:1 contrast (WCAG AA needs 4.5:1).

## Machine learning
Not auditable here (artifacts missing). Independent check that `core/features.py` is sound on the real data, using a chronological 65/15/20 split (no leakage), de-duplicated, threshold chosen on validation only - **a reference run, not your registered model**:

| | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| threshold 0.50 | 0.848 | 0.757 | 0.800 | 0.982 | 0.797 |
| threshold 0.90 (val-tuned) | 0.917 | 0.743 | 0.821 | | |

Fraud is 0.167 % of transactions (1 : 599) and the test split holds only **74 frauds**, so these figures are noisy. "Always predict legitimate" scores **99.87 % accuracy** - which is why accuracy is meaningless here. Precision = of the alerts raised, how many were real (analyst workload, customer friction); recall = of real fraud, how much was caught (money lost). They trade off through the threshold; PR-AUC is the honest summary because it ignores the huge true-negative count. Compare with your own `models/versions/v1/metrics.json`.

## Remaining limitations / recommendations
* Per-process JWT in `sessionStorage`, no refresh/revocation; in-process latency stats are per worker; all stream services receive `JWT_SECRET` (config validation is shared).
* Stream trimming (`STREAM_MAXLEN`) can drop *unconsumed* messages if consumers lag beyond it - monitor lag.
* Replay producer is a demo source, not UPI data.
* Use PostgreSQL partitioning / rollups beyond tens of millions of predictions.
