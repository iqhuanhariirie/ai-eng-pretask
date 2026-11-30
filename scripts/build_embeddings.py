"""Embed every product text and eval query, then write the committed cache."""
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from catalog import CatalogService
from catalog_agent.services.embeddings import EmbeddingStore, product_text


async def main() -> None:
    load_dotenv()
    texts = [product_text(p) for p in CatalogService().all_products()]
    texts += [q["query"] for q in json.loads(Path("eval/queries.json").read_text(encoding="utf-8"))]
    store = EmbeddingStore()
    await store.aembed(texts)
    store.save()
    print(f"cached {len(set(texts))} vectors")


if __name__ == "__main__":
    asyncio.run(main())
