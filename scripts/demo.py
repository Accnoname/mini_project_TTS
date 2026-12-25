"""Interactive HTTP demo; credentials and tokens are never printed."""
import argparse
from getpass import getpass
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", default="admin@example.com")
    parser.add_argument("--base-url", default="http://127.0.0.1:8013")
    args = parser.parse_args()
    def call(method, path, data=None, token=None, expected=200):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = Request(args.base_url + path, data=json.dumps(data).encode() if data is not None else None, headers=headers, method=method)
        try:
            response = urlopen(req, timeout=120)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            print(f"{method:6} {path:35} status={response.status} cache={response.headers.get('X-Cache','-')} server_ms={response.headers.get('X-Response-Ms','-')}")
            if response.status != expected:
                raise SystemExit(f"Expected {expected}: {body.decode()}")
            return json.loads(body) if body else None
    call("GET", "/ready")
    pair = call("POST", "/login", {"email": args.email, "password": getpass("Admin password: ")})
    token = pair["access_token"]
    call("GET", "/users/me", token=token)
    suffix = uuid4().hex[:10]
    category = call("POST", "/categories", {"name": "Mentor demo", "slug": "mentor-" + suffix}, token, 201)
    product = {"sku": "MENTOR-" + suffix, "slug": "mentor-product-" + suffix, "name": "Mentor demo rice", "price": "25000.00", "category_id": category["id"], "stock": 10}
    created = call("POST", "/products", product, token, 201)
    pid = created["id"]
    query = f"/products?category_id={category['id']}"
    call("GET", query)
    call("GET", query)
    call("PATCH", f"/products/{pid}", {"stock": 20}, token)
    call("GET", query)
    call("POST", "/products", product, token, 409)
    call("POST", "/admin/sync", token=token)
    call("DELETE", f"/products/{pid}", token=token, expected=204)
    call("GET", query)
    call("POST", "/admin/sync", token=token)
    rotated = call("POST", "/token/refresh", {"refresh_token": pair["refresh_token"]})
    call("POST", "/token/refresh", {"refresh_token": pair["refresh_token"]}, expected=401)
    call("POST", "/logout", token=rotated["access_token"])
    call("GET", "/users/me", token=rotated["access_token"], expected=401)
    print("Demo complete. Product removed; the named demo category is retained.")


if __name__ == "__main__":
    main()
