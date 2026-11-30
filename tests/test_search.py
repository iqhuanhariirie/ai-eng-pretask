import pytest

from catalog import CatalogService
from catalog_agent.services.embeddings import product_text
from catalog_agent.services.search import HybridSearch, Scored, ScoringConfig

ALL = CatalogService().all_products()
BY_ID = {p["id"]: p for p in ALL}
Q = [1.0, 0.0]      # query direction
ORTH = [0.0, 1.0]   # cos 0 with Q, so S = 0


def _p(id, name, code):
    return {"id": id, "name": name, "code": code, "category": "Test", "description": ""}


def _scored(score):
    return Scored(product=_p("P-X", "x", "x"), score=score, sem=0.0, kw=0.0, exact=None, agreed=False)


async def test_exact_code_auto_selects(fake_store):
    store = fake_store({"FST-HB-M12X50": Q, product_text(BY_ID["P-0001"]): Q}, default=ORTH)
    out = await HybridSearch(ALL, store).asearch("FST-HB-M12X50")
    assert out.status == "selected"
    assert out.ranked[0].product["id"] == "P-0001"
    assert out.ranked[0].exact == "code"


@pytest.mark.parametrize("query,pid", [("P-0004", "P-0004"), (" p-0004 ", "P-0004"), ("0090012", "0090012")])
async def test_exact_product_id_selects_without_embedding(fake_store, query, pid):
    store = fake_store({}, raise_on_miss=True)  # an id lookup must not need the embedding API
    out = await HybridSearch(ALL, store).asearch(query)
    assert out.status == "selected"
    assert [s.product["id"] for s in out.ranked] == [pid]
    assert out.ranked[0].exact == "id"


async def test_unknown_id_falls_through_to_search(fake_store):
    out = await HybridSearch(ALL, fake_store({"P-9999": Q}, default=ORTH)).asearch("P-9999")
    assert out.status == "no_results"


async def test_close_scores_need_clarification(fake_store):
    vecs = {"cable gland pg16": Q} | {product_text(BY_ID[i]): Q for i in ("P-0017", "P-0018")}
    out = await HybridSearch(ALL, fake_store(vecs, default=ORTH)).asearch("cable gland pg16")
    assert out.status == "needs_clarification"
    ids = [s.product["id"] for s in out.ranked]
    assert len(ids) <= 5 and {"P-0017", "P-0018"} <= set(ids)
    assert all(s.score >= ScoringConfig().t_min for s in out.ranked)


async def test_nothing_above_t_min_is_no_results(fake_store):
    out = await HybridSearch(ALL, fake_store({"zzqq": ORTH}, default=Q)).asearch("zzqq")
    assert out.status == "no_results"
    assert out.ranked == []


def test_agree_bonus_applied_only_when_in_both_top_k(fake_store):
    a, b = _p("P-A", "alpha widget", "AW-1"), _p("P-B", "beta widget", "BW-1")
    # A: top semantic (S=1) and top keyword; B: keyword hit but S=0.
    store = fake_store({product_text(a): Q, product_text(b): ORTH})
    ranked = HybridSearch([a, b], store, ScoringConfig(k_agree=1)).rank("widget alpha", Q)
    by_id = {s.product["id"]: s for s in ranked}
    assert by_id["P-A"].agreed and not by_id["P-B"].agreed
    assert by_id["P-A"].score == pytest.approx(0.6 + 0.4 * by_id["P-A"].kw + 0.10)


def test_tie_break_code_exact_before_name_exact(fake_store):
    name_exact = _p("P-1", "TORQ", "ZZ-9")
    code_exact = _p("P-2", "Wrench", "TORQ")
    store = fake_store({}, default=Q)
    ranked = HybridSearch([name_exact, code_exact], store).rank("TORQ", Q)
    assert ranked[0].score == ranked[1].score
    assert [s.exact for s in ranked] == ["code", "name"]
    assert ranked[0].product["id"] == "P-2"


def test_single_candidate_below_auto_asks_to_confirm():
    search = HybridSearch([], None)
    assert search.decide([_scored(0.6)]) == "needs_clarification"
    assert search.decide([_scored(0.9)]) == "selected"


async def test_single_candidate_below_auto_end_to_end(fake_store):
    only = _p("P-1", "Gizmo", "GZ-1")
    out = await HybridSearch([only], fake_store({}, default=Q)).asearch("something vague")
    assert out.status == "needs_clarification"
    assert [s.product["id"] for s in out.ranked] == ["P-1"]


async def test_semantic_unavailable_falls_back_to_keyword(fake_store):
    store = fake_store({}, default=Q, raise_on_miss=True)
    out = await HybridSearch(ALL, store).asearch("FST-HB-M12X50")
    assert out.semantic_available is False
    assert out.status == "selected"
    top = out.ranked[0]
    assert top.product["id"] == "P-0001"
    assert top.sem == 0.0 and not top.agreed
    assert top.score == pytest.approx(top.kw + 0.35)


def test_auto_select_requires_margin():
    search = HybridSearch([], None)
    assert search.decide([_scored(0.95), _scored(0.85)]) == "needs_clarification"
    assert search.decide([_scored(0.95), _scored(0.79)]) == "selected"
    assert search.decide([_scored(0.15)]) == "no_results"
    assert search.decide([]) == "no_results"


def test_missing_product_vectors_log_a_warning(fake_store, caplog):
    store = fake_store({product_text(p): Q for p in ALL if p["id"] != "P-0001"})
    with caplog.at_level("WARNING", logger="catalog_agent.search"):
        HybridSearch(ALL, store)
    assert "1 product vector(s) missing" in caplog.text and "P-0001" in caplog.text


def test_complete_vectors_log_nothing(fake_store, caplog):
    with caplog.at_level("WARNING", logger="catalog_agent.search"):
        HybridSearch(ALL, fake_store({}, default=Q))
    assert caplog.text == ""
