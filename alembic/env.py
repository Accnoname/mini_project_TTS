from alembic import context
from sqlalchemy import create_engine, pool
from sqlmodel import SQLModel
from config import DATABASE_URL
import models  # noqa: F401

config = context.config
target_metadata = SQLModel.metadata


def configure(connection=None):
    options = dict(target_metadata=target_metadata, compare_type=True, render_as_batch=True)
    if connection is None:
        context.configure(url=DATABASE_URL, literal_binds=True, dialect_opts={"paramstyle": "named"}, **options)
    else:
        context.configure(connection=connection, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    configure()
elif config.attributes.get("connection") is not None:
    configure(config.attributes["connection"])
else:
    engine = create_engine(DATABASE_URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        configure(connection)
