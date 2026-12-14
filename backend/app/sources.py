"""shared fetch logic for every data source.

order: demo fixture (DEMO_MODE) -> fresh cache -> live fetch -> last good cache -> saved fixture.
a source being down never crashes anything, it just comes back marked stale."""
import asyncio
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

import httpx

from app.config import get_settings, is_demo
from app.db import get_cache

log = logging.getLogger("safesd.sources")

FAIL_COOLDOWN = timedelta(minutes=2)  # don't hammer a source that just failed
FETCH_BUDGET = 10  # seconds for one whole fetch, so a slow agency site can't stall briefings

HEALTH: dict[str, dict] = {}
_last_fail: dict[str, datetime] = {}
_locks: dict[str, asyncio.Lock] = {}
_locks_loop: asyncio.AbstractEventLoop | None = None
_client: httpx.AsyncClient | None = None
_client_loop: asyncio.AbstractEventLoop | None = None


class SourceUnavailable(Exception):
    pass


@dataclass
class SourceResult:
    data: Any
    fetched_at: datetime
    is_stale: bool
    origin: str  # live, cache, fixture, demo
    error: str | None = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def client() -> httpx.AsyncClient:
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    # serverless can hand us a new event loop per request, and a client from an old loop breaks
    if _client is None or _client.is_closed or _client_loop is not loop:
        s = get_settings()
        _client_loop = loop
        _client = httpx.AsyncClient(headers={"User-Agent": s.user_agent}, timeout=s.http_timeout, follow_redirects=True)
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def request(method: str, url: str, *, retries: int = 1, **kwargs) -> httpx.Response:
    delay = 0.5
    for attempt in range(retries + 1):
        try:
            r = await client().request(method, url, **kwargs)
            r.raise_for_status()
            return r
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            retryable = isinstance(e, httpx.TransportError) or e.response.status_code >= 500 or e.response.status_code == 429
            if attempt == retries or not retryable:
                raise
            await asyncio.sleep(delay)
            delay *= 3
    raise RuntimeError("unreachable")


def describe(e: Exception) -> str:
    # never let a url with an api key end up in logs or /health
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code}"
    msg = re.sub(r"(?i)(api_key|key)=[^&\s'\"]+", r"\1=REDACTED", str(e))
    return f"{type(e).__name__}: {msg}"[:300]


def load_fixture(name: str | None, demo: bool = False) -> Any:
    if not name:
        return None
    base = get_settings().fixtures_dir
    for path in ([base / "demo" / name] if demo else []) + [base / name]:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def fixture_captured_at() -> datetime:
    meta = load_fixture("manifest.json") or {}
    return datetime.fromisoformat(meta.get("captured_at", "2026-12-12T00:00:00+00:00").replace("Z", "+00:00"))


def demo_now() -> datetime:
    scenario = load_fixture("scenario.json", demo=True) or {}
    return datetime.fromisoformat(scenario.get("now", "2026-12-11T11:00:00-08:00"))


def current_now() -> datetime:
    """the time the rules should treat as now. demo mode is pinned to the scenario's day"""
    return demo_now() if is_demo() else utcnow()


def _mark(source: str, ok: bool, err: str | None = None) -> None:
    h = HEALTH.setdefault(source, {"last_success": None, "last_error": None, "last_error_at": None})
    if ok:
        h["last_success"] = utcnow().isoformat()
    else:
        h["last_error"] = err
        h["last_error_at"] = utcnow().isoformat()


async def cached(source: str, key: str, fetch: Callable[[], Awaitable[Any]], *, refresh: timedelta,
                 max_age: timedelta, fixture: str | None = None) -> SourceResult:
    if is_demo():
        data = load_fixture(fixture, demo=True)
        if data is None:
            raise SourceUnavailable(f"{source}: no demo fixture {fixture}")
        return SourceResult(data, demo_now(), False, "demo")

    cache = get_cache()
    global _locks_loop
    if _locks_loop is not asyncio.get_running_loop():  # locks from an old loop can't be reused
        _locks.clear()
        _locks_loop = asyncio.get_running_loop()
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        now = utcnow()
        hit = cache.get(key)
        if hit and now - hit[1] < refresh:
            return SourceResult(hit[0], hit[1], False, "cache")

        last_fail = _last_fail.get(key)
        if last_fail and now - last_fail < FAIL_COOLDOWN:
            err = "failed recently, using fallback"
        else:
            try:
                data = await asyncio.wait_for(fetch(), FETCH_BUDGET)
                cache.put(key, data, now)
                _last_fail.pop(key, None)
                _mark(source, ok=True)
                return SourceResult(data, now, False, "live")
            except Exception as e:  # any failure falls through to the fallbacks
                err = describe(e)
                _last_fail[key] = now
                _mark(source, ok=False, err=err)
                log.warning("%s fetch failed (%s): %s", source, key, err)

        if hit:
            return SourceResult(hit[0], hit[1], now - hit[1] > max_age, "cache", err)
        data = load_fixture(fixture)
        if data is not None:
            return SourceResult(data, fixture_captured_at(), True, "fixture", err)
        raise SourceUnavailable(f"{source}: {err}")


def reset_state() -> None:
    HEALTH.clear()
    _last_fail.clear()
    _locks.clear()
