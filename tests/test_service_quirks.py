"""Observed CatalogService behaviour. Each test pins a quirk reported in write-up Q2."""

import inspect
import json
from pathlib import Path

import pytest

from catalog import CatalogService, ProductNotFound

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def svc():
    return CatalogService()


def test_service_quirk_category_filter_ignored(svc):
    # category filters a candidate list that is never used; ranking runs over the full catalog
    rows = svc.search("cable", category="Plumbing", limit=5)
    assert rows and all(r["category"] == "Cables & Wiring" for r in rows)


def test_service_quirk_legacy_offset_clamps():
    # legacy mode clamps an out-of-range page to the last page instead of returning []
    legacy = CatalogService(page_mode="legacy")
    last_page = legacy.search("cable", limit=5, offset=10)
    assert last_page
    assert legacy.search("cable", limit=5, offset=100) == last_page
    assert CatalogService().search("cable", limit=5, offset=100) == []


def test_service_quirk_search_async_is_sync_under_the_hood():
    src = inspect.getsource(CatalogService.search_async)
    assert "asyncio.sleep(0)" in src and "self.search(" in src


@pytest.mark.parametrize(
    "pid,check",
    [
        ("P-0011", lambda p: p["code"] == "CBL-PVC-25 "),  # trailing space
        ("P-0024", lambda p: "\u2013" in p["code"]),  # en dash in SKU
        ("P-0055", lambda p: p["code"] == "Multi Purpose Lubricant Spray"),  # name in code field
        ("P-0031", lambda p: p["code"] == "sw-2g-13a"),  # lowercase SKU
        ("P-0053", lambda p: p["price"] is None),
        ("P-0008", lambda p: p["stock"] is None),
        ("P-0028", lambda p: p["stock"] == 0),
        ("P-0061", lambda p: len(p["description"]) > 2000),
    ],
)
def test_service_quirk_data(svc, pid, check):
    assert check(svc.get_product(pid))


def test_service_quirk_category_near_duplicates(svc):
    assert {"Electrical", "Electricals"} <= set(svc.list_categories())


def test_get_product_raises_not_found(svc):
    with pytest.raises(ProductNotFound):
        svc.get_product("P-9999")


def test_baseline_scores_10_of_20(svc):
    queries = json.loads((ROOT / "eval/queries.json").read_text(encoding="utf-8"))
    assert len(queries) == 20
    hits = sum(
        1
        for q in queries
        if (top := svc.search(q["query"], limit=1)) and top[0]["id"] == q["expected_id"]
    )
    assert hits == 10
