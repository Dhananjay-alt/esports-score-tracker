"""Screenshot extraction via Groq vision.

Reads a BGMI match-ranking screenshot and returns the squads as structured JSON,
validated against the extraction contract. The model is asked for strict JSON
(temperature 0, JSON response format); the parser additionally strips stray
markdown fences, and the call is retried once on invalid/garbled output.
"""

import base64
import json

import httpx
from pydantic import ValidationError

from app.config import settings
from app.schemas import ExtractionResult

EXTRACTION_PROMPT = """You are reading a BGMI (battle-royale) match-RANKING screen.

The screen shows squads as clusters of up to 4 players. Each squad cluster has a
placement rank (a number, sometimes shown as a medal for #1), and each player has
a finishes count shown as "N finish" or "N finishes" next to their name. There are
NO team names on this screen — only in-game names (IGNs).

Return ONLY a JSON object, no prose, no markdown code fences, in EXACTLY this shape:
{
  "match_screen": "ranking",
  "squads": [
    {
      "placement": 1,
      "players": [
        {"ign": "LEGEND艾Aakash", "finishes": 1},
        {"ign": "TG·Maverick", "finishes": 9}
      ]
    }
  ]
}

Rules:
- Preserve the up-to-4-player grouping per squad exactly as visually clustered.
- Transcribe IGNs CHARACTER-FOR-CHARACTER, including clan tags, accents, CJK
  characters, Devanagari, and special symbols. Do NOT clean up, romanize, or
  translate names.
- "finishes" is the integer next to each player. If it is unreadable, use null —
  never guess a number.
- Do NOT compute team totals; just report per-player finishes.
- Include every squad visible on screen, with its placement number.
- If a squad has fewer than 4 visible players (cut off by scrolling), include only
  the visible players together with the visible placement.
"""

# Map our stored extensions to a MIME type for the data URL.
_MIME_BY_EXT = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}


class ExtractionError(RuntimeError):
    pass


def content_type_for_key(key: str) -> str:
    ext = key.rsplit(".", 1)[-1].lower() if "." in key else ""
    return _MIME_BY_EXT.get(ext, "image/png")


def _strip_fences(text: str) -> str:
    """Defensively remove ```json ... ``` fences and surrounding prose."""
    t = text.strip()
    if t.startswith("```"):
        # drop the first fence line (``` or ```json) and any trailing fence
        t = t.split("\n", 1)[1] if "\n" in t else t
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    # If there is still leading/trailing prose, isolate the outermost JSON object.
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end != -1 and end > start:
        t = t[start : end + 1]
    return t.strip()


def _call_groq(image_data_url: str) -> str:
    if not settings.groq_api_key:
        raise ExtractionError("GROQ_API_KEY is not configured")

    payload = {
        "model": settings.groq_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {"type": "image_url", "image_url": {"url": image_data_url}},
                ],
            }
        ],
    }
    resp = httpx.post(
        f"{settings.groq_base_url}/chat/completions",
        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
        json=payload,
        timeout=90.0,
    )
    if resp.status_code != 200:
        raise ExtractionError(f"Groq API error ({resp.status_code}): {resp.text}")
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise ExtractionError(f"Unexpected Groq response shape: {data}") from e


def _parse_and_validate(raw: str) -> ExtractionResult:
    cleaned = _strip_fences(raw)
    obj = json.loads(cleaned)  # raises JSONDecodeError on garbage
    return ExtractionResult.model_validate(obj)


def extract_squads(image_bytes: bytes, content_type: str) -> ExtractionResult:
    """Extract squads from one screenshot, retrying once on invalid JSON."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    data_url = f"data:{content_type};base64,{b64}"

    last_error: Exception | None = None
    for _ in range(2):  # one initial attempt + one retry
        raw = _call_groq(data_url)
        try:
            return _parse_and_validate(raw)
        except (json.JSONDecodeError, ValidationError) as e:
            last_error = e
    raise ExtractionError(f"Model returned invalid JSON after retry: {last_error}")
