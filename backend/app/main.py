import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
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
for r in (ask.router, briefing.router, hazards.router, insights.router, places.router, health.router, watch.router):
    app.include_router(r)

PREVIEW = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
async def preview():
    # quick web preview of the briefing until the mobile app is ready
    return FileResponse(PREVIEW)
