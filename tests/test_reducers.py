import copy
from typing import Annotated, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from typing_extensions import NotRequired, TypedDict

from catalog_agent.state.state import AgentState, add_shortlist_items, replace_signal


def item(pid: str, q: int = 1) -> dict:
    return {"product_id": pid, "name": f"N{pid}", "code": f"C{pid}", "unit_price": 1.5,
            "currency": "MYR", "uom": "pcs", "quantity": q}


def ids(items: list[dict]) -> list[str]:
    return [i["product_id"] for i in items]


def test_append_new():
    assert add_shortlist_items([], [item("a")]) == [item("a")]


def test_none_current():
    assert add_shortlist_items(None, [item("a")]) == [item("a")]


def test_sum_existing():
    assert add_shortlist_items([item("a", 2)], [item("a", 3)])[0]["quantity"] == 5


def test_dup_within_update():
    assert add_shortlist_items([], [item("a", 2), item("a", 3)]) == [item("a", 5)]


def test_order_preserved():
    out = add_shortlist_items([item("a"), item("b")], [item("c"), item("a")])
    assert ids(out) == ["a", "b", "c"]


def test_replace_resets():
    assert add_shortlist_items([item("a"), item("b")], replace_signal([item("c")])) == [item("c")]


def test_replace_empty_clears():
    assert add_shortlist_items([item("a")], replace_signal([])) == []


def test_no_mutation():
    current, update = [item("a", 2)], [item("a", 3), item("b")]
    before_c, before_u = copy.deepcopy(current), copy.deepcopy(update)
    add_shortlist_items(current, update)
    assert current == before_c and update == before_u


def run_one(update: dict, schema=AgentState) -> dict:
    g = StateGraph(schema)
    g.add_node("n", lambda s: update)
    g.add_edge(START, "n")
    g.add_edge("n", END)
    return g.compile().invoke({"messages": []})


def test_graph_first_write_batch_dup_merged():
    assert run_one({"shortlist": [item("a", 2), item("a", 3)]})["shortlist"] == [item("a", 5)]


def test_graph_first_write_replace_signal():
    assert run_one({"shortlist": replace_signal([])})["shortlist"] == []


def test_graph_parallel_selected_product():
    g = StateGraph(AgentState)
    g.add_node("x", lambda s: {"selected_product": {"product_id": "x"}})
    g.add_node("y", lambda s: {"selected_product": {"product_id": "y"}})
    for n in ("x", "y"):
        g.add_edge(START, n)
        g.add_edge(n, END)
    out = g.compile().invoke({"messages": []})  # no InvalidUpdateError
    assert out["selected_product"]["product_id"] in {"x", "y"}


class OptionalShortlistState(TypedDict):
    messages: list
    shortlist: NotRequired[Annotated[Optional[List[Dict]], add_shortlist_items]]


def test_optional_annotation_skips_reducer_on_first_write():
    # Evidence for write-up Q2: with Optional[...] langgraph stores the first write raw.
    signal = replace_signal([])
    assert run_one({"shortlist": signal}, OptionalShortlistState)["shortlist"] == signal
