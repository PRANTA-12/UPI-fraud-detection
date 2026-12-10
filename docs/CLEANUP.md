# Project Cleanup and Repository Hygiene
## Files excluded from Git
The following files and directories are kept locally but must not be committed:
| Item | Reason |
|---|---|
| `.env` and local environment backups | May contain credentials and secrets. |
| `.venv/`, `venv/` | Local Python environments. |
| `creditcard.csv` | Large dataset; download separately when needed. |
| `db-backups/`, `redis-backups/` | Local database and Redis backups. |
| `*.dump`, `*.tar.gz`, `*.rdb`, `*.aof` | Backup and generated data files. |
| `audit_*` files | Local audit exports, not application source code. |
| `*.pkl` | Legacy model artifacts; current model loading uses versioned JSON artifacts. |
| `__pycache__/`, `.pytest_cache/` | Generated Python and test cache files. |
These exclusions do not mean the local files have been deleted.
## Files removed or reorganized
- Removed obsolete candidate and backup copies of application files.
- Removed obsolete migration backup files.
- Removed legacy pickle model files from Git tracking while preserving local copies.
- Removed the obsolete `sentinel_schema.sql` file, which was not a valid SQL schema.
- Removed the obsolete `import_to_neon.py` utility.
- Reorganized database diagnostic scripts under `scripts/diagnostics/`.
- Removed accidental command-output files.
## Files intentionally retained
- `create_tables.py`: compatibility wrapper for Alembic migrations.
- `test_db.py`: database connectivity and sanity-check utility.
- `docker-compose.existing-data.yml`: optional configuration for reusing an existing PostgreSQL volume.
- `scripts/create_user.py`: user-management utility.
- `scripts/generate_env.py`: local environment-file generator.
- `streaming/replay_dlq.py`: dead-letter queue recovery utility.
- `ml/train.py`: model training utility.
- `ml/import_legacy.py`: legacy model conversion utility.
## Database and Redis safety
Do not delete local database backups or reset PostgreSQL/Redis volumes as part of repository cleanup.
Database schema changes are managed through Alembic migrations.
## Dataset and model limitations
This project is a UPI-style fraud detection prototype evaluated using an anonymized public credit-card fraud dataset. It is not trained or validated on actual bank UPI transaction data and is not a production banking system.
## Security
Keep `.env` out of Git. Rotate any cloud database credentials, Redis credentials, and JWT signing secrets that may have been exposed in previously shared files.
