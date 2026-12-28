"""Sequential HTTP benchmark against temporary Uvicorn processes and real services."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from sqlalchemy import func, text
from sqlmodel import Session, select
from database import engine
from models.catalog import CatalogState, Product
from models.user_models import utcnow
from services import redis_store


def stats(values):
    ordered = sorted(values)
    return {"mean": round(statistics.mean(values), 3), "p50": round(statistics.median(values), 3),
            "p95": round(ordered[math.ceil(len(values) * .95) - 1], 3), "min": round(min(values), 3)}


def cache_key(args):
    with Session(engine) as db:
        version = db.exec(select(CatalogState.version).where(CatalogState.id == 1)).one()
    digest = hashlib.sha256(json.dumps(args, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return f"products:v{version}:{digest}"


def run_mode(mode, count, args, directory):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "PRODUCT_CACHE_ENABLED": "false" if mode == "no_cache" else "true"}
    logfile = directory / f"api-{mode}.log"
    with logfile.open("w", encoding="utf-8") as log:
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                                   env=env, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(300):
                if process.poll() is not None:
                    raise RuntimeError(f"Benchmark API failed to start; inspect {logfile}")
                try:
                    with urlopen(base + "/ping", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Benchmark API startup timed out")
            url = base + "/products?" + urlencode({k:v for k,v in args.items() if v is not None})
            key = cache_key(args)
            def request():
                start = time.perf_counter()
                with urlopen(url, timeout=20) as response:
                    body = json.loads(response.read())
                    return ((time.perf_counter() - start) * 1000, float(response.headers["X-Response-Ms"]),
                            float(response.headers["X-Query-Ms"]), response.headers["X-Cache"], body["total"])
            for _ in range(5):
                request()
            samples = []
            expected = {"no_cache": "BYPASS", "miss": "MISS", "hit": "HIT"}[mode]
            for _ in range(count):
                if mode == "miss":
                    redis_store.client.delete(key)  # deletion is outside the measured request
                sample = request()
                if sample[3] != expected:
                    raise RuntimeError(f"Expected {expected}, observed {sample[3]}; benchmark aborted")
                samples.append(sample)
            return {"requests": count, "cache": expected, "matched_products": samples[0][4],
                    "http_ms": stats([s[0] for s in samples]), "server_ms": stats([s[1] for s in samples]),
                    "query_ms": stats([s[2] for s in samples]), "samples": samples}
        finally:
            process.terminate()
            process.wait(timeout=10)


def explain_and_measure(category_id, count):
    if engine.dialect.name != "mysql":
        return {"skipped": "MySQL required for EXPLAIN / IGNORE INDEX / slow query log"}
    projection = "id, sku, name, price, category_id, stock, status"
    suffix = " WHERE category_id=:category AND status='active' ORDER BY id LIMIT 20"
    results = {}
    with engine.connect() as connection:
        for label, hint in (("before", " IGNORE INDEX (ix_products_category_status_id, ix_products_status_id)"), ("after", "")):
            query = f"SELECT {projection} FROM products{hint}{suffix}"
            plan = connection.execute(text("EXPLAIN " + query), {"category": category_id}).mappings().all()
            timings = []
            for _ in range(count):
                started = time.perf_counter()
                connection.execute(text(query), {"category": category_id}).all()
                timings.append((time.perf_counter() - started) * 1000)
            results[label] = {"sql": query, "plan": [dict(p) for p in plan], "query_roundtrip_ms": stats(timings)}
        results["slow_query_settings"] = [list(r) for r in connection.execute(text("SHOW VARIABLES WHERE Variable_name IN ('slow_query_log','long_query_time','slow_query_log_file')"))]
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--output", type=Path, default=Path("artifacts/week3-benchmark"))
    args = parser.parse_args()
    if not 1 <= args.requests <= 10000:
        parser.error("--requests must be between 1 and 10000")
    args.output.mkdir(parents=True, exist_ok=True)
    with Session(engine) as db:
        total = db.exec(select(func.count()).select_from(Product)).one()
        category_id = db.exec(select(Product.category_id).order_by(Product.id).limit(1)).first()
    if not total:
        parser.error("Seed products before benchmarking")
    params = dict(page=1, size=20, category_id=category_id, search=None, status="active")
    report = {"started_at": utcnow().isoformat(), "python": platform.python_version(), "platform": platform.platform(),
              "database": engine.dialect.name, "total_products": total, "concurrency": 1, "warmup_per_mode": 5,
              "transport": "HTTP/1.1 loopback via urllib (new connection per request)", "parameters": params,
              "conditions": "same data, sequential modes; DB buffer pool warm; SQL includes count + projection + validation; HIT still reads SQL namespace"}
    report["modes"] = {mode: run_mode(mode, args.requests, params, args.output) for mode in ("no_cache", "miss", "hit")}
    report["index_comparison"] = explain_and_measure(category_id, args.requests)
    report["finished_at"] = utcnow().isoformat()
    path = args.output / "results.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"results": str(path), "modes": {name:{k:v for k,v in value.items() if k != "samples"} for name,value in report["modes"].items()}}, indent=2))


if __name__ == "__main__":
    main()
