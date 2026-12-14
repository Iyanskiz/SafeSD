import hashlib
from datetime import timedelta

from app.models import SourceRef
from app.sources import SourceResult


def make_id(source: str, source_id: str) -> str:
    return f"{source}-{hashlib.sha1(f'{source}:{source_id}'.encode()).hexdigest()[:12]}"


def trim(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def source_ref(name: str, url: str, res: SourceResult) -> SourceRef:
    return SourceRef(name=name, url=url, fetched_at=res.fetched_at, is_stale=res.is_stale)


# how often to refetch, and when to call cached data stale
FRESH = {
    "nws_points": (timedelta(days=30), timedelta(days=90)),
    "nws_alerts": (timedelta(minutes=4), timedelta(minutes=30)),
    "nws_forecast": (timedelta(minutes=50), timedelta(hours=6)),
    "air": (timedelta(minutes=50), timedelta(hours=3)),
    "tides": (timedelta(hours=12), timedelta(days=3)),
    "beach": (timedelta(minutes=170), timedelta(hours=24)),
}
