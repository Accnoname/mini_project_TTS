"""Run a Python module with local endpoints from the ignored Docker env file."""
import os
import runpy
import sys
from urllib.parse import quote
from dotenv import dotenv_values


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m scripts.local scripts.seed_data [arguments]")
    values = dotenv_values(".env.week3")
    user = quote(values.get("MYSQL_USER", "supermarket"), safe="")
    password = quote(values["MYSQL_PASSWORD"], safe="")
    os.environ.update({"SECRET_KEY": values["SECRET_KEY"],
        "DATABASE_URL": f"mysql+pymysql://{user}:{password}@127.0.0.1:{values.get('MYSQL_PORT',13316)}/{values.get('MYSQL_DATABASE','supermarket')}?charset=utf8mb4",
        "REDIS_URL": f"redis://127.0.0.1:{values.get('REDIS_PORT',16389)}/0",
        "MONGO_URL": f"mongodb://127.0.0.1:{values.get('MONGO_PORT',27028)}",
        "MONGO_DATABASE": values.get("MONGO_DATABASE", "supermarket")})
    module = sys.argv[1]
    sys.argv = sys.argv[1:]
    runpy.run_module(module, run_name="__main__")


if __name__ == "__main__":
    main()
