import os
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("America/Los_Angeles")


def on_vercel() -> bool:
    # serverless: only /tmp is writable and nothing runs between requests
    return bool(os.environ.get("VERCEL"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore", env_ignore_empty=True)

    app_name: str = "SafeSD"
    user_agent: str = "SafeSD/0.1 (github.com/Iyanskiz/SafeSD)"
    airnow_api_key: str = ""
    database_url: str = Field(default_factory=lambda: "sqlite:////tmp/safesd.db" if on_vercel() else "sqlite:///./safesd.db")
    king_tide_ft: float | None = None  # overrides the per station numbers when set
    demo_mode: bool = False
    scheduler_enabled: bool = Field(default_factory=lambda: not on_vercel())
    http_timeout: float = 5.0
    fixtures_dir: Path = BACKEND_DIR / "tests" / "fixtures"

    @property
    def sqlite_path(self) -> str:
        path = self.database_url.removeprefix("sqlite:///")
        if path == ":memory:" or Path(path).is_absolute():
            return path
        return str(BACKEND_DIR / path)


@lru_cache
def get_settings() -> Settings:
    return Settings()


# lets one request ask for the demo scenario (?demo=true) without the whole server being in demo mode
demo_request: ContextVar[bool] = ContextVar("demo_request", default=False)


def is_demo() -> bool:
    return get_settings().demo_mode or demo_request.get()
