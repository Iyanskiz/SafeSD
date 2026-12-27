"""ask sd: answers questions about one place using only the hazards we already have.

order: emergency check (fixed text, no llm) -> llm answer from the hazard data -> rules answer.
the rules answer needs no api key, so the chatbot works in the demo even with the llm off."""
import re
import unicodedata
from datetime import datetime

from pydantic import BaseModel

from app.briefing import insights, llm, templates
from app.timefmt import when_updated
from app.config import TZ, get_settings, is_demo
from app.models import Activity, Hazard, Place, SourceRef
from app.rules import engine
from typing import get_args

ALL_ACTS = set(get_args(Activity))
COASTAL_TOPICS = {"water_quality", "surf", "rip_current", "beach_hazard", "tide"}
ALL_TOPICS = ["heat", "air_quality", "water_quality", "rip_current", "surf", "beach_hazard", "tide", "wind",
              "fire_weather", "fire", "earthquake", "tsunami", "uv", "border", "shelter", "drought", "flood", "other"]
# questions about these aren't about being outside, so unrelated alerts stay off the answer
INFO_TOPICS = {"border", "shelter", "drought"}
# topics the watch list (fires, quakes, surf, uv, border, shelters, drought, tsunami) can answer
WATCH_TOPICS = {"fire": "fire", "earthquake": "quake", "tsunami": "tsunami", "uv": "uv", "border": "border",
                "shelter": "shelters", "drought": "drought", "surf": "surf"}

# matched against the question with accents stripped, so "nadar" and "niños" both work
TOPIC_WORDS: dict[str, list[str]] = {
    "water_quality": ["swim", "water", "beach", "ocean", "bacteria", "sewage", "polluted", "pollution", "closed",
                      "closure", "contaminat", "nadar", "agua", "playa", "mar", "aguas negras", "cerrad", "bañar"],
    "surf": ["surf", "wave", "swell", "ola", "oleaje", "boogie"],
    "rip_current": ["rip", "current", "undertow", "corriente", "resaca"],
    "beach_hazard": ["beach hazard", "rough"],
    "heat": ["hot", "heat", "temperature", "warm", "sunny", "degrees", "calor", "temperatura", "caliente", "grados"],
    "air_quality": ["air", "aqi", "smoke", "breathe", "breathing", "asthma", "pollen", "aire", "humo", "respirar", "asma"],
    "tide": ["tide", "tidepool", "tide pool", "marea", "pozas"],
    "wind": ["wind", "gust", "breezy", "santa ana", "viento", "rafaga"],
    "fire_weather": ["fire", "red flag", "burn", "bbq", "barbecue", "campfire", "incendio", "fuego", "fogata", "quemar"],
    "flood": ["flood", "rain", "storm", "inundac", "lluvia", "tormenta"],
    "fire": ["fire", "fires", "wildfire", "burning", "smoke", "incendio", "incendios", "fuego", "humo"],
    "earthquake": ["quake", "earthquake", "shake", "shaking", "tremor", "sismo", "temblor", "terremoto"],
    "tsunami": ["tsunami", "maremoto"],
    "uv": ["uv", "sunburn", "sunscreen", "sun", "bloqueador", "quemadura", "sol"],
    "border": ["border", "tijuana", "san ysidro", "otay", "crossing", "frontera", "garita", "cruzar", "linea"],
    "shelter": ["shelter", "shelters", "refugio", "albergue"],
    "drought": ["drought", "watering", "water restriction", "sequia", "riego"],
}
# activities pull in the topics that matter for them
ACTIVITY_WORDS: dict[tuple[str, ...], list[str]] = {
    ("dog", "perro", "puppy"): ["heat", "air_quality", "water_quality"],
    ("run", "running", "runner", "jog", "hike", "bike", "exercise", "workout", "walk", "correr", "caminar", "ejercicio", "bici"):
        ["heat", "air_quality", "wind", "fire_weather"],
    ("kid", "child", "baby", "nino", "hijo", "bebe"): ["heat", "air_quality", "water_quality", "rip_current"],
}
# only used when nothing more specific matched ("is today ok?")
GENERAL_WORDS = ("today", "safe", "outside", "go out", "anything", "hoy", "seguro", "afuera", "salir", "algo")
# someone in danger right now gets the fixed 911 answer, never the llm. checked on accent-free lowercase text.
# questions *about* shelters, evacuation zones or nearby fires are not emergencies and get a real answer
EMERGENCY_RE = re.compile(
    r"\b(911"
    r"|drown\w*|ahog\w*|trapped|atrapad\w*|heart attack|ataque al corazon|stroke|derrame|seizure|convulsion\w*|choking|atragant\w*"
    r"|overdos\w*|sobredosis|bleeding|sangrando|unconscious|unresponsive|passed out|fainted|won'?t wake( up)?|inconsciente|se desmay\w*"
    r"|can'?t breathe|cannot breathe|not breathing|isn'?t breathing|stopped breathing|no puedo respirar|no respira\w*"
    r"|swept (out|away)|pulled (out|under)|carried out to sea|caught in a rip|stuck in a rip|being pulled|arrastr\w*|se lo llevo la corriente"
    r"|on fire|se quema\w*|there'?s a fire|there is a fire|incendio en (mi|nuestra) casa|fire is (coming|here|close|spreading)|flames (are )?(near|close|coming)"
    r"|smoke (is )?(filling|in) (the|my|our)|evacuate|evacuating|evacuation (order|warning)|orden de evacuacion|evacuar|evacuen"
    r"|this is an emergency|it'?s an emergency|es una emergencia|send help|someone help|help me\W*$|ayudame\W*$|^ayuda\W*$)", re.I)


