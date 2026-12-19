"""Unit, determinism, and nested-loop parity tests for refactored NDD-3."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest
import requests
import xlrd

NDD3_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = NDD3_DIR / "src"


def _load_module(filename: str, module_name: str):
    path = SRC_DIR / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


core = _load_module("ndd_03_core.py", "ndd_03_core_test")


class FakeStemmer:
    """Deterministic stub stemmer that tracks calls to assert single-pass stemming."""

    def __init__(self, mapping: dict[str, str] | None = None) -> None:
        self.mapping = mapping or {
            "running": "run",
            "runs": "run",
            "documents": "document",
            "studies": "studi",
        }
        self.calls: list[str] = []

    def stem(self, word: str) -> str:
        self.calls.append(word)
        return self.mapping.get(word, word)


def _legacy_nested_similarity(hashes_1: list[int], hashes_2: list[int]) -> float:
    """Exact transcription of the original NDD-3 nested-loop similarity calculation."""
    se = 0
    for k in hashes_1:
        ele = 0
        for other in hashes_2:
            if other == k:
                ele = 1
                break
        se += ele
    return (se / (len(hashes_1) + len(hashes_2))) * 200.0


def test_extract_paragraph_text_joins_paragraphs_with_spaces():
    html = "<p>First paragraph.</p><p>Second paragraph.</p>"
    assert core.extract_paragraph_text(html) == "First paragraph. Second paragraph."


def test_preprocess_tokens_unstemmed_lowercases_and_never_stems():
    stemmer = FakeStemmer()
    tokens = core.preprocess_tokens(
        "The Running documents and studies—are here.",
        stop_words={"the", "and", "are"},
        stemmed=False,
        stemmer=stemmer,
    )
    assert tokens == ["running", "documents", "studies", "here"]
    assert stemmer.calls == []


def test_preprocess_tokens_stemmed_stems_exactly_once():
    stemmer = FakeStemmer()
    tokens = core.preprocess_tokens(
        "The Running documents and studies.",
        stop_words={"the", "and"},
        stemmed=True,
        stemmer=stemmer,
    )
    assert tokens == ["run", "document", "studi"]
    assert stemmer.calls == ["running", "documents", "studies"]


def test_hash_token_is_deterministic_blake2b_integer():
    expected = int.from_bytes(
        hashlib.blake2b(b"document", digest_size=8).digest(),
        byteorder="big",
        signed=False,
    )
    assert core.hash_token("document") == expected
    assert core.hash_tokens(["a", "a", "b"]) == [
        core.hash_token("a"),
        core.hash_token("a"),
        core.hash_token("b"),
    ]


@pytest.mark.parametrize(
    ("doc_1", "doc_2"),
    [
        # Repeated tokens.
        (["a", "a", "a", "b"], ["a", "b", "c"]),
        # No matching tokens.
        (["a", "b", "c"], ["x", "y", "z"]),
        # Completely matching tokens.
        (["a", "b", "c"], ["a", "b", "c"]),
        # One empty document.
        ([], ["a", "b"]),
        (["a", "b"], []),
        # Different token frequencies (asymmetric case!).
        (["a", "a", "a", "b"], ["a", "b", "b", "b"]),
        (["a", "b", "b", "b", "b"], ["a", "b"]),
    ],
)
def test_optimized_similarity_matches_legacy_nested_loop(doc_1, doc_2):
    h1 = core.hash_tokens(doc_1)
    h2 = core.hash_tokens(doc_2)
    expected = _legacy_nested_similarity(h1, h2)
    actual = core.compute_similarity_percentage(h1, h2)
    actual_with_set = core.compute_similarity_percentage(h1, h2, hashes_2_set=frozenset(h2))
    assert actual == pytest.approx(expected)
    assert actual_with_set == pytest.approx(expected)


def test_multiplicity_of_doc1_is_preserved_unlike_set_intersection():
    h1 = core.hash_tokens(["a", "a", "a", "b"])
    h2 = core.hash_tokens(["a", "c"])
    # Nested loop / optimized: 3 occurrences of 'a' in doc1 match 'a' in doc2 -> 3/(4+2)*200 = 100.0
    assert core.compute_similarity_percentage(h1, h2) == pytest.approx(100.0)
    # Naive set intersection would give len({'a'})/(4+2)*200 = 33.333... (wrong!).
    assert core.compute_similarity_percentage(h1, h2) == pytest.approx(
        _legacy_nested_similarity(h1, h2)
    )


def test_asymmetric_similarity_is_preserved():
    h1 = core.hash_tokens(["a", "a", "a"])
    h2 = core.hash_tokens(["a", "b"])
    assert core.compute_similarity_percentage(h1, h2) != pytest.approx(
        core.compute_similarity_percentage(h2, h1)
    )


def test_two_empty_documents_have_zero_overlap():
    assert core.compute_similarity_percentage([], []) == 0.0


def test_compare_document_hashes_keeps_pairs_with_two_empty_documents():
    results, unique_count, ndd_count, suspicious_count = core.compare_document_hashes(
        [[], []], ["empty-1", "empty-2"]
    )
    assert len(results) == 1
    assert results[0].similarity == 0.0
    assert results[0].classification == "unique"
    assert (unique_count, ndd_count, suspicious_count) == (1, 0, 0)


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0.0, "unique"),
        (60.0, "unique"),
        (60.0001, "suspicious"),
        (79.9999, "suspicious"),
        (80.0, "ndd"),
        (100.0, "ndd"),
    ],
)
def test_classify_similarity_thresholds(score, expected):
    assert core.classify_similarity(score) == expected


def test_default_results_path_avoids_directory_prefix_bug():
    path = core.default_results_path(Path("../data/datasets/u300.xls"), stemmed=True)
    assert path == Path("result_u300_stemmed.csv")


def test_write_pairwise_results_csv_and_xls(tmp_path: Path):
    results = [
        core.PairSimilarityResult("w1", "w2", 85.0, "ndd"),
        core.PairSimilarityResult("w1", "w3", 40.0, "unique"),
    ]

    csv_path = tmp_path / "nested" / "out.csv"
    core.write_pairwise_results(results, csv_path)
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == list(core.RESULT_HEADERS)
    assert len(rows) == 3

    xls_path = tmp_path / "out.xls"
    core.write_pairwise_results(results, xls_path)
    book = xlrd.open_workbook(str(xls_path))
    sheet = book.sheet_by_index(0)
    assert sheet.row_values(0) == list(core.RESULT_HEADERS)
    assert sheet.nrows == 3


def test_write_pairwise_results_rejects_oversized_xls(tmp_path: Path):
    oversized = [core.PairSimilarityResult("w1", "w2", 0.0, "unique")] * (
        core.XLS_MAX_DATA_ROWS + 1
    )
    with pytest.raises(ValueError, match="65535"):
        core.write_pairwise_results(oversized, tmp_path / "too_big.xls")


def test_write_pairwise_results_rejects_unknown_extension(tmp_path: Path):
    with pytest.raises(ValueError, match="Unsupported output extension"):
        core.write_pairwise_results([], tmp_path / "out.txt")


def test_run_ndd3_writes_single_line_summary_and_csv(monkeypatch, tmp_path: Path):
    pages = {
        "http://example.com/1": "<p>Running runs document</p>",
        "http://example.com/2": "<p>Running runs document</p>",
        "http://example.com/3": "<p>Completely different words</p>",
    }

    class FakeResponse:
        def __init__(self, body: str) -> None:
            self.content = body.encode("utf-8")

        def raise_for_status(self) -> None:
            return None

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url: str, timeout: float):
            assert timeout == 9
            return FakeResponse(pages[url])

    monkeypatch.setattr(core.requests, "Session", FakeSession)
    csv_path = tmp_path / "pairs.csv"
    summary_path = tmp_path / "summary.txt"

    results, unique_count, ndd_count, sus_count, elapsed = core.run_ndd3(
        list(pages),
        stemmed=False,
        stop_words=set(),
        timeout=9,
        results_output=csv_path,
        summary_output=summary_path,
        input_label="sample.xls",
    )

    assert len(results) == 3
    assert ndd_count == 1
    assert unique_count == 2
    assert sus_count == 0
    assert elapsed >= 0
    assert csv_path.is_file()

    lines = summary_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parts = lines[0].split()
    assert len(parts) == 6
    assert parts[:5] == ["unstemmed", "sample.xls", "2", "1", "0"]


def test_fetch_document_hashes_propagates_http_errors(monkeypatch):
    def fail_get(*args, **kwargs):
        raise requests.Timeout("timed out")

    monkeypatch.setattr(core.requests, "get", fail_get)
    with pytest.raises(requests.Timeout):
        core.fetch_document_hashes(
            "http://example.com/page",
            stop_words=set(),
            stemmed=False,
            timeout=5,
        )


@pytest.mark.parametrize("script_name", ["ndd_03_stemmed.py", "ndd_03_unstemmed.py"])
def test_cli_help_runs_cleanly(script_name, capsys):
    module = _load_module(script_name, f"cli_{Path(script_name).stem}")
    with pytest.raises(SystemExit) as exc_info:
        module.main(["--help"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "excel_file" in captured.out
    assert "--results-output" in captured.out
