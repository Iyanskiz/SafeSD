from datetime import datetime

from app.briefing import templates
from app.config import get_settings, is_demo
from app.models import Briefing, BriefingItem, Hazard, Place, Profile, SourceRef
from app.rules import engine
from app.rules.thresholds import MAX_ITEMS
from app.sources import utcnow


def _merge_sources(sources: list[SourceRef]) -> list[SourceRef]:
    # nws shows up twice (alerts + forecast), keep one entry with the oldest time
    merged: dict[str, SourceRef] = {}
    for s in sources:
        m = merged.get(s.name)
        if m is None:
            merged[s.name] = s
        else:
            merged[s.name] = m.model_copy(update={"fetched_at": min(m.fetched_at, s.fetched_at),
                                                  "is_stale": m.is_stale or s.is_stale})
    return list(merged.values())


def pick_items(hazards: list[Hazard], profile: Profile) -> list[tuple[Hazard, str]]:
    acts = set(profile.activities)
    picked = [(h, code) for h in hazards if (code := engine.advice_for(h, acts))]
    # an official heat alert beats our own forecast based heat line
    if any(h.kind == "nws_alert" and h.type == "heat" for h, _ in picked):
        picked = [(h, c) for h, c in picked if h.kind != "forecast_temp"]
    # a warning already covers the watch for the same event
    warned = {h.title.removesuffix(" Warning") for h, _ in picked if h.kind == "nws_alert" and h.title.endswith(" Warning")}
    picked = [(h, c) for h, c in picked
              if not (h.kind == "nws_alert" and h.title.endswith(" Watch") and h.title.removesuffix(" Watch") in warned)]
    # worst first, official alerts first within the same severity
    picked.sort(key=lambda x: (-engine.rank(x[0].severity), not x[0].is_official_alert))
    return picked[:MAX_ITEMS]


def build_briefing(place: Place, profile: Profile, hazards: list[Hazard], sources: list[SourceRef],
                   now: datetime) -> Briefing:
    s = get_settings()
    lang = profile.language
    picked = pick_items(hazards, profile)

    items = [BriefingItem(hazard_id=h.id, type=h.type, severity=h.severity, advice_code=code,
                          text=templates.render(code, h, place, lang, now)) for h, code in picked]
    if not items:
        items = [BriefingItem(hazard_id="all-clear", type="other", severity="info", advice_code="ALL_CLEAR",
                              text=" ".join([templates.render("ALL_CLEAR", None, place, lang, now)]
                                            + [f for h in hazards if h.kind in ("forecast_temp", "aqi") and (f := templates.fact(h, lang))]))]

    overall = engine.overall([i.severity for i in items])
    tops = []
    for h, code in picked:
        if engine.rank(h.severity) >= engine.rank("high"):
            label = templates.short_label(code, h, lang)
            if label not in tops:
                tops.append(label)
    merged = _merge_sources(sources)
    headline = templates.headline(overall, place, tops[:2], lang)
    if overall != "red" and any(code == "DATA_GAP" for _, code in picked):
        headline = templates.HEADLINE_GAP[lang].format(place=place.label)

    return Briefing(
        place_label=place.label, overall=overall, headline=headline,
        items=items, sources=merged, generated_at=utcnow(), language=lang,
        any_stale=any(x.is_stale for x in merged) or any(h.kind == "source_gap" for h in hazards), demo_mode=is_demo(),
        disclaimer=templates.DISCLAIMER[lang].format(app=s.app_name),
    )
