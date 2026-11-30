"""Keyword leg of hybrid search: scores products on name and code only."""

from typing import Literal

from catalog_agent.services.normalize import compact, normalize, tokens


def keyword_scores(query: str, products: list[dict]) -> dict[str, float]:
    """K in [0, 1] per product id; ids with K == 0 are omitted."""
    q_tokens = tokens(query)
    q_compact = compact(query)
    scores = {}
    for p in products:
        name, code = p["name"], p["code"]
        p_tokens = set(tokens(name + " " + code))
        p_compact = compact(name + code)
        hits = sum(1 for t in q_tokens if t in p_tokens or (len(t) >= 3 and t in p_compact))
        k = hits / len(q_tokens) if q_tokens else 0.0
        if len(q_compact) >= 3 and (q_compact in compact(name) or q_compact in compact(code)):
            k = max(k, 0.9)
        if k > 0:
            scores[p["id"]] = k
    return scores


def is_exact(query: str, product: dict) -> Literal["code", "name", None]:
    q = normalize(query)
    if q == normalize(product["code"]):
        return "code"
    if q == normalize(product["name"]):
        return "name"
    return None
