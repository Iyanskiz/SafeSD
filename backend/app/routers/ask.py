import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.briefing import templates
from app.briefing.ask import AskAnswer, answer
from app.config import demo_request, get_settings
from app.places import resolve_place
from app.service import collect
from app.sources import current_now

router = APIRouter()

_hits: dict[str, deque] = defaultdict(deque)


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    place_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    label: str | None = Field(None, max_length=40)
    lang: Literal["en", "es"] = "en"
    demo: bool = False


def client_key(request: Request) -> str:
    # behind vercel / a proxy the real address is the first x-forwarded-for entry
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def allow(key: str) -> bool:
    """simple sliding window, in memory. good enough for one demo server"""
    limit = get_settings().ask_per_hour
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def reset_limits() -> None:
    _hits.clear()


@router.post("/ask", response_model=AskAnswer)
async def ask(body: AskRequest, request: Request):
    """answers a question about one place from the current hazard data only, and says where it came from"""
    if not allow(client_key(request)):
        raise HTTPException(429, templates.ASK["rate_limited"][body.lang])
    demo_request.set(body.demo)
    place = resolve_place(body.lat, body.lon, body.place_id, body.label)
    now = current_now()
    hazards, sources = await collect(place, now)
    return await answer(body.question, place, body.lang, hazards, sources, now)
