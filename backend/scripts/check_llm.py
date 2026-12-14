"""quick check that the llm key in backend/.env (or the env) actually works.
run from backend/:  .venv/Scripts/python.exe scripts/check_llm.py"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.briefing.llm import LLMError, get_provider  # noqa: E402


async def main() -> int:
    p = get_provider()
    if p is None:
        print("no llm key found. put GROQ_API_KEY=... in backend/.env")
        return 1
    print(f"trying {p.name} / {p.model} ...")
    try:
        out = await p.json("You are a test.", 'Say hi. Reply as {"answer": "..."}',
                           {"type": "object", "properties": {"answer": {"type": "string"}}},
                           max_tokens=300, timeout=20)
    except LLMError as e:
        print(f"failed: {e}  (401 = bad key, 404 = bad model, 429 = rate limited)")
        return 1
    print(f"works: {out.get('answer')}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
