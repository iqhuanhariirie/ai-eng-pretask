import hashlib
import json
import os
from pathlib import Path

import numpy as np
from openai import AsyncOpenAI

MODEL = "text-embedding-3-small"
CACHE_PATH = Path(__file__).resolve().parents[3] / "cache" / "embeddings.json"


class EmbeddingUnavailable(RuntimeError):
    """A text is not in the cache and no OpenAI client is configured."""


def product_text(p: dict) -> str:
    return f"{p['name']} | {p['code'].strip()} | {p['category']} | {p['description'][:500]}"


def _key(text: str) -> str:
    return hashlib.sha256(f"{MODEL}\n{text}".encode()).hexdigest()


def cosine(a, b) -> float:
    a, b = np.asarray(a), np.asarray(b)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


class EmbeddingStore:
    def __init__(self, path: Path = CACHE_PATH, client: AsyncOpenAI | None = None):
        self.path = Path(path)
        self._cache: dict[str, list[float]] = (
            json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        )
        # No key means offline mode: cached texts still work, misses raise.
        if client is None and os.environ.get("OPENAI_API_KEY"):
            # Fail fast so a network stall falls back to keyword search instead of hanging a turn.
            client = AsyncOpenAI(timeout=10, max_retries=1)
        self.client = client

    def get_cached(self, text: str) -> list[float] | None:
        return self._cache.get(_key(text))

    async def aembed(self, texts: list[str]) -> list[list[float]]:
        misses = list(dict.fromkeys(t for t in texts if self.get_cached(t) is None))
        if misses:
            if self.client is None:
                raise EmbeddingUnavailable(f"{len(misses)} text(s) not cached and OPENAI_API_KEY is not set")
            resp = await self.client.embeddings.create(model=MODEL, input=misses)
            for text, item in zip(misses, resp.data):
                self._cache[_key(text)] = item.embedding
        return [self._cache[_key(t)] for t in texts]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._cache), encoding="utf-8")
