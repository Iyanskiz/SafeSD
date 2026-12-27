"""llm layer + ask sd. a fake provider stands in for the real api, nothing here touches the network."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.briefing import llm
from app.briefing.ask import is_emergency, topics_for
from app.main import app


class FakeLLM:
    name, model = "fake", "fake-1"

    def __init__(self, reply=None, error: Exception | None = None, delay: float = 0):
        self.reply, self.error, self.delay = reply, error, delay
        self.calls: list[dict] = []

    async def json(self, system, user, schema, *, max_tokens, timeout):
        self.calls.append({"system": system, "user": user})
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.reply(user) if callable(self.reply) else self.reply


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def get_briefing(client, place="imperial_beach", **params):
    return client.get("/briefing", params={"place_id": place, "demo": "true", **params}).json()


# ---- briefing text ----

def test_no_key_means_templates(client):
    assert llm.get_provider() is None
    b = get_briefing(client)
    assert b["ai_written"] is False and all(i["text_source"] == "template" for i in b["items"])


def rewrite_all(user):
    import json
    data = json.loads(user)
    return {"headline": "Friendly headline.",
            "lines": [{"hazard_id": ln["hazard_id"], "text": "Reworded: " + ln["text"]} for ln in data["lines"]]}


def test_llm_rewrites_only_low_and_moderate(client):
    fake = FakeLLM(rewrite_all)
    llm.set_provider(fake)
    plain = client.get("/briefing", params={"place_id": "imperial_beach", "demo": "true", "ai": "false"}).json()
    b = get_briefing(client)
    assert b["ai_written"] is True
    for before, after in zip(plain["items"], b["items"]):
        if before["severity"] in ("high", "extreme"):
            # high/extreme never go to the llm at all, they keep the reviewed template
            assert after["text"] == before["text"] and after["text_source"] == "template"
            assert before["text"] not in fake.calls[0]["user"]
        else:
            assert after["text"].startswith("Reworded:") and after["text_source"] == "ai"
    # red day keeps the reviewed headline
    assert b["overall"] == "red" and b["headline"] == plain["headline"]


def test_llm_headline_on_calm_day(client):
    llm.set_provider(FakeLLM(rewrite_all))
    b = get_briefing(client, "mission_beach", activities="sensitive")
    assert b["overall"] != "red" and b["headline"] == "Friendly headline."


def test_llm_output_is_cached(client):
    fake = FakeLLM(rewrite_all)
    llm.set_provider(fake)
    get_briefing(client)
    get_briefing(client)
    assert len(fake.calls) == 1
    get_briefing(client, lang="es")  # different language, different text
    assert len(fake.calls) == 2


def test_invented_numbers_are_rejected(client):
    def liar(user):
        out = rewrite_all(user)
        for ln in out["lines"]:
            ln["text"] = "AQI is 999 today, very bad."
        out["headline"] = "It will be 120 degrees."
        return out
    llm.set_provider(FakeLLM(liar))
    plain = client.get("/briefing", params={"place_id": "mission_beach", "demo": "true", "ai": "false",
                                            "activities": "sensitive"}).json()
    b = get_briefing(client, "mission_beach", activities="sensitive")
    assert b == {**plain, "generated_at": b["generated_at"]}


def test_unknown_ids_and_junk_are_ignored(client):
    llm.set_provider(FakeLLM({"headline": "<script>", "lines": [{"hazard_id": "made-up", "text": "hi"}, "junk"]}))
    b = get_briefing(client, "mission_beach", activities="sensitive")
    assert b["ai_written"] is False


@pytest.mark.parametrize("fake", [FakeLLM(error=llm.LLMError("HTTP 529")), FakeLLM(reply="not a dict"),
                                  FakeLLM(rewrite_all, delay=5)])
def test_llm_failure_falls_back(client, monkeypatch, fake):
    monkeypatch.setenv("LLM_TIMEOUT", "0.05")
    from app.config import get_settings
    get_settings.cache_clear()
    llm.set_provider(fake)
    b = get_briefing(client)
    assert b["ai_written"] is False and b["overall"] == "red" and len(b["items"]) >= 3


def test_health_reports_llm(client):
    h = client.get("/health").json()
    assert h["llm"]["enabled"] is False and h["llm"]["provider"] is None and h["llm"]["model"] is None
    llm.set_provider(FakeLLM({}))
    h = client.get("/health").json()["llm"]
    assert h["enabled"] is True and h["provider"] == "fake"


def test_number_guard():
    assert llm.no_new_numbers("AQI 132 until 8 PM", "Air is bad (AQI 132) until 8 PM")
    assert llm.no_new_numbers("Tide 6,5 ft", "tide 6.5 ft")
    assert not llm.no_new_numbers("AQI 150", "AQI 132")


# ---- ask sd ----

def ask(client, q, place="imperial_beach", lang="en", **kw):
    return client.post("/ask", json={"question": q, "place_id": place, "lang": lang, "demo": True, **kw})


def test_ask_swim_imperial_beach_cites_source(client):
    r = ask(client, "Is it safe to swim at Imperial Beach today?").json()
    assert r["answered_by"] == "rules" and "water_quality" in r["topics"]
    assert "Beach closed" in r["answer"] and "SD County DEH" in r["answer"]
    assert [s["name"] for s in r["sources"]] == ["SD County DEH"]
    assert r["demo_mode"] is True and "911" in r["disclaimer"]
    # the heat advisory isn't about swimming, but it's red level, so it still shows above the answer
    assert any("Heat Advisory" in a for a in r["alerts"])


def test_ask_spanish(client):
    r = ask(client, "¿Mis niños pueden nadar hoy?", lang="es").json()
    assert "Playa cerrada" in r["answer"] and "Fuente" in r["answer"]


def test_ask_out_of_scope(client):
    r = ask(client, "What's the best taco shop?", place="mission_beach").json()
    assert "don't have data" in r["answer"] and r["sources"] == []


def test_ask_inland_beach_question(client):
    r = ask(client, "How are the waves?", place="ramona").json()
    assert "isn't on the coast" in r["answer"]


def test_ask_nothing_found(client):
    r = ask(client, "Any flooding?", place="rancho_bernardo").json()
    assert "alerts about flooding" in r["answer"]


@pytest.mark.parametrize("q", ["There's a fire near me, what do I do?", "my friend is drowning", "¿Tengo que evacuar?",
                               "Call 911?"])
def test_ask_emergency_never_uses_llm(client, q):
    fake = FakeLLM({"answer": "chill", "sources_used": []})
    llm.set_provider(fake)
    r = ask(client, q).json()
    assert r["answered_by"] == "emergency" and "911" in r["answer"] and fake.calls == []


def test_ask_uses_llm_when_available(client):
    fake = FakeLLM({"answer": "No. The County closed Imperial Beach Pier because of polluted water (SD County DEH).",
                    "sources_used": ["SD County DEH", "Made Up Source"]})
    llm.set_provider(fake)
    r = ask(client, "Can I surf at IB?").json()
    assert r["answered_by"] == "ai" and [s["name"] for s in r["sources"]] == ["SD County DEH"]
    sent = fake.calls[0]["user"]
    assert "<question>" in sent and "Can I surf at IB?" in sent
    assert "32.58" not in sent and "-117.13" not in sent  # no coordinates go to the llm


def test_ask_llm_invented_number_falls_back(client):
    llm.set_provider(FakeLLM({"answer": "Water is fine, bacteria at 12345.", "sources_used": []}))
    r = ask(client, "Is it safe to swim at Imperial Beach today?").json()
    assert r["answered_by"] == "rules" and "Beach closed" in r["answer"]


def test_ask_rate_limit(client, monkeypatch):
    monkeypatch.setenv("ASK_PER_HOUR", "3")
    from app.config import get_settings
    get_settings.cache_clear()
    codes = [ask(client, "Is it hot?").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_ask_validation(client):
    assert ask(client, "").status_code == 422
    assert ask(client, "x" * 301).status_code == 422
    assert client.post("/ask", json={"question": "hot?", "lat": 34.05, "lon": -118.24}).status_code == 422


@pytest.mark.parametrize("q,expected", [
    ("Is it windy?", {"wind"}), ("tides?", {"tide"}), ("Is the air ok for my asthma?", {"air_quality"}),
    ("¿Hay olas grandes?", {"surf"}), ("Can I walk my dog?", {"heat", "air_quality", "water_quality"}),
    ("is the marea high", {"tide"}),
])
def test_topics(q, expected):
    assert expected <= set(topics_for(q))
    if q == "is the marea high":
        assert "water_quality" not in topics_for(q)


def test_emergency_words():
    assert is_emergency("EVACUATION order?") and is_emergency("me estoy ahogando")
    assert not is_emergency("is it safe to swim") and not is_emergency("fire weather today?")


def test_anthropic_provider_request_shape():
    """the real provider, with the http layer mocked: right endpoint, model, low effort, json schema output"""
    import json

    import anthropic
    import httpx2

    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": '{"headline": "ok", "lines": []}'}],
            "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})

    p = llm.AnthropicProvider("sk-test", "claude-haiku-5-5")

    async def run():
        p._client = anthropic.AsyncAnthropic(api_key="x", max_retries=0, http_client=anthropic.DefaultAsyncHttpxClient(
            transport=httpx2.MockTransport(handler)))
        p._loop = asyncio.get_running_loop()
        return await p.json("sys", "user", llm.BRIEFING_SCHEMA, max_tokens=100, timeout=3)

    assert asyncio.run(run()) == {"headline": "ok", "lines": []}
    assert seen["url"].endswith("/v1/messages") and seen["body"]["model"] == "claude-haiku-5-5"
    assert seen["body"]["output_config"]["effort"] == "low"
    assert seen["body"]["output_config"]["format"]["type"] == "json_schema"


# free providers (openai style api)

def _settings(monkeypatch, **env):
    from app.config import get_settings
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    llm._provider = llm._provider_key = None


def test_auto_prefers_free_groq(monkeypatch):
    _settings(monkeypatch, GROQ_API_KEY="g", ANTHROPIC_API_KEY="a")
    p = llm.get_provider()
    assert isinstance(p, llm.OpenAICompatProvider) and p.name == "groq" and p.model == "openai/gpt-oss-120b"
    assert p.base_url == "https://api.groq.com/openai/v1"


def test_auto_gemini_then_anthropic(monkeypatch):
    _settings(monkeypatch, GEMINI_API_KEY="m")
    assert llm.get_provider().name == "gemini"
    _settings(monkeypatch, ANTHROPIC_API_KEY="a")
    assert llm.get_provider().name == "anthropic"


def test_named_provider_and_model_override(monkeypatch):
    _settings(monkeypatch, GROQ_API_KEY="g", GEMINI_API_KEY="m", LLM_PROVIDER="gemini", LLM_MODEL="gemini-2.5-flash-lite")
    p = llm.get_provider()
    assert (p.name, p.model) == ("gemini", "gemini-2.5-flash-lite")
    _settings(monkeypatch, GROQ_API_KEY="g", LLM_PROVIDER="none")
    assert llm.get_provider() is None
    _settings(monkeypatch, LLM_PROVIDER="groq")
    assert llm.get_provider() is None  # named but no key


def test_openai_compat_request_and_parsing(monkeypatch):
    import httpx
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["auth"], seen["body"] = str(req.url), req.headers["authorization"], json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop",
                                                       "message": {"content": '```json\n{"answer": "ok"}\n```'}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    p = llm.OpenAICompatProvider("groq", "gk", "openai/gpt-oss-120b", "https://api.groq.com/openai/v1/")
    out = asyncio.run(p.json("sys", "user", {"type": "object"}, max_tokens=50, timeout=2))
    assert out == {"answer": "ok"}
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions" and seen["auth"] == "Bearer gk"
    assert seen["body"]["response_format"] == {"type": "json_object"} and seen["body"]["model"] == "openai/gpt-oss-120b"
    assert seen["body"]["reasoning_effort"] == "low" and seen["body"]["include_reasoning"] is False
    assert "JSON schema" in seen["body"]["messages"][0]["content"]


@pytest.mark.parametrize("resp", [
    {"status": 429, "json": {"error": "rate"}},
    {"status": 200, "json": {"choices": [{"finish_reason": "length", "message": {"content": "{"}}]}},
    {"status": 200, "json": {"choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]}},
    {"status": 200, "json": {"nope": 1}},
])
def test_openai_compat_errors_become_llmerror(monkeypatch, resp):
    import httpx
    real = httpx.AsyncClient
    t = httpx.MockTransport(lambda req: httpx.Response(resp["status"], json=resp["json"]))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=t, **kw))
    p = llm.OpenAICompatProvider("groq", "gk", "m", "https://x")
    with pytest.raises(llm.LLMError):
        asyncio.run(p.json("s", "u", {}, max_tokens=5, timeout=1))


# ---- conversation ----

def turns(*pairs):
    return [{"role": r, "text": x} for r, x in pairs]


def test_history_reaches_llm_and_seen_alerts_are_not_repeated(client):
    fake = FakeLLM({"answer": "Because sewage reached the water.", "sources_used": ["SD County DEH"]})
    llm.set_provider(fake)
    first = ask(client, "Can I swim?").json()
    assert first["alerts"]
    shown = " ".join(first["alerts"] + [first["answer"]])
    r = ask(client, "why?", history=turns(("user", "Can I swim?"), ("assistant", shown))).json()
    assert r["alerts"] == [] and r["answered_by"] == "ai"
    sent = fake.calls[-1]["user"]
    assert "Resident: Can I swim?" in sent and '"other_places"' in sent and "La Jolla Shores" in sent
    # half the alerts seen: the other half still shows
    r = ask(client, "ok?", history=turns(("assistant", first["alerts"][0]))).json()
    assert r["alerts"] == first["alerts"][1:]


def test_rejected_answer_gets_one_retry(client):
    replies = iter([{"answer": "Bacteria is at 12345.", "sources_used": []}, {"answer": "No, the water is closed.", "sources_used": []}])
    fake = FakeLLM(lambda _u: next(replies))
    llm.set_provider(fake)
    r = ask(client, "Can I swim?").json()
    assert r["answered_by"] == "ai" and r["answer"] == "No, the water is closed."
    assert len(fake.calls) == 2 and "rejected" in fake.calls[1]["user"]


def test_emergency_in_a_conversation(client):
    fake = FakeLLM({"answer": "chill", "sources_used": []})
    llm.set_provider(fake)
    r = ask(client, "my friend is drowning", history=turns(("user", "hi"), ("assistant", "Hi!"))).json()
    assert r["answered_by"] == "emergency" and fake.calls == []


def test_rules_answers_differ_by_question(client):
    qs = ["hi", "thanks!", "Can I swim?", "Can I walk my dog?", "Is the air ok?", "Which beach is open?", "Will it be hot tomorrow?"]
    got = [ask(client, q).json()["answer"] for q in qs]
    assert len(set(got)) == len(qs)
    assert got[2].startswith("Skip it today.") and "only have data for today" in got[6]
    assert "Mission Beach" in got[5] and "Imperial Beach" not in got[5]


def test_rules_follow_up_keeps_the_topic(client):
    r = ask(client, "why?", history=turns(("user", "Can I swim?"), ("assistant", "Skip it today."))).json()
    assert "Beach closed" in r["answer"] and "germs" in r["answer"] and "Skip it" not in r["answer"]


def test_history_limits(client):
    assert ask(client, "hot?", history=turns(*[("user", "x")] * 13)).status_code == 422
    assert ask(client, "hot?", history=[{"role": "system", "text": "x"}]).status_code == 422


def test_red_headline_does_not_repeat_the_status(client):
    assert get_briefing(client)["headline"] == "Heat advisory and beach closed in Imperial Beach today."
    assert get_briefing(client, lang="es")["headline"].endswith("en Imperial Beach hoy.")


def test_preset_named_in_question():
    from app.places import preset_named_in
    assert preset_named_in("Is Mission Beach ok to swim?").id == "mission_beach"
    assert preset_named_in("¿Cómo está La Jolla hoy?").id == "la_jolla_shores"
    assert preset_named_in("is it safe to swim today?") is None
    assert preset_named_in("mission beach or la jolla?") is None  # two places: keep the picked one


# ---- pre-pitch review fixes ----

@pytest.mark.parametrize("q", ["My friend is not breathing", "He was swept out by a rip current", "mi hijo no respira",
                               "se lo llevó la corriente", "he passed out on the sand", "my house is on fire", "help me!"])
def test_real_emergencies_are_caught(q):
    assert is_emergency(q)


@pytest.mark.parametrize("q", ["Where is an evacuation shelter?", "What is the emergency shelter address?",
                               "Is there a fire near me?", "help me find a beach", "what's my evacuation zone",
                               "¿Hay incendios cerca?", "is the air bad to breathe"])
def test_ordinary_questions_are_not_emergencies(q):
    assert not is_emergency(q)


def test_not_breathing_gets_911_even_without_ai(client):
    assert llm.get_provider() is None
    r = ask(client, "My friend is not breathing").json()
    assert r["answered_by"] == "emergency" and "911" in r["answer"]


def test_shelter_question_gets_a_real_answer(client):
    r = ask(client, "Where is an evacuation shelter?").json()
    assert r["answered_by"] != "emergency"


def test_missing_data_is_not_read_as_none():
    from app.briefing.ask import rules_answer
    from app.places import PRESETS_BY_ID
    text, _ = rules_answer(PRESETS_BY_ID["imperial_beach"], ["shelter"], [], {}, [], "en", "Is there an open shelter?", watch=[])
    assert "couldn't load" in text and "No shelters" not in text and "alerts about" not in text


def test_comparing_places_stays_here_and_compares(client):
    r = ask(client, "Is it hotter here than in Ramona?", place="rancho_bernardo").json()
    assert r["place_label"] == "Rancho Bernardo"
    assert "Rancho Bernardo" in r["answer"] and "Ramona" in r["answer"]


def test_named_place_without_comparing_still_switches(client):
    r = ask(client, "Is Mission Beach safe to swim?", place="ramona").json()
    assert r["place_label"] == "Mission Beach"


def test_sources_are_not_listed_twice(client):
    r = ask(client, "Any fires nearby?").json()
    names = [s["name"] for s in r["sources"]]
    assert len(names) == len(set(names)) and "NIFC wildfires" not in names