# which insight answers "can i ...?"
VERDICT_WORDS: dict[str, tuple[str, ...]] = {
    "beach": ("swim", "swimming", "beach", "ocean", "nadar", "playa"), "surf": ("surf", "surfing", "surfear", "boogie"),
    "dog": ("dog", "dogs", "puppy", "perro", "perros"),
    "exercise": ("run", "running", "jog", "hike", "bike", "exercise", "workout", "correr", "ejercicio", "bici"),
    "kids": ("kid", "kids", "child", "children", "baby", "ninos", "nino", "hijos", "hijo", "bebe"),
    "sensitive": ("asthma", "asma", "elderly", "senior"),
}
HELLO_RE = re.compile(r"^(hi|hello|hey|yo|hola|buenas|buenos dias|good (morning|afternoon|evening)|help|ayuda"
                      r"|what can you do|who are you|que puedes hacer|quien eres)\b[^a-z]*(there|sd|safesd)?[^a-z]*$")
THANKS_RE = re.compile(r"^(ok |okay |great |cool )?(thanks|thank you|thx|gracias|muchas gracias)\b")
LATER_RE = re.compile(r"\b(tomorrow|weekend|next week|saturday|sunday|fin de semana|sabado|domingo)\b|(?<!la )(?<!esta )\bmanana\b")
WHY_RE = re.compile(r"^(but |and |pero |y )?(why|how come|por que)\b")
WHERE_RE = re.compile(r"\b(which|what|where|other|another|better|best|nearest|que|cual|donde|otra|mejor)\b.*\b(beach|beaches|swim|surf|go|playa|playas|nadar|surfear|ir)\b")


class AskAnswer(BaseModel):
    answer: str
    alerts: list[str]  # reviewed template text for high/extreme hazards, shown above the answer
    sources: list[SourceRef]
    topics: list[str]
    answered_by: str  # "ai", "rules" or "emergency"
    place_label: str
    language: str
    demo_mode: bool
    disclaimer: str


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def topics_for(question: str) -> list[str]:
    q = _fold(question)
    words = set(re.findall(r"[a-z0-9']+", q))

    def has(w: str) -> bool:
        # 3 letter words match whole words or plurals ("mar" shouldn't match "marea"), longer ones can be a prefix
        if " " in w:
            return w in q
        return any(x == w or x == w + "s" or (len(w) >= 4 and x.startswith(w)) for x in words)

    found = [t for t, ws in TOPIC_WORDS.items() if any(has(w) for w in ws)]
    for keys, ts in ACTIVITY_WORDS.items():
        if any(has(k) for k in keys):
            found += ts
    if not found and any(has(w) for w in GENERAL_WORDS):
        found = ALL_TOPICS
    return [t for t in ALL_TOPICS if t in found]


COMPARE_RE = re.compile(r"\b(than|compared?|comparing|versus|vs|mas \w+ que|que en|comparad\w*|comparar)\b")


def is_comparison(question: str) -> bool:
    return bool(COMPARE_RE.search(_fold(question)))


def is_emergency(question: str) -> bool:
    return bool(EMERGENCY_RE.search(_fold(question)))


def clean_question(q: str) -> str:
    q = "".join(c for c in q if c.isprintable())
    return " ".join(q.split())[:300]


def _lines(hazards: list[Hazard], place: Place, lang: str, now: datetime) -> dict[str, str]:
    """one plain line per hazard: its advice line if it has one (every profile on), else a fact"""
    out = {}
    for h in hazards:
        code = engine.advice_for(h, ALL_ACTS)
        text = templates.render(code, h, place, lang, now) if code else templates.fact(h, lang)
        if text:
            out[h.id] = text
    return out


def wants_other_places(question: str) -> bool:
    q = _fold(question)
    return bool(WHERE_RE.search(q)) and "time" not in q and "hora" not in q


