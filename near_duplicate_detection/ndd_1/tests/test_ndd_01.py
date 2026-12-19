"""Regression tests for NDD-1 preprocessing and scoring parity."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
spec = importlib.util.spec_from_file_location(
    "ndd_01_core_test", SRC_DIR / "ndd_01_core.py"
)
assert spec is not None and spec.loader is not None
core = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = core
spec.loader.exec_module(core)


def test_build_top_terms_preserves_first_seen_order_for_frequency_ties():
    terms = core.build_top_terms(["beta", "alpha", "beta", "alpha", "gamma"])
    assert [(item.rank, item.word, item.count) for item in terms] == [
        (1, "beta", 2),
        (2, "alpha", 2),
        (3, "gamma", 1),
    ]


def test_empty_documents_return_zero_sum_without_crashing():
    result = core.compute_pair_ssm([], [])
    assert result.ssm == 0.0
    assert result.classification == "NDD"
    assert result.sdc_terms == ()
    assert result.sdt1_terms == ()
    assert result.sdt2_terms == ()


def test_one_empty_document_keeps_unmatched_term_contributions():
    terms = [core.TermEntry(rank=1, word="alpha", count=10)]
    result = core.compute_pair_ssm(terms, [])
    assert result.ssm == pytest.approx(16.0 / core.DEFAULT_TOP_N)
    assert result.sdt1_terms[0].score == pytest.approx(16.0)
    assert result.classification == "NDD"


def test_sdc_signed_formula_is_preserved():
    left = [core.TermEntry(rank=1, word="alpha", count=2)]
    right = [core.TermEntry(rank=1, word="alpha", count=4)]
    result = core.compute_pair_ssm(left, right)
    assert result.sdc_terms[0].score == pytest.approx(-0.3010299956639812)


def test_sdt2_plus_one_variants_remain_distinct():
    left = []
    right = [core.TermEntry(rank=1, word="alpha", count=9)]
    plus_one = core.compute_pair_ssm(left, right, use_sdt2_plus_one=True)
    without_plus_one = core.compute_pair_ssm(left, right, use_sdt2_plus_one=False)
    assert plus_one.sdt2_terms[0].score == pytest.approx(16.0)
    assert without_plus_one.sdt2_terms[0].score == pytest.approx(
        16.0 * __import__("math").log10(9)
    )


def test_non_positive_term_counts_are_rejected():
    with pytest.raises(ValueError, match="Term count must be positive"):
        core.compute_pair_ssm(
            [core.TermEntry(rank=1, word="alpha", count=0)], []
        )
