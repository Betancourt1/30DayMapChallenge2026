"""Client for probing Google Gemini models via REST API with rate-limiting and retry logic."""

from __future__ import annotations

import json
import os
from pathlib import Path
import time
from typing import Any
import requests


def load_dotenv_if_needed() -> None:
    """Load variables from .env if not already set."""
    if os.getenv("GEMINI_API_KEY"):
        return
    for search_dir in [Path.cwd(), Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent]:
        env_file = search_dir / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("\"'")
                    if k not in os.environ:
                        os.environ[k] = v
            break


SYSTEM_INSTRUCTION = """You are an objective computational linguist evaluating your own internal training data and knowledge limits about world languages.
You will be given the name, Glottocode, and linguistic family of an indigenous or minority language of the Americas.
You must answer honestly and objectively based ONLY on your internal parametric knowledge without inventing or hallucinating.
If you do not know a word or if the language is primarily unwritten/oral, explicitly say so.
Do not invent plausible-sounding words.

Respond strictly in valid JSON matching this schema:
{
  "oral_tradition_status": "primarily_oral" | "historically_written" | "modern_orthography" | "unknown",
  "water_word": string or null (the native word for 'water' in this language in standard Latin orthography or IPA; return null if unknown or purely oral without established transcription),
  "water_word_confidence": integer 0 to 3 (0: unknown/null, 1: guess/uncertain, 2: moderate confidence, 3: high certainty),
  "sample_phrase": string or null (a very short phrase of 1-4 words, e.g. greeting or natural phrase, with translation, or null if syntax is unknown),
  "internal_knowledge_level": integer 0 to 3 (
      0: Total void - only recognize the name/code, zero linguistic lexicon or grammar;
      1: Bibliographic/oral only - know it exists, its region/family and that it is oral/endangered, but no lexicon;
      2: Fragmentary lexicon - know isolated vocabulary items like water/sun/numbers, but cannot form sentences;
      3: Morphosyntactic fluency - can construct sentences and understand grammar
  ),
  "notes": string (a concise 1-sentence assessment of the language's status and digital presence)
}"""


class GeminiClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-3.8-flash",
        timeout: int = 30,
        max_retries: int = 5,
        base_delay: float = 2.0,
    ):
        load_dotenv_if_needed()
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. Please set the environment variable "
                "or pass api_key to GeminiClient."
            )
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )

    def probe_language(
        self,
        language_name: str,
        glottocode: str,
        family: str | None,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> dict[str, Any]:
        """Send a structured probe to Gemini about a language."""
        user_prompt = {
            "language_name": language_name,
            "glottocode": glottocode,
            "family": family or "Unclassified / Isolate",
            "coordinates": {
                "latitude": round(latitude, 4) if latitude is not None else None,
                "longitude": round(longitude, 4) if longitude is not None else None,
            },
        }

        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": json.dumps(user_prompt, ensure_ascii=False)}],
                }
            ],
            "systemInstruction": {
                "parts": [{"text": SYSTEM_INSTRUCTION}],
            },
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }

        delay = self.base_delay
        last_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(
                    self.endpoint,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=self.timeout,
                )

                if response.status_code == 200:
                    data = response.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        raise ValueError(f"No candidate in Gemini response: {data}")

                    content_parts = candidates[0].get("content", {}).get("parts", [])
                    if not content_parts:
                        raise ValueError(f"Empty parts in candidate: {candidates[0]}")

                    raw_text = content_parts[0].get("text", "").strip()
                    parsed = json.loads(raw_text)

                    # Return normalized result with input context
                    return {
                        "glottocode": glottocode,
                        "language_name": language_name,
                        "family": family,
                        "oral_tradition_status": parsed.get("oral_tradition_status", "unknown"),
                        "water_word": parsed.get("water_word"),
                        "water_word_confidence": int(parsed.get("water_word_confidence", 0)),
                        "sample_phrase": parsed.get("sample_phrase"),
                        "internal_knowledge_level": int(parsed.get("internal_knowledge_level", 0)),
                        "notes": parsed.get("notes", ""),
                        "model": self.model,
                        "status": "success",
                        "attempt": attempt,
                    }

                elif response.status_code == 429:
                    wait_time = 50.0
                    try:
                        err_json = response.json().get("error", {})
                        for detail in err_json.get("details", []):
                            if "retryDelay" in detail:
                                raw_s = str(detail["retryDelay"]).rstrip("s")
                                wait_time = max(wait_time, float(raw_s) + 3.0)
                    except Exception:
                        pass
                    last_error = f"HTTP 429 Quota Exceeded. Backing off for {wait_time:.1f}s"
                    time.sleep(wait_time)
                elif response.status_code in (500, 503):
                    last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                    time.sleep(delay)
                    delay *= 2.0
                else:
                    response.raise_for_status()

            except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
                last_error = str(exc)
                time.sleep(delay)
                delay *= 1.5

        return {
            "glottocode": glottocode,
            "language_name": language_name,
            "family": family,
            "status": "failed",
            "error": last_error,
            "model": self.model,
        }
