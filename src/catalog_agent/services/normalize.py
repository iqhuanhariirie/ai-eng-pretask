"""Text normalization shared by keyword matching."""

import re
import unicodedata

_DASHES = re.compile("[‐-―−]")


def normalize(text: str) -> str:
    text = _DASHES.sub("-", unicodedata.normalize("NFKC", text).lower())
    return " ".join(text.split())


def compact(text: str) -> str:
    return re.sub(r"[-/.\s]", "", normalize(text))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize(text))
