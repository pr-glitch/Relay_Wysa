"""LLM client with offline mock mode.

Providers (checked in order):
  1. OpenRouter  — OPENROUTER_API_KEY (+ LLM_MODEL, e.g. openai/gpt-4o-mini)
  2. OpenAI      — OPENAI_API_KEY
  3. Any OpenAI-compatible endpoint — LLM_BASE_URL (e.g. local Ollama)
If none are set, runs in MOCK mode: deterministic canned responses, zero keys needed.
"""
import json
import os

from dotenv import load_dotenv

load_dotenv()

OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")
API_KEY = os.getenv("OPENAI_API_KEY", "")
BASE_URL = os.getenv("LLM_BASE_URL") or None
MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")

MOCK = not OPENROUTER_KEY and not API_KEY and not BASE_URL

_client = None
_json_mode = False  # OpenAI-only response_format; skip for OpenRouter/others
if not MOCK:
    from openai import OpenAI
    if OPENROUTER_KEY:
        _client = OpenAI(
            api_key=OPENROUTER_KEY,
            base_url="https://openrouter.ai/api/v1",
            default_headers={"HTTP-Referer": "http://localhost:8000", "X-Title": "Relay"},
        )
    else:
        _client = OpenAI(api_key=API_KEY or "ollama", base_url=BASE_URL)
        _json_mode = not BASE_URL

_MOCK_PROBES = [
    "Thanks for sharing that with me. When you say that, what feels like the hardest part of it?",
    "I want to understand how you're thinking about this. What do you believe is causing it?",
    "That makes sense. If you had to argue the opposite of your own view for a moment, what would you say?",
    "What evidence have you seen that supports that belief? And is there anything that doesn't quite fit it?",
    "If nothing changed over the next three months, what do you think would happen? How does that land with you?",
    "One last thing for today — in your own words, how would you describe the actual problem you're trying to solve?",
]


def chat(system: str, messages: list[dict], mock_tag: str = "intake") -> str:
    """messages: [{'role': 'user'|'assistant', 'content': ...}] — returns assistant text."""
    if MOCK:
        n_user = sum(1 for m in messages if m["role"] == "user")
        if mock_tag == "intake":
            return _MOCK_PROBES[min(n_user - 1, len(_MOCK_PROBES) - 1)]
        return ("I've been thinking about what we discussed. Today's focus is the goal my coaching "
                "plan sets out. Let's start simple: in your own words, where does the problem stand today?")
    resp = _client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}] + messages,
        temperature=0.7,
    )
    return resp.choices[0].message.content


def complete_json(prompt: str, mock_payload: dict) -> dict:
    """Single-shot JSON completion (brief / memory / coverage)."""
    if MOCK:
        return mock_payload
    kwargs = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
    if _json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = _client.chat.completions.create(**kwargs)
    text = resp.choices[0].message.content
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        return json.loads(text[start:end + 1])