def _verdict(question: str, acts: list[insights.Insight]) -> insights.Insight | None:
    """the strictest verdict among the activities the question names"""
    words = set(re.findall(r"[a-z]+", _fold(question)))
    named = [a for a in acts if a.verdict != "na" and words & set(VERDICT_WORDS[a.activity])]
    return max(named, key=lambda a: insights.ORDER.index(a.verdict), default=None)


def asked_topics(topics: list[str]) -> list[str]:
    """the topics the question named. a general question gets every topic, which names none in particular"""
    return [] if set(topics) == set(ALL_TOPICS) else topics


def rules_answer(place: Place, topics: list[str], hazards: list[Hazard], lines: dict[str, str],
                 sources: list[SourceRef], lang: str, question: str = "", acts: list[insights.Insight] | None = None,
                 others: list[dict] | None = None, watch: list[dict] | None = None) -> tuple[str, list[SourceRef]]:
    q = _fold(question)
    why = bool(WHY_RE.search(q))
    if THANKS_RE.search(q):
        return templates.ASK["thanks"][lang], []
    if HELLO_RE.search(q):
        return templates.ASK["hello"][lang].format(place=place.label), []
    beaches = [o for o in others or [] if o["coastal"]]
    if beaches and wants_other_places(question):
        fine = [o["place"] for o in beaches if o["level"] == "green" or (o["level"] == "yellow" and o["confirmed"])]
        key = "open_beaches" if fine else "no_open_beaches"
        return templates.ASK[key][lang].format(names=", ".join(fine or [o["place"] for o in beaches])), sources
    if not topics:
        return templates.ASK["no_topic"][lang].format(place=place.label), []
    asked_watch = [] if set(topics) == set(ALL_TOPICS) else [WATCH_TOPICS[t] for t in topics if t in WATCH_TOPICS]
    watch_lines = [f"{c['title']}: {c['value']}. {c['detail']}" for k in asked_watch for c in watch or [] if c["kind"] == k]
    if not place.coastal and set(topics) <= COASTAL_TOPICS and not watch_lines:
        return templates.ASK["not_coastal"][lang].format(place=place.label), []

    relevant = [h for h in hazards if h.type in topics and h.id in lines and h.kind != "source_gap"]
    gap = next((lines[h.id] for h in hazards if h.kind == "source_gap" and h.id in lines), None)
    relevant.sort(key=lambda h: (-engine.rank(h.severity), not h.is_official_alert))
    if why:  # explain the worst one instead of saying it all again
        relevant = [h for h in relevant if h.type in templates.WHY and engine.rank(h.severity) >= engine.rank("moderate")][:1] or relevant
    parts = [lines[h.id] for h in relevant[:3]]
    if why and relevant and relevant[0].type in templates.WHY and engine.rank(relevant[0].severity) >= engine.rank("moderate"):
        parts = [templates.WHY[relevant[0].type][lang], lines[relevant[0].id]]
    extra: set[str] = set()
    v = _verdict(question, acts or [])
    if v and not why:
        parts.insert(0, v.say)
        if v.best and v.verdict != "skip":
            parts.append(v.best)
            extra = {"NWS"} | ({"NOAA CO-OPS"} if v.activity == "kids" else set())
    parts += [w for w in watch_lines if w not in parts][:2]
    if LATER_RE.search(q):
        parts.insert(0, templates.ASK["today_only"][lang])
    if gap:
        parts.append(gap)  # never "nothing about that" when we couldn't look
    # a watch topic with no card means its source didn't load (a card always comes back when it does),
    # so say so instead of "none". surf and tsunami have no card inland on purpose
    joiner = " o " if lang == "es" else " or "
    missing = [t for t in asked_topics(topics) if watch is not None and t in WATCH_TOPICS
               and not (t in ("surf", "tsunami") and not place.coastal)
               and not any(c["kind"] == WATCH_TOPICS[t] for c in watch)]
    if missing:
        parts.append(templates.ASK["missing"][lang].format(
            topics=joiner.join(templates.TOPIC_NAMES[t][lang] for t in missing[:3]), place=place.label))
    if not parts:
        names = [templates.TOPIC_NAMES[t][lang] for t in topics if t != "other"][:3]
        parts = [templates.ASK["nothing"][lang].format(topics=joiner.join(names), place=place.label)]

    used_names = {h.source for h in relevant} | extra | {c["source"] for k in asked_watch for c in watch or [] if c["kind"] == k}
    # name only the sources behind this answer. when nothing matched, a weather question still says it checked NWS
    used = [s for s in sources if s.name in used_names] or (
        [s for s in sources if s.name == "NWS"] if any(t not in WATCH_TOPICS for t in asked_topics(topics)) else [])
    stamp = ", ".join(f"{s.name} ({when_updated(s.fetched_at, lang)})" for s in used)
    if used:
        parts.append(templates.ASK["sources"][lang].format(sources=stamp))
    if any(s.is_stale for s in used):
        parts.append(templates.ASK["stale"][lang])
    return " ".join(parts), used


