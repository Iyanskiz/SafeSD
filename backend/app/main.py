import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import ask, briefing, hazards, health, insights, places, watch
from app.sources import close_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    sched = None
    if s.scheduler_enabled and not s.demo_mode:
        from app.scheduler import make_scheduler
        sched = make_scheduler()
        sched.start()
    if s.demo_mode:
        logging.getLogger("safesd").warning("DEMO_MODE is on, serving saved fixtures only")
    yield
    if sched:
        sched.shutdown(wait=False)
    await close_client()


app = FastAPI(title="SafeSD", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])

# let vercel's edge cache answer repeat requests for a short while, so most visits never wait on the
# agency sites. the data itself refreshes every few minutes, and every answer carries its fetch time
CDN_CACHE = {
    "/briefing": 120, "/hazards": 120, "/insights": 120, "/watch": 180, "/overview": 180,
    "/health": 60, "/places/presets": 3600, "/": 300,
}


@app.middleware("http")
async def edge_cache(request: Request, call_next):
    response = await call_next(request)
    ttl = CDN_CACHE.get(request.url.path)
    if ttl and request.method == "GET" and response.status_code == 200 and "cache-control" not in response.headers:
        response.headers["Cache-Control"] = f"public, max-age=0, s-maxage={ttl}, stale-while-revalidate={ttl * 5}"
    return response
for r in (ask.router, briefing.router, hazards.router, insights.router, places.router, health.router, watch.router):
    app.include_router(r)

PREVIEW = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
async def preview():
    # the website: one static page that calls the same api as the phone app
    return FileResponse(PREVIEW)
