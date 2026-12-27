import asyncio
import logging
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.briefing import templates
from app.briefing.ask import AskAnswer, answer, is_comparison, is_emergency, wants_other_places
from app.briefing.builder import build_briefing
from app.adapters import watch as watch_list
from app.briefing.llm import get_provider
from app.config import demo_request, get_settings
from app.models import Place, Profile
from app.places import PRESETS, preset_named_in, resolve_place
from app.service import collect
from app.sources import current_now

log = logging.getLogger("safesd.ask")
router = APIRouter()
OTHERS_TIMEOUT = 4  # comparing places is a bonus, never hold the answer up for it

_hits: dict[str, deque] = defaultdict(deque)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=2000)


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # a question of only spaces is refused
    question: str = Field(min_length=2, max_length=300)
    place_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    label: str | None = Field(None, max_length=40)
    lang: Literal["en", "es"] = "en"
    demo: bool = False
    history: list[Turn] = Field(default=[], max_length=12)  # earlier turns, sent by the client. never stored


def client_key(request: Request) -> str:
    # vercel sets x-real-ip itself, so a client can't fake it; x-forwarded-for is the fallback behind other proxies
    real = request.headers.get("x-real-ip", "").strip()
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return real or fwd or (request.client.host if request.client else "unknown")


def allow(key: str) -> bool:
    """simple sliding window, in memory. good enough for one demo server"""
    limit = get_settings().ask_per_hour
    now = time.monotonic()
    if len(_hits) > 5000:  # forget addresses with no question in the last hour, so memory stays small
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
            del _hits[k]
    q = _hits[key]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def reset_limits() -> None:
    _hits.clear()


async def other_places(here: Place, lang: str, now) -> list[dict]:
    """how the preset places compare, so "which beach is better?" has an answer"""
    async def one(p: Place) -> dict:
        hz, src = await collect(p, now)
        b = build_briefing(p, Profile(language=lang), hz, src, now)
        high = next((h.value for h in hz if h.kind == "forecast_temp"), None)
        return {"place": p.label, "coastal": p.coastal, "level": b.overall, "headline": b.headline, "high_f": high,
                "confirmed": all(i.advice_code != "DATA_GAP" for i in b.items)}
    try:
        got = await asyncio.wait_for(asyncio.gather(*(one(p) for p in PRESETS if p.id != here.id), return_exceptions=True),
                                     OTHERS_TIMEOUT)
        return [o for o in got if isinstance(o, dict)]
    except asyncio.TimeoutError:
        log.warning("ask: comparing places took too long, answering without it")
        return []


@router.post("/ask", response_model=AskAnswer)
async def ask(body: AskRequest, request: Request):
    """answers a question about one place from the current hazard data only, and says where it came from"""
    if not allow(client_key(request)):
        raise HTTPException(429, templates.ASK["rate_limited"][body.lang])
    demo_request.set(body.demo)
    place = resolve_place(body.lat, body.lon, body.place_id, body.label)
    named = preset_named_in(body.question)
    compare = None
    if named and named.id != place.id:
        if is_comparison(body.question):  # "hotter here than in Ramona?": stay here and compare with it
            compare = named.label
        else:  # they asked about another place by name: answer for that one
            place = named
    now = current_now()
    hazards, sources = await collect(place, now)
    others, cards = [], []
    if not is_emergency(body.question):
        jobs = [watch_cards(place, body.lang, now)]
        if get_provider() or compare or wants_other_places(body.question):
            jobs.append(other_places(place, body.lang, now))
        got = await asyncio.gather(*jobs)
        cards = got[0]
        others = got[1] if len(got) > 1 else []
    return await answer(body.question, place, body.lang, hazards, sources, now,
                        [t.model_dump() for t in body.history], others, cards, compare)


async def watch_cards(place: Place, lang: str, now) -> list[dict]:
    """fires, quakes, surf, uv, border waits and the rest, so ask sd can answer about them too"""
    try:
        w = await asyncio.wait_for(watch_list.build_watch(place, lang, now), OTHERS_TIMEOUT)
        return [c.model_dump(mode="json") for c in w.cards]
    except Exception as e:  # a bonus, never hold the answer up for it
        log.warning("ask: watch list unavailable: %s", e)
        return []
