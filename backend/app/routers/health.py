from fastapi import APIRouter

from app.briefing.llm import LLM_STATUS, get_provider
from app.config import get_settings
from app.sources import HEALTH, utcnow

router = APIRouter()


def _llm() -> dict:
    p = get_provider()
    return {"enabled": p is not None, "provider": p.name if p else None, "model": p.model if p else None, **LLM_STATUS}


@router.get("/health")
async def health():
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "demo_mode": s.demo_mode, "time": utcnow().isoformat(),
            "airnow_key_set": bool(s.airnow_api_key),
            "llm": _llm(),
            "sources": HEALTH}
