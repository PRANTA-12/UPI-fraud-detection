
"""Alembic migration environment for SENTINEL."""

import socket
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

from core.config import get_settings

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
database_url = make_url(settings.dsn).set(
    drivername="postgresql+psycopg2"
).render_as_string(hide_password=False)

config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%")
)

target_metadata = None


def run_migrations_offline() -> None:
    """Run migrations without a database connection."""

    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using an IPv4 database connection."""

    parsed_url = make_url(database_url)
    hostname = parsed_url.host
    port = parsed_url.port or 5432

    addresses = socket.getaddrinfo(
        hostname,
        port,
        family=socket.AF_INET,
        type=socket.SOCK_STREAM,
    )

    if not addresses:
        raise RuntimeError("Could not resolve database IPv4 address")

    ipv4_address = addresses[0][4][0]

    connectable = create_engine(
        database_url,
        connect_args={
            "hostaddr": ipv4_address,
            "connect_timeout": 15,
        },
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
