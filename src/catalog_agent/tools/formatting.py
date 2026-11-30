"""Keep every tool result within the 2,000-character serialized budget."""

import json
import re

MAX_CHARS = 2000

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def size(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False))


def fit_budget(payload: dict, max_chars: int = MAX_CHARS) -> dict:
    """Trim the description at a sentence boundary, then trailing list entries, until it fits."""
    if size(payload) <= max_chars:
        return payload
    out = dict(payload)

    if out.get("description"):
        text = out["description"]
        sentences = _SENTENCE_END.split(text)
        out["description_truncated"] = True
        while sentences:
            sentences.pop()
            out["description"] = " ".join(sentences)
            if size(out) <= max_chars:
                break
        if not out["description"]:
            # No sentence fits: hard-cut instead. Each raw char serializes to >= 1 char, so this fits.
            out["description"] = text
            out["description"] = text[: max(len(text) - (size(out) - max_chars), 0)]

    # Then trailing entries of any list (items, added, rejected, warnings), longest list first.
    totals = {k: len(v) for k, v in out.items() if isinstance(v, list)}
    while size(out) > max_chars:
        key = max((k for k in totals if out[k]), key=lambda k: len(out[k]), default=None)
        if key is None:
            break
        out[key] = out[key][:-1]
        out["omitted" if key == "items" else f"omitted_{key}"] = totals[key] - len(out[key])

    assert size(out) <= max_chars, f"payload still {size(out)} chars after trimming"
    return out