async def answer(question: str, place: Place, lang: str, hazards: list[Hazard], sources: list[SourceRef],
                 now: datetime, history: list[dict] | None = None, others: list[dict] | None = None,
                 watch: list[dict] | None = None, compare: str | None = None) -> AskAnswer:
    s = get_settings()
    question = clean_question(question)
    base = dict(place_label=place.label, language=lang, demo_mode=is_demo(),
                disclaimer=templates.DISCLAIMER[lang].format(app=s.app_name))

    if is_emergency(question):
        return AskAnswer(answer=templates.ASK["emergency"][lang].format(app=s.app_name), alerts=[], sources=[],
                         topics=[], answered_by="emergency", **base)

    sources = _dedupe(sources)
    have = {x.name for x in sources}
    for c in watch or []:
        if c.get("source") and c["source"] not in have and c.get("fetched_at"):
            sources.append(SourceRef(name=c["source"], url=c["source_url"], fetched_at=c["fetched_at"], is_stale=c.get("is_stale", False)))
            have.add(c["source"])
    lines = _lines(hazards, place, lang, now)
    topics = topics_for(question)
    # serious alerts go above the answer, except on a question only about border waits, shelters or drought,
    # where an unrelated alert is noise (anything extreme still shows)
    info_only = bool(topics) and set(topics) <= INFO_TOPICS
    alerts = [lines[h.id] for h in sorted(hazards, key=lambda h: -engine.rank(h.severity))
              if engine.rank(h.severity) >= engine.rank("high") and h.id in lines
              and (not info_only or h.severity == "extreme")]
    # an alert this person already saw in the conversation isn't pasted over every reply. a new one always is
    history = history or []
    seen = " ".join(h["text"] for h in history if h["role"] == "assistant")
    alerts = [a for a in alerts if a not in seen]
    acts = insights.build_insights(place, hazards, now, lang, is_demo()).activities

    ctx = llm.hazard_context(place.label, hazards, sources, now.astimezone(TZ), lines, acts, others, watch)
    if compare and isinstance(ctx, dict):
        ctx["compare_with"] = compare  # answer for here and say how it compares with this place
    got = await llm.ask(question, ctx, lang, history)
    if got:
        text, used_names = got
        used = [x for x in sources if x.name in used_names] or sources
        return AskAnswer(answer=text, alerts=alerts, sources=used, topics=topics, answered_by="ai", **base)

    there = next((o for o in others or [] if o["place"] == compare), None)
    if there:
        return AskAnswer(answer=compare_answer(place, hazards, there, lang), alerts=alerts,
                         sources=[x for x in sources if x.name == "NWS"] or sources, topics=topics, answered_by="rules", **base)

    small_talk = HELLO_RE.search(_fold(question)) or THANKS_RE.search(_fold(question))
    asked = question
    if not topics and not small_talk:
        # "why?" or "and later?": carry on with the last thing they asked about
        asked = next((h["text"] for h in reversed(history) if h["role"] == "user" and topics_for(h["text"])), question)
        topics = topics_for(asked)
    text, used = rules_answer(place, topics, hazards, lines, sources, lang, question if asked == question else f"{question} {asked}",
                              acts, others, watch)
    alerts = [a for a in alerts if a not in text]  # don't say the same line twice
    return AskAnswer(answer=text, alerts=alerts, sources=used, topics=topics, answered_by="rules", **base)


def compare_answer(place: Place, hazards: list[Hazard], there: dict, lang: str) -> str:
    """two places side by side: today's high and overall level for each, and the difference in heat"""
    here_high = next((h.value for h in hazards if h.kind == "forecast_temp"), None)
    here_level = engine.overall([h.severity for h in hazards]) if hazards else "green"
    lw = templates.LEVEL_WORD
    def side(name, high, level):
        hi = templates.ASK["cmp_high"][lang].format(high=round(high)) if high is not None else templates.ASK["cmp_nohigh"][lang]
        return f"{name}: {hi}, {lw[level][lang]}."
    out = []
    if here_high is not None and there.get("high_f") is not None:
        d = round(there["high_f"] - here_high)
        key = "cmp_same" if abs(d) < 2 else "cmp_hotter" if d > 0 else "cmp_cooler"
        out.append(templates.ASK[key][lang].format(there=there["place"], here=place.label, d=abs(d)))
    out += [side(place.label, here_high, here_level), side(there["place"], there.get("high_f"), there["level"])]
    return " ".join(out)


def _dedupe(sources: list[SourceRef]) -> list[SourceRef]:
    from app.briefing.builder import _merge_sources
    return _merge_sources(sources)
