from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from tests.conftest import migrate


def test_upgrade_downgrade_schema_and_metadata(engine):
    assert "image_url" in {c["name"] for c in inspect(engine).get_columns("products")}
    migrate(engine, "0001", downgrade=True)
    assert "image_url" not in {c["name"] for c in inspect(engine).get_columns("products")}
    migrate(engine)
    assert "image_url" in {c["name"] for c in inspect(engine).get_columns("products")}
    cfg = Config("alembic.ini")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.check(cfg)
    migrate(engine, "base", downgrade=True)
    assert "products" not in inspect(engine).get_table_names()
    migrate(engine)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version FROM catalog_state WHERE id=1")).scalar_one() == 1
