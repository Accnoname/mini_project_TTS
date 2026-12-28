import pytest
from sqlalchemy.exc import OperationalError

from database import get_session
from main import app


@pytest.mark.parametrize("method,path,status", [("get", "/missing-page", 404), ("post", "/ping", 405)])
def test_framework_errors_use_api_error_envelope(client, method, path, status):
    response = getattr(client, method)(path)
    assert response.status_code == status
    assert response.json()["error"]["status_code"] == status
    if status == 405:
        assert "GET" in response.headers["allow"]


def test_database_outage_returns_503_without_query_or_credentials(client):
    def unavailable():
        raise OperationalError("SELECT private_field", {"password": "private-test-value"}, RuntimeError("connection unavailable"))

    app.dependency_overrides[get_session] = unavailable
    try:
        response = client.get("/products")
    finally:
        app.dependency_overrides.pop(get_session, None)
    assert response.status_code == 503
    assert response.json() == {"error": {"status_code": 503, "detail": "Database is unavailable"}}
    assert "private_field" not in response.text
    assert "private-test-value" not in response.text
