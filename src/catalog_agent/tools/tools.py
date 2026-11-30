"""The four tools the agent calls. Every payload goes through fit_budget before it is serialized."""

import json
import re
from typing import Annotated

from langchain.tools import InjectedState, InjectedToolCallId, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import Command
from pydantic import BaseModel

from catalog import CatalogService, ProductNotFound
from catalog_agent.services.search import HybridSearch
from catalog_agent.state.state import replace_signal
from catalog_agent.tools.formatting import fit_budget

MAX_QTY = 10_000
TIP = "Try a product code such as FST-HB-M12X50, or a simpler term."


class ShortlistRequest(BaseModel):
    product_id: str
    # float so 2.5 reaches our check and gets invalid_quantity instead of a pydantic error
    quantity: float


def _message(payload: dict, tool_call_id: str) -> ToolMessage:
    return ToolMessage(content=json.dumps(fit_budget(payload), ensure_ascii=False), tool_call_id=tool_call_id)


def _summary(p: dict) -> dict:
    return {k: p[k] for k in ("id", "name", "code", "price", "currency", "uom")}


def _dedupe_categories(categories: list[str]) -> list[str]:
    """Drop near-duplicates such as "Electricals" next to "Electrical" (first spelling wins)."""
    seen, out = set(), []
    for c in categories:
        key = c.casefold().rstrip("s")
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def build_tools(search: HybridSearch) -> list[BaseTool]:
    catalog = CatalogService()

    @tool
    async def search_products(query: str, tool_call_id: Annotated[str, InjectedToolCallId]) -> Command:
        """Find catalog products by name, code or description. Always search before adding to the shortlist."""
        update: dict = {}
        if not re.search(r"\w", query):
            payload = {"status": "error", "error": "invalid_query", "message": "The search query is empty. Ask the user what product they need."}
            return Command(update={"messages": [_message(payload, tool_call_id)]})

        outcome = await search.asearch(query)
        payload = {"status": outcome.status, "query": query}
        if outcome.status == "selected":
            top = outcome.ranked[0]
            payload["product"] = {**_summary(top.product), "score": round(top.score, 3)}
            update = {"selected_product": _summary(top.product), "seen_product_ids": [top.product["id"]]}
        elif outcome.status == "needs_clarification":
            n = len(outcome.ranked)
            if n == 1:
                p = outcome.ranked[0].product
                payload["question"] = f"Did you mean {p['name']} ({p['code']})?"
            else:
                payload["question"] = f"I found {n} products that could match '{query}'. Which one did you mean?"
            payload["choices"] = [{"n": i, **_summary(s.product)} for i, s in enumerate(outcome.ranked, 1)]
            names = [c["name"] for c in payload["choices"]]
            for c, s in zip(payload["choices"], outcome.ranked):
                if names.count(c["name"]) > 1:  # e.g. two "Cable Gland PG16" rows: nylon vs brass
                    c["detail"] = re.split(r"[,.;]", s.product["description"], maxsplit=1)[0].strip()[:60]
            update = {"seen_product_ids": [s.product["id"] for s in outcome.ranked]}
        else:
            payload["message"] = f"No products matched '{query}'."
            payload["suggestions"] = {"categories": _dedupe_categories(catalog.list_categories()), "tip": TIP}
        if not outcome.semantic_available:
            payload["semantic"] = "unavailable"
        return Command(update={**update, "messages": [_message(payload, tool_call_id)]})

    @tool
    def get_product_details(product_id: str, tool_call_id: Annotated[str, InjectedToolCallId]) -> Command | dict:
        """Full details (category, stock, description) for one product id returned by search_products."""
        try:
            p = catalog.get_product(product_id)
        except ProductNotFound:
            return fit_budget({
                "status": "error",
                "error": "product_not_found",
                "product_id": product_id,
                "message": f"No product has id '{product_id}'.",
                "suggestion": "Use search_products to find the right id.",
            })
        stock = {None: "unknown", 0: "out of stock"}.get(p["stock"], p["stock"])
        payload = {
            "status": "ok",
            "id": p["id"],
            "name": p["name"],
            "code": p["code"],
            "category": p["category"],
            "price": "price on request" if p["price"] is None else p["price"],
            "currency": p["currency"],
            "uom": p["uom"],
            "stock": stock,
            "description": p["description"],
        }
        return Command(update={
            "selected_product": _summary(p),
            "seen_product_ids": [p["id"]],
            "messages": [_message(payload, tool_call_id)],
        })

    @tool
    def add_to_shortlist(
        items: list[ShortlistRequest],
        tool_call_id: Annotated[str, InjectedToolCallId],
        state: Annotated[dict, InjectedState],
        replace: bool = False,
    ) -> Command:
        """Add products (ids from search_products) with whole-number quantities to the shortlist.

        Set replace=True only when the user wants to start over; replace=True with no items clears the list.
        """
        seen = set(state.get("seen_product_ids", []))
        valid, added, rejected, warnings = [], [], [], []
        for item in items:
            pid, qty = item.product_id, item.quantity

            def reject(error: str, message: str):
                rejected.append({"product_id": pid, "error": error, "message": message})

            # shortcut: stock and MAX_QTY checked per request, not against the summed shortlist; upgrade if orders are placed from it
            if not qty.is_integer() or not 1 <= qty <= MAX_QTY:
                reject("invalid_quantity", f"Quantity must be a whole number from 1 to {MAX_QTY:,}.")
                continue
            try:
                p = catalog.get_product(pid)
            except ProductNotFound:
                reject("product_not_found", f"No product has id '{pid}'. Use search_products to find it.")
                continue
            if pid not in seen:
                reject("not_from_search", f"'{pid}' has not been shown to the user yet. Search for it first.")
                continue
            qty = int(qty)
            if p["stock"] is None:
                warnings.append({"product_id": pid, "warning": "stock_unknown", "message": f"Stock for {p['name']} is unknown."})
            elif p["stock"] == 0:
                warnings.append({"product_id": pid, "warning": "out_of_stock", "message": f"{p['name']} is out of stock."})
            elif qty > p["stock"]:
                warnings.append({"product_id": pid, "warning": "exceeds_stock", "message": f"Only {p['stock']} {p['uom']} of {p['name']} in stock."})
            valid.append({
                "product_id": pid,
                "name": p["name"],
                "code": p["code"],
                "unit_price": p["price"],
                "currency": p["currency"],
                "uom": p["uom"],
                "quantity": qty,
            })
            added.append({"id": pid, "name": p["name"], "quantity": qty})

        status = "partial" if valid and rejected else "error" if rejected else "ok"
        payload = {"status": status, "added": added, "rejected": rejected, "warnings": warnings}
        update: dict = {"messages": [_message(payload, tool_call_id)]}
        # Only an explicit empty request clears; an all-rejected replace must not wipe the list over a typo.
        if replace and (valid or not items):
            update["shortlist"] = replace_signal(valid)
        elif valid:
            update["shortlist"] = valid
        return Command(update=update)

    @tool
    def get_shortlist(state: Annotated[dict, InjectedState]) -> dict:
        """Show the shortlist with line totals and a total per currency."""
        lines = state.get("shortlist") or []
        if not lines:
            return fit_budget({"status": "ok", "items": [], "message": "Your shortlist is empty."})
        items, totals, excluded = [], {}, []
        for line in lines:
            price = line["unit_price"]
            line_total = None if price is None else round(price * line["quantity"], 2)
            items.append({
                "id": line["product_id"],
                "name": line["name"],
                "quantity": line["quantity"],
                "uom": line["uom"],
                "unit_price": price,
                "line_total": line_total,
            })
            if line_total is None:
                excluded.append(line["name"])
            else:
                totals[line["currency"]] = round(totals.get(line["currency"], 0) + line_total, 2)
        payload = {"status": "ok", "items": items, "totals": totals, "excluded_from_total": excluded}
        if excluded:
            payload["note"] = "Items with price on request are not included in the totals."
        return fit_budget(payload)

    return [search_products, get_product_details, add_to_shortlist, get_shortlist]
