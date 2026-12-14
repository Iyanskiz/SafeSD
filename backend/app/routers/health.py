from fastapi import APIRouter

from app.briefing.llm import LLM_STATUS, llm_enabled
from app.config import get_settings
from app.sources import HEALTH, utcnow

router = APIRouter()


@router.get("/health")
async def health():
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "demo_mode": s.demo_mode, "time": utcnow().isoformat(),
            "airnow_key_set": bool(s.airnow_api_key),
            "llm": {"enabled": llm_enabled(), "provider": s.llm_provider, "model": s.llm_model, **LLM_STATUS},
            "sources": HEALTH}
