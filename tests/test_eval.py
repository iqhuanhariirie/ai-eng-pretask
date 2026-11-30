"""Offline eval runner: deterministic, no network, baseline matches the kit's 10/20."""

from scripts.run_eval import CONFIGS, FORMULA_CONFIGS, QUERIES, evaluate, evaluate_baseline, make_search


async def test_eval_offline_deterministic(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-must-not-be-used")
    assert make_search(CONFIGS["before"]).store.client is None
    first = await evaluate(CONFIGS["before"])
    second = await evaluate(CONFIGS["before"])
    assert first == second
    assert len(first["rows"]) == 20
    assert first["correct"] == sum(r["pass"] for r in first["rows"])
    assert first["failing"] == [r["query"] for r in first["rows"] if not r["pass"]]


def test_baseline_is_10():
    assert evaluate_baseline()["correct"] == 10


async def test_published_numbers():
    # README, WRITEUP and results/eval_report.md quote these; a drift must fail here first.
    before, after = await evaluate(CONFIGS["before"]), await evaluate(CONFIGS["after"])
    assert (before["correct"], after["correct"]) == (12, 15)
    # Ranking is unchanged by t_min: both runs rank the expected product first on 15/20.
    assert before["rank_correct"] == after["rank_correct"] == 15
    for config in FORMULA_CONFIGS.values():
        assert (await evaluate(config))["correct"] == 14


def test_every_eval_query_is_cached():
    store = make_search(CONFIGS["after"]).store
    assert all(store.get_cached(q["query"]) is not None for q in QUERIES)
