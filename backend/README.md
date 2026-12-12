# SafeSD backend

FastAPI backend. Right now it's just the probe scripts + fixtures (phase 1).

```
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
cp .env.example .env
.venv/Scripts/python scripts/probe_nws.py
```

See [docs/DATA_SOURCES.md](../docs/DATA_SOURCES.md) for what each source returns.

`tests/fixtures/briefing_example.json` is what `/briefing` will return, mobile can build against it now. The schema is in `app/models.py`.
