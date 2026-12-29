"""Diagnostic script to verify Gemini API key and configured models using x-goog-api-key header.

Never prints or logs the API key.
Usage:
  backend\\.venv\\Scripts\\python.exe scripts/check_gemini.py
"""

from __future__ import annotations

import sys
import httpx
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings, is_placeholder_value
from app.llm.base import (
    LLMError,
    LLMInvalidKeyError,
    LLMModelNotFoundError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.gemini import GeminiProvider


def main() -> int:
    cfg = Settings()
    key = cfg.gemini_api_key.strip()
    if is_placeholder_value(key):
        print("GEMINI_API_KEY: Not configured (missing or placeholder value).")
        return 1

    print("GEMINI_API_KEY: Present (redacted)")
    if "--list-models" in sys.argv:
        try:
            with httpx.Client(timeout=10) as client:
                token = None
                while True:
                    params = {"pageSize": 100}
                    if token:
                        params["pageToken"] = token
                    response = client.get("https://generativelanguage.googleapis.com/v1beta/models", params=params,
                                          headers={"x-goog-api-key": key})
                    if response.status_code != 200:
                        print(f"Model listing failed: HTTP {response.status_code}. Check credentials/project.")
                        return 1
                    data = response.json()
                    for model in data.get("models", []):
                        if "generateContent" in model.get("supportedGenerationMethods", []):
                            print(model["name"].removeprefix("models/"))
                    token = data.get("nextPageToken")
                    if not token:
                        break
            print("Confirm free-tier eligibility and quota in AI Studio before selecting a model.")
            return 0
        except (httpx.HTTPError, ValueError):
            print("Unable to list models: network or response error.")
            return 1
    slots = [
        ("GEMINI_MODEL", cfg.gemini_model.strip()),
        ("GEMINI_FALLBACK_MODEL", cfg.gemini_fallback_model.strip()),
        ("GEMINI_FALLBACK_MODEL_2", cfg.gemini_fallback_model_2.strip()),
    ]

    any_working = False
    for env_name, model in slots:
        if is_placeholder_value(model):
            print(f"- {env_name}: Not configured (empty or placeholder)")
            continue
        prov = GeminiProvider(api_key=key, model=model, max_retries=1, timeout_seconds=12.0)
        try:
            resp = prov.ping(timeout_seconds=12.0)
            print(f"- {env_name} ({model}): HEALTHY")
            any_working = True
        except LLMInvalidKeyError:
            print(f"- {env_name} ({model}): INVALID KEY — {LLMInvalidKeyError.user_message}")
            return 1
        except LLMModelNotFoundError:
            print(f"- {env_name} ({model}): NOT FOUND — {LLMModelNotFoundError.user_message}")
        except LLMRateLimitError:
            print(f"- {env_name} ({model}): RATE LIMITED — {LLMRateLimitError.user_message}")
        except LLMTimeoutError:
            print(f"- {env_name} ({model}): TIMEOUT — {LLMTimeoutError.user_message}")
        except LLMError as exc:
            print(f"- {env_name} ({model}): ERROR — {exc}")

    return 0 if any_working else 1


if __name__ == "__main__":
    raise SystemExit(main())
