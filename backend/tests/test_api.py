import asyncio
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import sources
from app.db import get_cache
from app.main import app
from app.places import PRESETS


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_presets(client):
    r = client.get("/places/presets")
    assert r.status_code == 200 and len(r.json()) == 5


@pytest.mark.parametrize("place", [p.id for p in PRESETS])
def test_briefing_demo_every_place(demo, client, place):
    r = client.get("/briefing", params={"place_id": place, "activities": "surf,dog,nonsense"})
    assert r.status_code == 200
    b = r.json()
    assert b["demo_mode"] is True and b["overall"] in {"green", "yellow", "red"} and 1 <= len(b["items"]) <= 5


def test_briefing_by_coords_rounds(demo, client):
    r = client.get("/hazards", params={"lat": 32.579512, "lon": -117.130011})
    place = r.json()["place"]
    assert place["lat"] == 32.58 and place["lon"] == -117.13 and place["id"] == "imperial_beach"


def test_custom_label(demo, client):
    b = client.get("/briefing", params={"lat": 33.04, "lon": -116.87, "label": "Grandma's house"}).json()
    assert b["place_label"] == "Grandma's house"


def test_outside_san_diego(client):
    assert client.get("/briefing", params={"lat": 34.05, "lon": -118.24}).status_code == 422
    assert client.get("/briefing").status_code == 422
    assert client.get("/briefing", params={"place_id": "nope"}).status_code == 404


def test_health(demo, client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["demo_mode"] is True


class DeadClient:
    is_closed = False

    async def request(self, method, url, **kw):
        raise httpx.ConnectError("no internet", request=httpx.Request(method, url))

    async def aclose(self):
        pass


def test_every_source_down_still_works(monkeypatch, client):
    """agencies all down and nothing cached: still a 200, built from saved fixtures, marked stale"""
    monkeypatch.setattr(sources, "client", lambda: DeadClient())
    real_sleep = asyncio.sleep
    monkeypatch.setattr(sources.asyncio, "sleep", lambda s: real_sleep(0))
    r = client.get("/briefing", params={"place_id": "imperial_beach"})
    assert r.status_code == 200
    b = r.json()
    assert b["any_stale"] is True and all(s["is_stale"] for s in b["sources"])
    # old saved data must never turn into "all clear"
    assert b["overall"] != "green" and "DATA_GAP" in [i["advice_code"] for i in b["items"]]
    acts = client.get("/insights", params={"place_id": "imperial_beach"}).json()["activities"]
    assert all(a["verdict"] != "go" and not a["say"].startswith("Go") for a in acts)
    ask = client.post("/ask", json={"question": "Is it safe to swim?", "place_id": "imperial_beach"}).json()
    assert "couldn't get current data" in ask["answer"]
    health = client.get("/health").json()["sources"]
    assert health["county_beach"]["last_error"].startswith("ConnectError")


@pytest.mark.parametrize("lang,words", [("en", "can't confirm"), ("es", "No podemos confirmar")])
def test_no_data_at_all_is_not_all_clear(monkeypatch, client, lang, words):
    """a custom place has no saved fixtures, so with everything down there is nothing at all to go on"""
    monkeypatch.setattr(sources, "client", lambda: DeadClient())
    real_sleep = asyncio.sleep
    monkeypatch.setattr(sources.asyncio, "sleep", lambda s: real_sleep(0))
    b = client.get("/briefing", params={"lat": 32.80, "lon": -116.95, "lang": lang}).json()
    assert b["overall"] == "yellow" and b["any_stale"] is True and words in b["headline"]
    assert [i["advice_code"] for i in b["items"]] == ["DATA_GAP"]
    over = client.get("/overview", params={"lang": lang}).json()
    assert all(p["overall"] != "green" for p in over["places"])


def test_cached_falls_back_to_last_good(monkeypatch):
    async def ok():
        return {"v": 1}

    async def boom():
        raise httpx.ConnectError("down")

    async def run():
        kw = dict(refresh=timedelta(minutes=5), max_age=timedelta(hours=1))
        first = await sources.cached("t", "k", ok, **kw)
        assert first.origin == "live" and not first.is_stale
        # make the cache look 2 hours old, then fail
        get_cache().put("k", {"v": 1}, sources.utcnow() - timedelta(hours=2))
        second = await sources.cached("t", "k", boom, **kw)
        assert second.origin == "cache" and second.is_stale and second.data == {"v": 1}
        with pytest.raises(sources.SourceUnavailable):
            await sources.cached("t", "never-cached", boom, **kw)

    asyncio.run(run())


def test_errors_never_leak_keys():
    e = RuntimeError("GET https://x/?API_KEY=secret123&format=json failed")
    assert "secret123" not in sources.describe(e)


def test_demo_per_request(client):
    # server is live but ?demo=true serves the saved scenario, and the next request is back to normal
    from app.config import is_demo
    b = client.get("/briefing", params={"place_id": "imperial_beach", "demo": "true"}).json()
    assert b["demo_mode"] is True and b["overall"] == "red"
    assert any(i["advice_code"] == "HEAT_ALERT_STAY_COOL" for i in b["items"])
    h = client.get("/hazards", params={"place_id": "ramona", "demo": "true"}).json()
    assert h["hazards"]
    assert is_demo() is False


def test_preview_page(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "/briefing?" in r.text


def test_vercel_defaults(monkeypatch):
    from app.config import Settings
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.delenv("SCHEDULER_ENABLED")
    s = Settings()
    assert s.database_url == "sqlite:////tmp/safesd.db" and s.scheduler_enabled is False


def test_client_rebuilt_on_new_loop():
    # vercel can run each request on a fresh loop
    async def get():
        return sources.client()
    a = asyncio.run(get())
    b = asyncio.run(get())
    assert a is not b
