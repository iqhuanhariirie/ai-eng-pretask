import pytest

from catalog_agent.services.embeddings import EmbeddingUnavailable


class FakeStore:
    """Stands in for EmbeddingStore: hand-set vectors per text, no network."""

    def __init__(self, vectors: dict[str, list[float]], default: list[float] | None = None, raise_on_miss: bool = False):
        self.vectors, self.default, self.raise_on_miss = vectors, default, raise_on_miss

    def get_cached(self, text: str) -> list[float] | None:
        return self.vectors.get(text, self.default)

    async def aembed(self, texts: list[str]) -> list[list[float]]:
        if self.raise_on_miss and any(t not in self.vectors for t in texts):
            raise EmbeddingUnavailable("fake miss")
        return [self.vectors.get(t, self.default) for t in texts]


@pytest.fixture
def fake_store():
    """Factory: fake_store(vectors, default=..., raise_on_miss=...)."""
    return FakeStore
