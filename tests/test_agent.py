"""Agent wiring with a scripted fake model: no network."""

import logging

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from catalog import CatalogService
from catalog_agent.agent.agent import build_agent
from catalog_agent.services.embeddings import EmbeddingStore
from catalog_agent.services.search import HybridSearch


class ScriptedModel(GenericFakeChatModel):
    calls: int = 0

    def bind_tools(self, tools, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls += 1
        return super()._generate(messages, stop, run_manager, **kwargs)


def tool_call(name: str, n: int, **args) -> dict:
    return {"name": name, "args": args, "id": f"c{n}", "type": "tool_call"}


def ai(*calls) -> AIMessage:
    return AIMessage(content="", tool_calls=list(calls))


@pytest.fixture(scope="module")
def search():
    search = HybridSearch(CatalogService().all_products(), EmbeddingStore(client=None))
    assert search.store.client is None
    return search


def make(search, script):
    model = ScriptedModel(messages=iter(script))
    return build_agent(model=model, search=search), model


async def run(agent, text, thread="t"):
    return await agent.ainvoke({"messages": [HumanMessage(text)]}, {"configurable": {"thread_id": thread}})


def add(n, pid, qty):
    return tool_call("add_to_shortlist", n, items=[{"product_id": pid, "quantity": qty}])


async def test_agent_adds_after_search_and_merges(search):
    agent, _ = make(search, [
        ai(tool_call("search_products", 1, query="FST-HB-M12X50")),
        ai(add(2, "P-0001", 2)),
        ai(add(3, "P-0001", 3)),
        ai(tool_call("get_shortlist", 4)),
        AIMessage(content="Done."),
    ])
    state = await run(agent, "add 2 then 3 of FST-HB-M12X50")
    assert [(i["product_id"], i["quantity"]) for i in state["shortlist"]] == [("P-0001", 5)]


async def test_guard_retries_on_invented_id(search, caplog):
    agent, model = make(search, [
        ai(add(1, "P-0004", 1)),  # never searched: guard must reject before the tool runs
        ai(tool_call("search_products", 2, query="FST-HB-M12X50")),
        AIMessage(content="Found it."),
    ])
    with caplog.at_level(logging.INFO, logger="catalog_agent.middleware"):
        state = await run(agent, "add a hex nut")
    assert model.calls == 3  # invented-id call + its retry, then the final answer
    assert not state.get("shortlist")
    names = [c["name"] for m in state["messages"] if isinstance(m, AIMessage) for c in m.tool_calls]
    assert names == ["search_products"]
    assert any(r.name == "catalog_agent.middleware" and "guard_triggered=True" in r.getMessage() for r in caplog.records)


async def test_state_persists_across_turns(search):
    agent, _ = make(search, [
        ai(tool_call("search_products", 1, query="FST-HB-M12X50")),
        ai(add(2, "P-0001", 2)),
        AIMessage(content="Added."),
        ai(add(3, "P-0001", 4)),
        AIMessage(content="Added more."),
    ])
    await run(agent, "add 2 hex bolts", thread="persist")
    state = await run(agent, "4 more", thread="persist")
    assert state["shortlist"][0]["quantity"] == 6


async def test_parallel_searches_in_one_turn(search):
    agent, _ = make(search, [
        ai(tool_call("search_products", 1, query="FST-HB-M12X50"), tool_call("search_products", 2, query="FST-HN-M12")),
        AIMessage(content="Both found."),
    ])
    state = await run(agent, "find both")
    assert state["selected_product"] is not None
    assert {"P-0001", "P-0004"} <= set(state["seen_product_ids"])
    results = [m.content for m in state["messages"] if isinstance(m, ToolMessage)]
    assert len(results) == 2 and all('"status": "selected"' in c for c in results)
