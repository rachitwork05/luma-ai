"""
config.py

Centralized configuration. Loads secrets from a local .env file (never
committed to git) instead of hardcoding them in source files or notebooks.

Setup:
    1. Copy .env.example to .env
    2. Put your real TMDb API key in .env
    3. Everything (app.py, the notebooks) reads it from here
"""

import os
from dotenv import load_dotenv

load_dotenv()

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_BASE_URL = "https://api.themoviedb.org/3"

# "Ask LUMA" natural-language search provider.
#   "ollama"    -- free, local, no API key (default). Needs Ollama installed
#                  and running on your machine: https://ollama.com
#   "anthropic" -- higher quality, but costs money per request after the
#                  initial trial credit. Needs ANTHROPIC_API_KEY below.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

SECRET_KEY = os.getenv("SECRET_KEY", "")

if not TMDB_API_KEY:
    print(
        "WARNING: TMDB_API_KEY is not set. Copy .env.example to .env and "
        "add your TMDb API key before running the data collection notebooks."
    )

if LLM_PROVIDER == "anthropic" and not ANTHROPIC_API_KEY:
    print(
        "NOTE: LLM_PROVIDER is set to 'anthropic' but ANTHROPIC_API_KEY is "
        "not set. The 'Ask LUMA' natural-language search will fall back to "
        "plain keyword matching. Either add a key, or switch LLM_PROVIDER "
        "back to 'ollama' (free, no key needed -- see .env.example)."
    )

if not SECRET_KEY:
    print(
        "WARNING: SECRET_KEY is not set in .env. Flask sessions (login, etc.) "
        "are not secure until you set one. Generate one with:\n"
        "    python -c \"import secrets; print(secrets.token_hex(32))\"\n"
        "and put it in .env as SECRET_KEY=<the generated value>."
    )
    # Fallback so the app still runs in local dev without a .env file, but
    # this changes every restart -- anyone logged in gets logged out, and
    # it must never be relied on outside of a throwaway local session.
    import secrets
    SECRET_KEY = secrets.token_hex(32)
