"""Kit files must stay byte-identical to upstream (product-catalog-kit @ a9a321d4316b9fcbef8e023238067de81345c207)."""

import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

EXPECTED = {
    "data/products.json": "9ca80e1e5c48bff839866b343a9400f66f459ae2481be95f865cb787fa2cbde1",
    "catalog/service.py": "1142959800d7f015db721505770db2dbb8e59cd422cea52d8b5edba15459e734",
}


@pytest.mark.parametrize("rel_path,sha", EXPECTED.items())
def test_kit_files_unchanged(rel_path, sha):
    assert hashlib.sha256((ROOT / rel_path).read_bytes()).hexdigest() == sha
