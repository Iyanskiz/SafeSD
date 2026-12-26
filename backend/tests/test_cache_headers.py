import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_get_answers_are_edge_cacheable(client):
    r = client.get("/places/presets")
    assert r.status_code == 200
    assert "s-maxage=3600" in r.headers["cache-control"]


def test_ask_is_never_cached(client):
    r = client.post("/ask", json={"question": "Is it hot?", "place_id": "ramona", "demo": True})
    assert "s-maxage" not in r.headers.get("cache-control", "")
