import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db, sources  # noqa: E402
from app.briefing import llm  # noqa: E402
from app.routers import ask as ask_router  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    # tests never read the real .env and never touch the real db
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for k in ("AIRNOW_API_KEY", "KING_TIDE_FT", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    db.reset_cache()
    sources.reset_state()
    llm.reset_state()
    ask_router.reset_limits()
    yield
    get_settings.cache_clear()
    db.reset_cache()
    sources.reset_state()
    llm.reset_state()
    ask_router.reset_limits()


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))
