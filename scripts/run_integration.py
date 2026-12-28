"""Run the same acceptance suite with real isolated MySQL/Redis/MongoDB."""
import os
import subprocess
import sys
from uuid import uuid4
from urllib.parse import quote
from dotenv import dotenv_values
import pymysql


def main():
    values = dotenv_values(".env.week3")
    name = "week3test_" + uuid4().hex
    # Name is generated here, never accepted as arbitrary SQL input.
    connection = pymysql.connect(host="127.0.0.1", port=int(values.get("MYSQL_PORT", 13316)), user="root",
                                 password=values["MYSQL_ROOT_PASSWORD"], autocommit=True)
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    try:
        env = {**os.environ,
               "TEST_DATABASE_URL": f"mysql+pymysql://root:{quote(values['MYSQL_ROOT_PASSWORD'], safe='')}@127.0.0.1:{values.get('MYSQL_PORT',13316)}/{name}?charset=utf8mb4",
               "TEST_REDIS_URL": f"redis://127.0.0.1:{values.get('REDIS_PORT',16389)}/15",
               "TEST_MONGO_URL": f"mongodb://127.0.0.1:{values.get('MONGO_PORT',27028)}"}
        result = subprocess.run([sys.executable, "-m", "pytest", "-q", *sys.argv[1:]], env=env)
    finally:
        # Remove only the disposable database created by this invocation.
        with connection.cursor() as cursor:
            cursor.execute(f"DROP DATABASE `{name}`")
        connection.close()
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
