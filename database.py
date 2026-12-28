from typing import Annotated
from fastapi import Depends
from sqlalchemy import event
from sqlmodel import Session, create_engine
from config import DATABASE_URL
import models  # noqa: F401 -- register all ORM tables for Alembic


def make_engine(url: str):
    options = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    else:
        options.update(pool_size=10, max_overflow=10, pool_recycle=1800, isolation_level="REPEATABLE READ")
    db_engine = create_engine(url, **options)
    if url.startswith("sqlite"):
        @event.listens_for(db_engine, "connect")
        def foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    return db_engine


engine = make_engine(DATABASE_URL)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
