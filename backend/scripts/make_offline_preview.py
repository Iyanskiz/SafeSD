"""snapshot the backend's real responses into one offline html file, a demo backup that needs no server or internet.
run from backend/: python scripts/make_offline_preview.py ../docs/safesd-offline-preview.html"""
import itertools, json, sys, logging
from pathlib import Path
sys.path.insert(0, ".")
logging.disable(logging.CRITICAL)
import os
os.environ.update(DATABASE_URL="sqlite:///:memory:", SCHEDULER_ENABLED="false")
import httpx
from fastapi.testclient import TestClient
from app import sources
from app.main import app

class Dead:
    is_closed = False
    async def request(self, m, u, **k): raise httpx.ConnectError("offline", request=httpx.Request(m, u))
    async def aclose(self): pass
sources.client = lambda: Dead()

ACTS = ["beach", "surf", "dog", "exercise", "kids", "sensitive"]
SUGG = {"en": ["Is it safe to swim today?", "Can I walk my dog?", "How's the air?", "Can my kids swim today?", "Is it windy?", "How are the tides?"],
        "es": ["¿Es seguro nadar hoy?", "¿Puedo pasear a mi perro?", "¿Cómo está el aire?", "¿Mis niños pueden nadar hoy?", "¿Hay viento?", "¿Cómo están las mareas?"]}
bodies, index, keys = [], {}, {}
def put(key, obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    if s not in index: index[s] = len(bodies); bodies.append(obj)
    keys[key] = index[s]

with TestClient(app) as c:
    presets = c.get("/places/presets").json(); put("presets", presets)
    for demo in ("true", "false"):
        for p in presets:
            pid = p["id"]
            put(f"hazards|{pid}|{demo}", c.get("/hazards", params={"place_id": pid, "demo": demo}).json())
            for lang in ("en", "es"):
                for n in range(7):
                    for combo in itertools.combinations(ACTS, n):
                        acts = ",".join(sorted(combo))
                        r = c.get("/briefing", params={"place_id": pid, "lang": lang, "activities": acts, "demo": demo, "ai": "false"})
                        put(f"briefing|{pid}|{lang}|{acts}|{demo}", r.json())
                for q in SUGG[lang]:
                    r = c.post("/ask", json={"question": q, "place_id": pid, "lang": lang, "demo": demo == "true"})
                    put(f"ask|{pid}|{lang}|{demo}|{q.strip().lower()}", r.json())
                    from app.routers import ask as ar; ar.reset_limits()

shim = """<script>
/* offline copy: answers below were produced by the real SafeSD backend and saved */
const SNAP = %s;
const KEYS = %s;
const SUGG_EXTRA = %s;
const _r = (k) => { const i = KEYS[k]; return i === undefined ? null : SNAP[i]; };
const _ok = (o) => Promise.resolve(new Response(JSON.stringify(o), { status: 200, headers: { "Content-Type": "application/json" } }));
window.fetch = (url, opts) => {
  const u = new URL(url, "http://x"), q = u.searchParams, demo = q.get("demo") === "true" ? "true" : "false";
  if (u.pathname === "/places/presets") return _ok(_r("presets"));
  if (u.pathname === "/hazards") return _ok(_r(`hazards|${q.get("place_id")}|${demo}`));
  if (u.pathname === "/briefing") {
    const acts = (q.get("activities") || "").split(",").filter(Boolean).sort().join(",");
    return _ok(_r(`briefing|${q.get("place_id")}|${q.get("lang")}|${acts}|${demo}`));
  }
  if (u.pathname === "/ask") {
    const b = JSON.parse(opts.body), d = b.demo ? "true" : "false";
    const hit = _r(`ask|${b.place_id}|${b.lang}|${d}|${b.question.trim().toLowerCase()}`);
    if (hit) return _ok(hit);
    const msg = b.lang === "es" ? "En esta copia sin conexión, Ask SD responde las preguntas sugeridas: " : "In this offline copy, Ask SD answers the suggested questions: ";
    return _ok({ answer: msg + SUGG_EXTRA[b.lang].join(" · "), alerts: [], sources: [], answered_by: "rules" });
  }
  return Promise.resolve(new Response("{}", { status: 404 }));
};
</script>
""" % (json.dumps(bodies, ensure_ascii=False, separators=(",", ":")), json.dumps(keys, separators=(",", ":")), json.dumps(SUGG, ensure_ascii=False))

html = Path("app/static/index.html").read_text()
html = html.replace("<title>SafeSD</title>", "<title>SafeSD (offline copy)</title>", 1)
html = html.replace("<script>\nconst ACTS", shim + "<script>\nconst ACTS", 1)
# more suggestion chips so the offline ask has more to show
html = html.replace('sugg: ["Is it safe to swim today?", "Can I walk my dog?", "How\'s the air?"]', 'sugg: %s' % json.dumps(SUGG["en"]))
html = html.replace('sugg: ["¿Es seguro nadar hoy?", "¿Puedo pasear a mi perro?", "¿Cómo está el aire?"]', 'sugg: %s' % json.dumps(SUGG["es"], ensure_ascii=False))
out = Path(sys.argv[1]); out.write_text(html)
print(len(bodies), "unique responses,", len(keys), "keys,", round(out.stat().st_size / 1024), "KB")
