import json

import pytest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from catalog import CatalogService
from catalog_agent.services.embeddings import EmbeddingStore
from catalog_agent.services.search import HybridSearch
from catalog_agent.state.state import REPLACE_KEY
from catalog_agent.tools.formatting import MAX_CHARS
from catalog_agent.tools.tools import build_tools

OUTPUTS: list[str] = []  # every tool content seen, checked by the budget test at the end


@pytest.fixture(scope="module")
def tools():
    # Real cache, no client: eval queries embed offline, anything else falls back to keyword-only.
    search = HybridSearch(CatalogService().all_products(), EmbeddingStore(client=None))
    assert search.store.client is None
    return {t.name: t for t in build_tools(search)}


def call(name: str, **args) -> dict:
    return {"name": name, "args": args, "id": "t1", "type": "tool_call"}


def content(result) -> dict:
    """Payload of a tool result: ToolMessage inside a Command, or a bare ToolMessage."""
    msg = result.update["messages"][0] if isinstance(result, Command) else result
    assert isinstance(msg, ToolMessage) and msg.tool_call_id == "t1"
    OUTPUTS.append(msg.content)
    return json.loads(msg.content)


async def search(tools, query):
    result = await tools["search_products"].ainvoke(call("search_products", query=query))
    return result, content(result)


def details(tools, pid):
    result = tools["get_product_details"].invoke(call("get_product_details", product_id=pid))
    return result, content(result)


def add(tools, items, seen, replace=False):
    state = {"seen_product_ids": seen}
    result = tools["add_to_shortlist"].invoke(call("add_to_shortlist", items=items, state=state, replace=replace))
    return result, content(result)


def get_shortlist(tools, shortlist):
    return content(tools["get_shortlist"].invoke(call("get_shortlist", state={"shortlist": shortlist})))


# -- search_products --------------------------------------------------------


async def test_search_selected_sets_state(tools):
    result, payload = await search(tools, "FST-HB-M12X50")
    assert payload["status"] == "selected"
    assert payload["product"]["id"] == "P-0001"
    assert set(payload["product"]) == {"id", "name", "code", "price", "currency", "uom", "score"}
    assert result.update["selected_product"]["id"] == "P-0001"
    assert result.update["seen_product_ids"] == ["P-0001"]
    assert "semantic" not in payload


async def test_search_clarification_payload(tools):
    result, payload = await search(tools, "hex bolt m12 50")
    assert payload["status"] == "needs_clarification"
    n = len(payload["choices"])
    assert 1 < n <= 5
    assert payload["question"] == f"I found {n} products that could match 'hex bolt m12 50'. Which one did you mean?"
    assert [c["n"] for c in payload["choices"]] == list(range(1, n + 1))
    assert result.update["seen_product_ids"] == [c["id"] for c in payload["choices"]]
    assert "selected_product" not in result.update


async def test_search_single_candidate_asks_to_confirm(tools):
    _, payload = await search(tools, "fluorescent worker jacket")
    assert payload["status"] == "needs_clarification"
    [choice] = payload["choices"]
    assert payload["question"] == f"Did you mean {choice['name']} ({choice['code']})?"


async def test_search_no_results_suggests_deduped_categories(tools):
    result, payload = await search(tools, "elcb")
    assert payload["status"] == "no_results" and payload["message"]
    cats = payload["suggestions"]["categories"]
    assert "Electrical" in cats and "Electricals" not in cats
    assert payload["suggestions"]["tip"] == "Try a product code such as FST-HB-M12X50, or a simpler term."
    assert set(result.update) == {"messages"}


async def test_search_invalid_query(tools):
    _, payload = await search(tools, "  -- ")
    assert payload["status"] == "error" and payload["error"] == "invalid_query" and payload["message"]


async def test_search_flags_semantic_unavailable(tools):
    _, payload = await search(tools, "hex nut m12 zinc plated")  # not in cache, no client
    assert payload["semantic"] == "unavailable"


async def test_same_name_choices_get_a_detail(tools):
    _, payload = await search(tools, "brass cable gland pg16")
    assert payload["status"] == "needs_clarification"
    by_id = {c["id"]: c for c in payload["choices"]}
    assert by_id["P-0017"]["detail"] == "Nylon cable gland"
    assert by_id["P-0018"]["detail"] == "Brass cable gland"
    names = [c["name"] for c in payload["choices"]]
    assert all("detail" not in c for c in payload["choices"] if names.count(c["name"]) == 1)


# -- get_product_details ----------------------------------------------------


def test_details_ok_sets_state(tools):
    result, payload = details(tools, "P-0001")
    assert payload["status"] == "ok" and payload["code"] == "FST-HB-M12X50"
    assert payload["price"] == 1.85 and payload["stock"] == 420 and payload["category"] == "Fasteners"
    assert result.update["selected_product"]["id"] == "P-0001"
    assert result.update["seen_product_ids"] == ["P-0001"]


def test_details_not_found(tools):
    result, payload = details(tools, "P-9999")
    assert not isinstance(result, Command)
    assert payload == {
        "status": "error",
        "error": "product_not_found",
        "product_id": "P-9999",
        "message": payload["message"],
        "suggestion": "Use search_products to find the right id.",
    }


