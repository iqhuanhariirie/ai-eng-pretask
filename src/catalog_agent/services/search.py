"""Hybrid search: merges keyword and semantic legs (spec 5.4) and decides the outcome."""

import logging
from dataclasses import dataclass
from typing import Literal

import openai

from catalog_agent.services.embeddings import EmbeddingStore, EmbeddingUnavailable, cosine, product_text
from catalog_agent.services.keyword import is_exact, keyword_scores

log = logging.getLogger("catalog_agent.search")

Status = Literal["selected", "needs_clarification", "no_results"]


@dataclass(frozen=True)
class ScoringConfig:
    w_sem: float = 0.6
    w_kw: float = 0.4
    exact_bonus: float = 0.35
    agree_bonus: float = 0.10
    k_agree: int = 5
    s_floor: float = 0.20
    s_ceil: float = 0.65
    t_auto: float = 0.80
    margin: float = 0.15
    t_min: float = 0.20  # was 0.35; lowered after the eval (scripts/run_eval.py)
    max_choices: int = 5


@dataclass
class Scored:
    product: dict
    score: float
    sem: float
    kw: float
    exact: str | None
    agreed: bool


@dataclass
class SearchOutcome:
    status: Status
    ranked: list[Scored]
    semantic_available: bool


def _top_k(values: dict[str, float], k: int) -> set[str]:
    """Ids of the k highest positive values; ties broken by id so the set is deterministic."""
    return {i for i, _ in sorted(((i, v) for i, v in values.items() if v > 0), key=lambda x: (-x[1], x[0]))[:k]}


class HybridSearch:
    def __init__(self, products: list[dict], store: EmbeddingStore, config: ScoringConfig = ScoringConfig()):
        self.products, self.store, self.config = products, store, config
        self._by_id = {p["id"].lower(): p for p in products}
        missing = [p["id"] for p in products if store.get_cached(product_text(p)) is None]
        if missing:
            # Missing vectors silently score S = 0, which skews every ranking; make it visible.
            log.warning("%d product vector(s) missing from the embedding cache: %s", len(missing), ", ".join(missing[:10]))

    async def asearch(self, query: str) -> SearchOutcome:
        # An exact product id is a primary-key lookup, not a ranking problem.
        hit = self._by_id.get(query.strip().lower())
        if hit:
            return SearchOutcome("selected", [Scored(hit, 1.0, 0.0, 1.0, "id", False)], semantic_available=True)
        try:
            [query_vec] = await self.store.aembed([query])
        except (EmbeddingUnavailable, openai.OpenAIError):
            query_vec = None
        ranked = self.rank(query, query_vec)
        status = self.decide(ranked)
        shown = [s for s in ranked if s.score >= self.config.t_min][: self.config.max_choices]
        return SearchOutcome(status, shown, semantic_available=query_vec is not None)

    def rank(self, query: str, query_vec: list[float] | None) -> list[Scored]:
        """Score every product; query_vec None means semantic is unavailable (S = 0, w_kw = 1)."""
        c = self.config
        kw = keyword_scores(query, self.products)
        sem = {}
        if query_vec is not None:
            for p in self.products:
                vec = self.store.get_cached(product_text(p))
                cos = cosine(query_vec, vec) if vec is not None else 0.0
                sem[p["id"]] = min(max((cos - c.s_floor) / (c.s_ceil - c.s_floor), 0.0), 1.0)
        w_sem, w_kw = (c.w_sem, c.w_kw) if query_vec is not None else (0.0, 1.0)
        # S == 0 never counts toward agreement, so keyword-only mode gets no agree bonus.
        agree = _top_k(sem, c.k_agree) & _top_k(kw, c.k_agree)

        ranked = []
        for p in self.products:
            s, k, exact = sem.get(p["id"], 0.0), kw.get(p["id"], 0.0), is_exact(query, p)
            agreed = p["id"] in agree
            score = w_sem * s + w_kw * k + (c.exact_bonus if exact else 0.0) + (c.agree_bonus if agreed else 0.0)
            ranked.append(Scored(p, score, s, k, exact, agreed))
        tier = {"code": 0, "name": 1}
        ranked.sort(key=lambda x: (-x.score, tier.get(x.exact, 2), x.product["id"]))
        return ranked

    def decide(self, ranked: list[Scored]) -> Status:
        c = self.config
        if not ranked or ranked[0].score < c.t_min:
            return "no_results"
        top = ranked[0].score
        if top >= c.t_auto and (len(ranked) == 1 or top - ranked[1].score >= c.margin):
            return "selected"
        return "needs_clarification"
