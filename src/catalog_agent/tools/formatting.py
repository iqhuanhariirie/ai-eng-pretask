"""Keep every tool result within the 2,000-character serialized budget."""

import json
import re

MAX_CHARS = 2000

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def size(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False))


def fit_budget(payload: dict, max_chars: int = MAX_CHARS) -> dict:
    """Trim the description at a sentence boundary, then trailing items, until it fits."""
    if size(payload) <= max_chars:
        return payload
    out = dict(payload)

    if out.get("description"):
        sentences = _SENTENCE_END.split(out["description"])
        out["description_truncated"] = True
        while sentences:
            sentences.pop()
            out["description"] = " ".join(sentences)
            if size(out) <= max_chars:
                break

    if size(out) > max_chars and out.get("items"):
        items = list(out["items"])
        total = len(items)
        while items and size(out) > max_chars:
            items.pop()
            out["items"] = items
            out["omitted"] = total - len(items)

    assert size(out) <= max_chars, f"payload still {size(out)} chars after trimming"
    return out
