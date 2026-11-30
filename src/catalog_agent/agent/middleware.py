"""Catches add_to_shortlist calls with ids search never returned, before any tool runs."""

import logging
import time

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, SystemMessage

log = logging.getLogger("catalog_agent.middleware")


def _unseen_ids(response: ModelResponse, seen: set[str]) -> list[str]:
    ids = [
        item.get("product_id")
        for msg in response.result
        if isinstance(msg, AIMessage)
        for call in msg.tool_calls
        if call["name"] == "add_to_shortlist"
        for item in call["args"].get("items") or []
        if isinstance(item, dict)
    ]
    return list(dict.fromkeys(i for i in ids if i not in seen))


def _tool_names(response: ModelResponse) -> list[str]:
    return [c["name"] for m in response.result if isinstance(m, AIMessage) for c in m.tool_calls]


class ShortlistGuardMiddleware(AgentMiddleware):
    async def awrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        start = time.perf_counter()
        response = await handler(request)
        ids = _unseen_ids(response, set(request.state.get("seen_product_ids", [])))
        if ids:
            note = SystemMessage(
                f"Product ids {ids} were never returned by search_products in this conversation. "
                "Call search_products first; do not invent ids."
            )
            response = await handler(request.override(messages=request.messages + [note]))
        log.info(
            "model call latency_ms=%d tool_calls=%s guard_triggered=%s",
            (time.perf_counter() - start) * 1000, _tool_names(response), bool(ids),
        )
        return response
