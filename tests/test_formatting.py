from catalog import CatalogService
from catalog_agent.tools.formatting import MAX_CHARS, fit_budget, size

P0061 = CatalogService().get_product("P-0061")


def test_small_payload_untouched():
    p = {"status": "ok", "choices": [{"id": "P-0001", "name": "Bolt"}]}
    assert fit_budget(p) == p
    assert "description_truncated" not in fit_budget(p)


def test_p0061_details_fit():
    payload = {"status": "ok", **P0061}
    assert size(payload) > MAX_CHARS
    out = fit_budget(payload)
    assert size(out) <= MAX_CHARS
    assert out["description_truncated"] is True
    assert out["description"].endswith(".")  # cut at a sentence boundary
    assert P0061["description"].startswith(out["description"])
    assert out["id"] == "P-0061" and out["status"] == "ok"
    assert payload["description"] == P0061["description"]  # input not mutated


def test_long_list_drops_items():
    items = [{"id": f"P-{i:04d}", "name": f"Widget number {i}", "qty": i} for i in range(60)]
    payload = {"status": "ok", "message": "Shortlist", "items": items}
    out = fit_budget(payload)
    assert size(out) <= MAX_CHARS
    assert out["omitted"] > 0
    assert len(out["items"]) + out["omitted"] == 60
    assert out["items"] == items[: len(out["items"])]  # trailing entries dropped
    assert out["status"] == "ok" and out["message"] == "Shortlist"
    assert len(payload["items"]) == 60


def test_description_without_sentence_boundary_is_hard_cut():
    text = "x" * 3000  # one "sentence": boundary trimming would leave it empty
    out = fit_budget({"status": "ok", "id": "P-0001", "description": text})
    assert size(out) == MAX_CHARS
    assert out["description"] and text.startswith(out["description"])
    assert out["description_truncated"] is True


def test_every_list_field_is_trimmed():
    rejected = [{"product_id": f"P-{i:04d}", "error": "invalid_quantity", "message": "Quantity must be a whole number from 1 to 10,000."} for i in range(30)]
    payload = {"status": "error", "added": [], "rejected": rejected, "warnings": []}
    out = fit_budget(payload)
    assert size(out) <= MAX_CHARS
    assert out["rejected"] == rejected[: len(out["rejected"])]
    assert len(out["rejected"]) + out["omitted_rejected"] == 30
    assert out["status"] == "error"
