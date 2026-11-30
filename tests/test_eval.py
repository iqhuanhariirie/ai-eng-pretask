"""Offline eval runner: deterministic, no network, baseline matches the kit's 10/20."""

from scripts.run_eval import CONFIGS, evaluate, evaluate_baseline, make_search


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
