import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND / "tests" / "fixtures"
load_dotenv(BACKEND / ".env")

# nws wants a user agent with a way to reach us, the repo url works for that
USER_AGENT = os.getenv("USER_AGENT", "SafeSD/0.1 (github.com/Iyanskiz/SafeSD)")

# demo places from the handoff doc, coords checked against the nws points api
PLACES = {
    # handoff had -117.1336 but nws puts that in the ocean (marine zone, no county), so moved a bit inland
    "imperial_beach": {"label": "Imperial Beach", "lat": 32.5795, "lon": -117.1300, "tide_station": "9410170", "coastal": True},
    "la_jolla_shores": {"label": "La Jolla Shores", "lat": 32.8577, "lon": -117.2570, "tide_station": "9410230", "coastal": True},
    "mission_beach": {"label": "Mission Beach", "lat": 32.7707, "lon": -117.2522, "tide_station": "9410230", "coastal": True},
    "rancho_bernardo": {"label": "Rancho Bernardo", "lat": 33.0195, "lon": -117.0759, "tide_station": "9410230", "coastal": False},
    "ramona": {"label": "Ramona", "lat": 33.0420, "lon": -116.8681, "tide_station": "9410230", "coastal": False},
}


def client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=15, follow_redirects=True)


def save(name: str, data) -> Path:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    path = FIXTURES / name
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  saved {path.relative_to(BACKEND)}")
    # the app shows this as the "last updated" time when it falls back to fixtures
    (FIXTURES / "manifest.json").write_text(
        json.dumps({"captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=2) + "\n", encoding="utf-8")
    return path


def fail(msg: str):
    print(f"  FAILED: {msg}", file=sys.stderr)