def test_details_p0061_under_budget(tools):
    result, payload = details(tools, "P-0061")
    assert len(result.update["messages"][0].content) <= MAX_CHARS
    assert payload["description_truncated"] is True


def test_details_null_price_and_stock(tools):
    assert details(tools, "P-0053")[1]["price"] == "price on request"
    assert details(tools, "P-0008")[1]["stock"] == "unknown"
    assert details(tools, "P-0028")[1]["stock"] == "out of stock"


# -- add_to_shortlist -------------------------------------------------------


@pytest.mark.parametrize("qty", [0, -2, 2.5, 20000])
def test_add_invalid_quantity_zero_negative_fraction(tools, qty):
    result, payload = add(tools, [{"product_id": "P-0001", "quantity": qty}], seen=["P-0001"])
    assert payload["status"] == "error"
    assert payload["rejected"][0]["error"] == "invalid_quantity"
    assert "shortlist" not in result.update


def test_add_not_from_search(tools):
    _, payload = add(tools, [{"product_id": "P-0004", "quantity": 1}], seen=["P-0001"])
    assert payload["rejected"][0]["error"] == "not_from_search"


def test_add_partial_batch(tools):
    items = [{"product_id": "P-0001", "quantity": 5}, {"product_id": "P-9999", "quantity": 1}]
    result, payload = add(tools, items, seen=["P-0001"])
    assert payload["status"] == "partial"
    assert payload["added"] == [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "quantity": 5}]
    assert payload["rejected"][0]["product_id"] == "P-9999"
    assert payload["rejected"][0]["error"] == "product_not_found"
    [line] = result.update["shortlist"]
    assert line["product_id"] == "P-0001" and line["quantity"] == 5 and line["unit_price"] == 1.85


def test_add_replace_sends_signal(tools):
    result, payload = add(tools, [{"product_id": "P-0001", "quantity": 1}], seen=["P-0001"], replace=True)
    assert payload["status"] == "ok"
    assert result.update["shortlist"][REPLACE_KEY] is True
    assert result.update["shortlist"]["items"][0]["product_id"] == "P-0001"


def test_add_replace_all_rejected_keeps_shortlist(tools):
    result, payload = add(tools, [{"product_id": "P-9999", "quantity": 1}], seen=["P-0001"], replace=True)
    assert payload["status"] == "error"
    assert "shortlist" not in result.update


def test_add_replace_empty_clears(tools):
    result, payload = add(tools, [], seen=[], replace=True)
    assert payload["status"] == "ok"
    assert result.update["shortlist"] == {REPLACE_KEY: True, "items": []}


@pytest.mark.parametrize(
    "pid,qty,warning",
    [("P-0001", 500, "exceeds_stock"), ("P-0028", 1, "out_of_stock"), ("P-0008", 1, "stock_unknown")],
)
def test_add_stock_warnings(tools, pid, qty, warning):
    result, payload = add(tools, [{"product_id": pid, "quantity": qty}], seen=[pid])
    assert payload["status"] == "ok"
    assert [w["warning"] for w in payload["warnings"]] == [warning]
    assert len(result.update["shortlist"]) == 1


# -- get_shortlist ----------------------------------------------------------


def _line(tools, pid, qty):
    result, _ = add(tools, [{"product_id": pid, "quantity": qty}], seen=[pid])
    return result.update["shortlist"][0]


def test_get_shortlist_totals_and_null_price(tools):
    payload = get_shortlist(tools, [_line(tools, "P-0001", 10), _line(tools, "P-0053", 1)])
    assert payload["status"] == "ok"
    assert payload["totals"] == {"MYR": 18.5}
    assert payload["excluded_from_total"] == ["Safety Boots Size 7"]
    assert payload["items"][0] == {
        "id": "P-0001", "name": "Hex Bolt M12 x 50mm", "quantity": 10, "uom": "PCS", "unit_price": 1.85, "line_total": 18.5,
    }
    assert payload["items"][1]["line_total"] is None
    assert payload["note"]


def test_get_shortlist_empty(tools):
    assert get_shortlist(tools, []) == {"status": "ok", "items": [], "message": "Your shortlist is empty."}


def test_add_30_rejected_fits_budget(tools):
    _, payload = add(tools, [{"product_id": f"P-{i:04d}", "quantity": 0} for i in range(1, 31)], seen=[])
    assert payload["status"] == "error"
    assert len(OUTPUTS[-1]) <= MAX_CHARS
    assert len(payload["rejected"]) + payload.get("omitted_rejected", 0) == 30


def test_add_30_valid_fits_budget(tools):
    ids = [p["id"] for p in CatalogService().all_products()[:30]]
    _, payload = add(tools, [{"product_id": i, "quantity": 1} for i in ids], seen=ids)
    assert payload["status"] == "ok"
    assert len(OUTPUTS[-1]) <= MAX_CHARS
    assert len(payload["added"]) + payload.get("omitted_added", 0) == 30


def test_all_tool_outputs_under_2000():
    # Runs last in this module: covers every payload the tests above produced.
    assert len(OUTPUTS) > 20
    assert all(len(c) <= MAX_CHARS for c in OUTPUTS)