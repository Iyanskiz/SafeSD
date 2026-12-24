"""api contract. mobile builds against these + tests/fixtures/briefing_example.json,
so talk to the team before changing field names."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

HazardType = Literal["heat", "flood", "fire_weather", "fire", "earthquake", "tsunami", "surf", "rip_current",
                     "beach_hazard", "wind", "air_quality", "tide", "water_quality", "other"]
Severity = Literal["info", "low", "moderate", "high", "extreme"]
Activity = Literal["beach", "surf", "dog", "exercise", "kids", "sensitive"]

SEVERITY_ORDER: list[str] = ["info", "low", "moderate", "high", "extreme"]


class Hazard(BaseModel):
    id: str  # stable hash of source + source_id
    type: HazardType
    severity: Severity  # set by the rules engine, never by the llm
    title: str
    summary: str
    area: str
    geometry: dict | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    value: float | None = None  # e.g. aqi 132, tide 6.9
    unit: str | None = None
    source: str  # "NWS", "AirNow", "NOAA CO-OPS", "SD County DEH", "data.ca.gov"
    source_url: str
    fetched_at: datetime
    is_stale: bool = False
    is_official_alert: bool = False
    # what produced it: nws_alert, forecast_temp, aqi, king_tide, low_tide, tide_summary,
    # beach_closure, beach_advisory, beach_warning, beach_clear. the rules engine uses this to pick advice
    kind: str | None = None
    details: dict = {}  # extra structured stuff like beach site names


class Place(BaseModel):
    id: str
    label: str
    lat: float  # rounded to 2 decimals server side (~1 km)
    lon: float
    tide_station: str
    coastal: bool = False


class Profile(BaseModel):
    language: Literal["en", "es"] = "en"
    activities: list[Activity] = []


class BriefingItem(BaseModel):
    hazard_id: str
    type: HazardType
    severity: Severity
    advice_code: str  # e.g. "AQI_SENSITIVE_LIMIT_OUTDOOR"
    text: str  # final line, from template or llm
    text_source: Literal["template", "ai"] = "template"  # "ai" only ever on info/low/moderate lines


class SourceRef(BaseModel):
    name: str
    url: str
    fetched_at: datetime
    is_stale: bool = False


class Briefing(BaseModel):
    place_label: str
    overall: Literal["green", "yellow", "red"]
    headline: str
    items: list[BriefingItem] = Field(max_length=5)  # sorted worst first
    sources: list[SourceRef]
    generated_at: datetime
    language: Literal["en", "es"]
    any_stale: bool
    demo_mode: bool = False  # app shows a "Demo data" tag when true
    ai_written: bool = False  # some lines were reworded by the llm (high/extreme never are)
    disclaimer: str
