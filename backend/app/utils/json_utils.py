"""Safe JSON parsing helpers for model output."""

import json
import re
from typing import Any


_SMART_DOUBLE_QUOTES = str.maketrans({"\u201c": '"', "\u201d": '"'})
_SMART_SINGLE_QUOTES = str.maketrans({"\u2018": '"', "\u2019": '"'})
_TRAILING_COMMA = re.compile(r",\s*([}\]])")
_CODE_FENCE = re.compile(r"```(?:json)?\s*|```", re.IGNORECASE)


def safe_json_parse(text: str) -> dict[str, Any] | list[Any] | None:
    """Parse the first JSON object or array in text, returning None on failure."""
    if not isinstance(text, str) or not text.strip():
        return None

    candidate_text = _CODE_FENCE.sub("", text).translate(_SMART_DOUBLE_QUOTES)
    decoder = json.JSONDecoder()

    for normalized_text in (
        candidate_text,
        candidate_text.translate(_SMART_SINGLE_QUOTES),
    ):
        for index, character in enumerate(normalized_text):
            if character not in "[{":
                continue

            candidate = normalized_text[index:]
            for value in (candidate, _TRAILING_COMMA.sub(r"\1", candidate)):
                try:
                    parsed, _ = decoder.raw_decode(value)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, (dict, list)):
                    return parsed

    return None
