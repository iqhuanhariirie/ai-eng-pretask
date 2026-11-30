from catalog import CatalogService
from catalog_agent.services.keyword import is_exact, keyword_scores
from catalog_agent.services.normalize import compact, normalize, tokens

_svc = CatalogService()
ALL = _svc.all_products()
get = _svc.get_product


def test_normalize_dashes_and_space():
    assert normalize(" MCB–63A–C ") == "mcb-63a-c"


def test_normalize_minus_sign_and_whitespace():
    assert normalize("A−B\t\n  C") == "a-b c"


def test_compact_matches_wd40():
    assert compact("wd40") in compact("WD-40/400ML")


def test_tokens():
    assert tokens("Hex Bolt M12 x 50mm") == ["hex", "bolt", "m12", "x", "50mm"]


def test_exact_code_with_trailing_space():
    assert is_exact("CBL-PVC-25", get("P-0011")) == "code"


def test_exact_name_torqmax():
    assert is_exact("TORQMAX", get("P-0042")) == "name"
    assert is_exact("TORQMAX", get("P-0043")) == "code"


def test_exact_code_compact_equality():
    assert is_exact("MCB 63A C", get("P-0024")) == "code"
    assert is_exact("MCB-63A-C", get("P-0024")) == "code"  # stored code uses en-dashes
    assert is_exact("FSTHBM12X50", get("P-0001")) == "code"


def test_exact_none():
    assert is_exact("hex bolt", get("P-0001")) is None


def test_keyword_code_query_scores_high():
    assert keyword_scores("FST-HB-M12X50", ALL)["P-0001"] >= 0.9


def test_keyword_partial_tokens():
    s = keyword_scores("hex bolt m12 50", ALL)
    assert s["P-0001"] > s.get("P-0003", 0)


def test_keyword_scores_in_unit_range():
    assert all(0 < k <= 1 for k in keyword_scores("hex bolt m12 50", ALL).values())


def test_keyword_no_match_empty():
    assert keyword_scores("zzzz", ALL) == {}
