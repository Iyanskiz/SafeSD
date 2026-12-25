import asyncio
import json

import pytest

from app.briefing.builder import build_briefing
from app.briefing.templates import AQI_CATEGORY, TEMPLATES
from app.models import Briefing, Hazard, Profile
from app.places import PRESETS_BY_ID
from app.service import collect
from app.sources import current_now
from conftest import FIXTURES, load


def test_example_matches_contract():
    Briefing.model_validate(load("briefing_example.json"))


def test_every_template_has_both_languages_and_same_fields():
    import string
    for code, t in TEMPLATES.items():
        assert set(t) == {"en", "es"}, code
        fields = [{f for _, f, _, _ in string.Formatter().parse(t[lang]) if f} for lang in ("en", "es")]
        assert fields[0] == fields[1], code
    for cat in AQI_CATEGORY.values():
        assert set(cat) == {"en", "es"}


def brief(place_id, lang="en", activities=()):
    place = PRESETS_BY_ID[place_id]
    now = current_now()
    hz, src = asyncio.run(collect(place, now))
    return build_briefing(place, Profile(language=lang, activities=list(activities)), hz, src, now)


def test_demo_bad_day_imperial_beach(demo):
    b = brief("imperial_beach")
    assert b.overall == "red" and b.demo_mode
    codes = [i.advice_code for i in b.items]
    assert codes[:2] == ["HEAT_ALERT_STAY_COOL", "BEACH_CLOSED_NO_SWIM"]
    assert "AQI_SENSITIVE_LIMIT_OUTDOOR" in codes
    assert "HEAT_AVOID_MIDDAY" not in codes  # official heat alert replaces our own heat line
    assert "AQI 132" in b.items[2].text
    assert "Imperial Beach" in b.headline


def test_demo_rancho_bernardo_nearby_fire(demo):
    b = brief("rancho_bernardo")
    # the demo scenario includes a wildfire within range of rancho bernardo
    assert b.overall == "yellow"
    assert [i.advice_code for i in b.items] == ["WILDFIRE_NEARBY"]


@pytest.mark.parametrize("place_id", list(PRESETS_BY_ID))
def test_demo_all_places_spanish(demo, place_id):
    b = brief(place_id, lang="es")
    assert b.language == "es" and "911" in b.disclaimer and "reemplaza" in b.disclaimer
    for i in b.items:
        assert i.text and ".." not in i.text
    assert len(b.items) <= 5


def test_profile_changes_items(demo):
    plain = brief("mission_beach")
    surfer = brief("mission_beach", activities=["surf"])
    assert "BEACH_OPEN_OK" not in [i.advice_code for i in plain.items]
    assert "BEACH_OPEN_OK" in [i.advice_code for i in surfer.items]
    sensitive = brief("mission_beach", activities=["sensitive"])
    assert "AQI_SENSITIVE_LIMIT_OUTDOOR" in [i.advice_code for i in sensitive.items]


def test_max_five_items_worst_first():
    place = PRESETS_BY_ID["imperial_beach"]
    now = current_now()
    sevs = ["info", "moderate", "extreme", "low", "high", "moderate", "high"]
    hz = [Hazard(id=f"h{n}", type="other", kind="nws_alert", severity=s, title="Special Weather Statement",
                 summary="", area="x", source="NWS", source_url="", fetched_at=now, is_official_alert=True)
          for n, s in enumerate(sevs)]
    b = build_briefing(place, Profile(), hz, [], now)
    assert len(b.items) == 5
    assert [i.severity for i in b.items] == ["extreme", "high", "high", "moderate", "moderate"]
    assert b.overall == "red"


def test_demo_fixtures_are_labeled():
    for p in (FIXTURES / "demo").glob("nws_alerts_*.json"):
        for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
            assert "DEMO" in f["properties"]["headline"]
