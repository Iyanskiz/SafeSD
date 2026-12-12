from fastapi import APIRouter

from app.config import get_settings
from app.sources import HEALTH, utcnow

router = APIRouter()


@router.get("/health")
async def health():
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "demo_mode": s.demo_mode, "time": utcnow().isoformat(),
            "airnow_key_set": bool(s.airnow_api_key), "sources": HEALTH}
