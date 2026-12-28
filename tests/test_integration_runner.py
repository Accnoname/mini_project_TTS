from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import make_url

from scripts import run_integration


def test_runner_encodes_password_and_cleans_up_only_its_database(monkeypatch):
    password = "test-only:@/#?%secret"
    values = {"MYSQL_ROOT_PASSWORD": password, "MYSQL_PORT": "13316", "REDIS_PORT": "16389", "MONGO_PORT": "27028"}
    connection = MagicMock()
    process = MagicMock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(run_integration, "dotenv_values", lambda _: values)
    monkeypatch.setattr(run_integration.pymysql, "connect", lambda **_: connection)
    monkeypatch.setattr(run_integration.subprocess, "run", process)
    with pytest.raises(SystemExit) as result:
        run_integration.main()
    assert result.value.code == 0
    database_url = make_url(process.call_args.kwargs["env"]["TEST_DATABASE_URL"])
    assert database_url.password == password
    assert database_url.database.startswith("week3test_")
    assert database_url.host == "127.0.0.1"
    queries = [args.args[0] for args in connection.cursor.return_value.__enter__.return_value.execute.call_args_list]
    assert queries == [f"CREATE DATABASE `{database_url.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci",
                       f"DROP DATABASE `{database_url.database}`"]
    connection.close.assert_called_once()
