import operator
from typing import Any, Dict, List, Optional

from langchain.agents import AgentState as _BaseAgentState
from typing_extensions import Annotated, NotRequired

REPLACE_KEY = "__replace__"


def replace_signal(items: list[dict]) -> dict:
    return {REPLACE_KEY: True, "items": items}


def add_shortlist_items(current: list[dict] | None, update: list[dict] | dict | None) -> list[dict]:
    """Merge shortlist items by product_id (quantities summed, first-seen order kept).

    A replace_signal(...) update discards the current list and merges its items onto an empty one.
    """
    if isinstance(update, dict) and update.get(REPLACE_KEY):
        current, update = [], update["items"]
    merged: dict[str, dict] = {i["product_id"]: dict(i) for i in current or []}
    for i in update or []:
        if i["product_id"] in merged:
            merged[i["product_id"]]["quantity"] += i["quantity"]
        else:
            merged[i["product_id"]] = dict(i)
    return list(merged.values())


def last_wins(a: Any, b: Any) -> Any:
    return b


class AgentState(_BaseAgentState):
    # Reducer needed: two parallel tool calls setting it would raise InvalidUpdateError.
    selected_product: NotRequired[Annotated[Optional[Dict[str, Any]], last_wins]]
    # Not Optional: langgraph stores an Optional channel's first write raw, skipping the reducer.
    shortlist: NotRequired[Annotated[List[Dict], add_shortlist_items]]
    seen_product_ids: NotRequired[Annotated[List[str], operator.add]]
