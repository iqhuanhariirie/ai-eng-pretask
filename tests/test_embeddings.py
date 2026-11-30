import os
from types import SimpleNamespace

import pytest

from catalog import CatalogService
from catalog_agent.services.embeddings import (
    EmbeddingStore,
    EmbeddingUnavailable,
    cosine,
    product_text,
)


class FakeClient:
    """Stands in for AsyncOpenAI: deterministic vectors, counts calls."""

    def __init__(self):
        self.calls = 0
        self.embeddings = SimpleNamespace(create=self._create)

    async def _create(self, model, input):
        self.calls += 1
        return SimpleNamespace(data=[SimpleNamespace(embedding=[float(len(t)), 1.0]) for t in input])


async def test_cache_hit_skips_client(tmp_path):
    client = FakeClient()
    store = EmbeddingStore(tmp_path / "e.json", client=client)
    first = await store.aembed(["gate valve"])
    second = await store.aembed(["gate valve"])
    assert first == second == [[10.0, 1.0]]
    assert client.calls == 1


async def test_cache_persists(tmp_path):
    path = tmp_path / "e.json"
    store = EmbeddingStore(path, client=FakeClient())
    await store.aembed(["gate valve"])
    store.save()
    assert EmbeddingStore(path).get_cached("gate valve") == [10.0, 1.0]


async def test_miss_without_client_raises(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(EmbeddingUnavailable):
        await EmbeddingStore(tmp_path / "e.json").aembed(["gate valve"])


def test_product_text_truncates_description():
    assert len(product_text(CatalogService().get_product("P-0061"))) < 700


def test_cosine():
    assert cosine([1.0, 0.0], [2.0, 0.0]) == pytest.approx(1.0)
    assert cosine([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_suite_runs_offline_even_with_keys_exported():
    # conftest's autouse fixture strips the keys, so no test can build a real client.
    assert "OPENAI_API_KEY" not in os.environ and "DEEPSEEK_API_KEY" not in os.environ
    assert EmbeddingStore(client=None).client is None


def test_paths_do_not_depend_on_working_directory():
    from catalog_agent.services.embeddings import CACHE_PATH
    from scripts.run_eval import QUERIES_PATH, REPORT_PATH

    assert CACHE_PATH.is_absolute() and CACHE_PATH.exists()
    assert QUERIES_PATH.is_absolute() and QUERIES_PATH.exists() and REPORT_PATH.is_absolute()


def test_live_client_has_short_timeout(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-called")
    client = EmbeddingStore().client
    assert client.timeout == 10 and client.max_retries == 1
