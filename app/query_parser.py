"""
app/query_parser.py

Powers the "Ask LUMA" natural-language search. An LLM is used ONLY to
understand the user's open-ended request -- it never invents
recommendations itself. That job stays with the existing TF-IDF
content-based recommender, so results are always real titles that
actually exist in the dataset, never hallucinated ones.

Two provider options, controlled by LLM_PROVIDER in .env:

  "ollama" (default) -- runs a small open-source model locally via Ollama
      (https://ollama.com). Completely free, no API key, no internet
      needed after the one-time model download. Requires Ollama installed
      and running on your machine (`ollama serve`, usually automatic).

  "anthropic" -- uses Claude via the Anthropic API. Higher quality, but
      NOT free on an ongoing basis: new accounts get a one-time trial
      credit, then it's pay-per-token. Needs ANTHROPIC_API_KEY in .env.

If the configured provider is unavailable for any reason (Ollama not
running, no API key, network error, bad response), this falls back to
"dumb mode": the raw query text is used directly as search_terms with no
reference title / content type detected. Degraded results are better
than a broken feature.

Flow:
    "something like Breaking Bad but funnier, not too violent"
        -> parse_natural_query()
        -> {
             "content_type": "tv",
             "reference_title": "Breaking Bad",
             "search_terms": "dark comedy crime lighter tone humor",
             "exclude_terms": ["violence", "graphic"],
             "min_rating": null
           }
        -> app.py hands this off to the right ContentRecommender
"""

import json
import requests

from config import ANTHROPIC_API_KEY, LLM_PROVIDER, OLLAMA_URL, OLLAMA_MODEL

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"  # fast + cheap, plenty for query parsing

SYSTEM_PROMPT = """You extract structured search intent from a person's casual description of a movie, TV show, or anime they want to watch.

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:

{
  "content_type": "movie" | "tv" | "anime" | null,
  "reference_title": string or null,
  "search_terms": string,
  "exclude_terms": [string],
  "min_rating": number or null
}

Rules:
- "content_type": only set this if they clearly mean a movie, a TV/web series, or an anime specifically. null if ambiguous or unspecified.
- "reference_title": only set this if they name an actual specific movie/show/anime title as a comparison point (e.g. "like Breaking Bad"). null otherwise.
- "search_terms": a short space-separated string of genres, moods, and themes suited for text similarity matching (e.g. "dark comedy crime satire"). Always fill this in, even if reference_title is set, using whatever descriptive language they used.
- "exclude_terms": short list of things they want to avoid (e.g. ["violence", "romance"]). Empty list if none mentioned.
- "min_rating": a 0-10 number only if they explicitly ask for something highly rated / well reviewed / acclaimed. null otherwise.
"""


def _fallback_result(user_text, error=None):
    result = {
        "content_type": None,
        "reference_title": None,
        "search_terms": user_text,
        "exclude_terms": [],
        "min_rating": None,
        "llm_used": False,
    }
    if error:
        result["error"] = error
    return result


def _extract_json(raw_text):
    """Strips markdown fences some models add despite instructions not to,
    then parses. Raises json.JSONDecodeError if it still isn't valid JSON."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
    return json.loads(text)


def _fill_defaults(parsed, user_text):
    parsed.setdefault("content_type", None)
    parsed.setdefault("reference_title", None)
    parsed.setdefault("search_terms", user_text)
    parsed.setdefault("exclude_terms", [])
    parsed.setdefault("min_rating", None)
    return parsed


def _parse_with_ollama(user_text):
    """Calls a locally-running Ollama server. Free, no API key -- but
    requires Ollama installed and running on this machine."""
    response = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "system": SYSTEM_PROMPT,
            "prompt": user_text,
            "stream": False,
            "format": "json",  # Ollama can enforce valid JSON output directly
        },
        timeout=15,
    )

    if response.status_code != 200:
        raise RuntimeError(f"Ollama returned {response.status_code}: {response.text[:200]}")

    raw_text = response.json().get("response", "")
    parsed = _extract_json(raw_text)
    parsed["llm_used"] = True
    return _fill_defaults(parsed, user_text)


def _parse_with_anthropic(user_text):
    """Calls Claude via the Anthropic API. Higher quality, but costs money
    per request after the initial trial credit -- needs ANTHROPIC_API_KEY."""
    if not ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY not set")

    response = requests.post(
        ANTHROPIC_API_URL,
        headers={
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": ANTHROPIC_MODEL,
            "max_tokens": 300,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": user_text}],
        },
        timeout=8,
    )

    if response.status_code != 200:
        raise RuntimeError(f"Anthropic API returned {response.status_code}: {response.text[:200]}")

    raw_text = response.json()["content"][0]["text"]
    parsed = _extract_json(raw_text)
    parsed["llm_used"] = True
    return _fill_defaults(parsed, user_text)


def parse_natural_query(user_text):
    user_text = (user_text or "").strip()

    if not user_text:
        return _fallback_result(user_text)

    provider = (LLM_PROVIDER or "ollama").lower()

    try:
        if provider == "ollama":
            return _parse_with_ollama(user_text)
        elif provider == "anthropic":
            return _parse_with_anthropic(user_text)
        else:
            return _fallback_result(user_text, error=f"Unknown LLM_PROVIDER: {provider}")

    except (requests.RequestException, json.JSONDecodeError, KeyError, IndexError, RuntimeError) as e:
        return _fallback_result(user_text, error=str(e))
