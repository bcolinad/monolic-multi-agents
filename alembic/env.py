"""Alembic environment configuration.

Note: This project primarily uses DynamoDB (NoSQL) via LangGraph checkpointers,
so Alembic is configured as a lightweight migration runner for any supplementary
relational schema needs. For DynamoDB table creation, see
docker/scripts/localstack-init/01-create-tables.sh.
"""

from logging.config import fileConfig

from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=None,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=None,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
