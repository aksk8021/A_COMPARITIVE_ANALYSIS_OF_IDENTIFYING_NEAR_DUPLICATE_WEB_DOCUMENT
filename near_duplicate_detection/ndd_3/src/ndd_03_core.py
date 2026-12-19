"""Core preprocessing, deterministic hashing, scoring, and CLI helpers for NDD-3.

Preserves the existing NDD-3 scoring formula and classification thresholds while
fixing stemmed/unstemmed preprocessing bugs, non-deterministic hashing, the
O(N^2 * W^2) inner-loop bottleneck, HTTP robustness, and output formatting.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Collection, Iterable, Sequence
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

# Unified punctuation set (matches NDD-1, including em-dash and bullet).
PUNCTUATION_CHARS = """!()-[]{};:'"\\,<>./?@#$%^&*_~”’“‘|—•"""
PUNCTUATION_TABLE = str.maketrans({ch: " " for ch in PUNCTUATION_CHARS})

DEFAULT_TIMEOUT = 15
XLS_MAX_DATA_ROWS = 65_535  # 65,536 rows total minus 1 header row.
UNIQUE_MAX = 60.0
NDD_MIN = 80.0
HASH_DIGEST_BYTES = 8

RESULT_HEADERS = (
    "DOCUMENT_CONSIDERED",
    "DOCUMENT_COMPARED_AGAINST",
    "SIMILARITY_PERCENTAGE",
    "RESULT",
)


@dataclass(frozen=True)
class PairSimilarityResult:
    """Single pairwise NDD-3 comparison result."""

    doc_1: str
    doc_2: str
    similarity: float
    classification: str


def validate_url(url: str) -> str:
    """Return a normalized HTTP(S) URL or raise ValueError."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Document URL must not be empty.")

    normalized = url.strip()
    parsed = urlparse(normalized)
    try:
        parsed.port  # Validates numeric port range when supplied.
    except ValueError as error:
        raise ValueError(f"Invalid document URL: {url!r}") from error

    if (
        any(character.isspace() for character in normalized)
        or parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not parsed.hostname
    ):
        raise ValueError(f"Invalid document URL: {url!r}")

    return normalized


def load_urls(excel_path: Path) -> list[str]:
    """Load and validate document URLs from an Excel workbook's 'links' column."""
    if not excel_path.is_file():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    dataframe = pd.read_excel(excel_path)
    if "links" not in dataframe.columns:
        raise ValueError("The Excel file must contain a 'links' column.")

    urls: list[str] = []
    for row_number, raw_url in enumerate(dataframe["links"].tolist(), start=2):
        if pd.isna(raw_url):
            continue
        try:
            urls.append(validate_url(str(raw_url)))
        except ValueError as error:
            raise ValueError(f"Invalid URL in Excel row {row_number}: {error}") from error

    if not urls:
        raise ValueError("No document URLs were found in the 'links' column.")

    return urls


def load_english_stopwords() -> frozenset[str]:
    """Load NLTK's English stop words as a lowercase frozenset."""
    try:
        from nltk.corpus import stopwords
    except ImportError as error:
        raise RuntimeError(
            "NLTK is required to load English stop words. Install 'nltk' and run "
            "nltk.download('stopwords')."
        ) from error

    return frozenset(word.lower() for word in stopwords.words("english"))


def load_porter_stemmer():
    """Construct NLTK's PorterStemmer lazily."""
    try:
        from nltk.stem import PorterStemmer
    except ImportError as error:
        raise RuntimeError(
            "NLTK is required for Porter stemming. Install 'nltk'."
        ) from error

    return PorterStemmer()


def extract_paragraph_text(html_content: bytes | str) -> str:
    """Extract paragraph (<p>) text separated by spaces to avoid word merging."""
    soup = BeautifulSoup(html_content, "html.parser")
    return " ".join(
        paragraph.get_text(" ", strip=True) for paragraph in soup.find_all("p")
    )


def preprocess_tokens(
    text: str,
    stop_words: Collection[str],
    *,
    stemmed: bool = False,
    stemmer=None,
) -> list[str]:
    """Normalize punctuation, lowercase, filter stop words, and optionally stem once."""
    normalized_stopwords = frozenset(word.lower() for word in stop_words)
    cleaned = text.translate(PUNCTUATION_TABLE)

    tokens: list[str] = []
    for raw_token in cleaned.split():
        token = raw_token.lower()
        if not token or token in normalized_stopwords:
            continue
        tokens.append(token)

    if not stemmed:
        return tokens

    active_stemmer = stemmer if stemmer is not None else load_porter_stemmer()
    return [
        stemmed_word
        for token in tokens
        if (stemmed_word := active_stemmer.stem(token).lower())
    ]


def hash_token(token: str) -> int:
    """Return a deterministic 64-bit integer hash (BLAKE2b) independent of PYTHONHASHSEED."""
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=HASH_DIGEST_BYTES).digest()
    return int.from_bytes(digest, byteorder="big", signed=False)


def hash_tokens(tokens: Iterable[str]) -> list[int]:
    """Convert preprocessed tokens to deterministic integer hashes preserving order/multiplicity."""
    return [hash_token(token) for token in tokens]


def classify_similarity(similarity: float) -> str:
    """Classify an NDD-3 similarity percentage using the existing thresholds."""
    if similarity <= UNIQUE_MAX:
        return "unique"
    if similarity < NDD_MIN:
        return "suspicious"
    return "ndd"


def compute_similarity_percentage(
    hashes_1: Sequence[int],
    hashes_2: Sequence[int],
    hashes_2_set: frozenset[int] | set[int] | None = None,
) -> float:
    """Compute exact NDD-3 similarity percentage using O(1) membership checks.

    Mathematically identical to the historical nested loop:
        se = 0
        for item in hashes_1:
            for other in hashes_2:
                if other == item:
                    se += 1
                    break
        similarity = (se / (len(hashes_1) + len(hashes_2))) * 200

    Multiplicity of hashes_1 is preserved intentionally; hashes_2 is converted
    to a set only for fast membership lookup.
    """
    total_tokens = len(hashes_1) + len(hashes_2)
    # With no extracted tokens on either side there is no shared evidence.
    # Return zero overlap so one empty page does not abort all pair comparisons.
    if total_tokens == 0:
        return 0.0

    lookup = hashes_2_set if hashes_2_set is not None else frozenset(hashes_2)
    matches = sum(1 for item in hashes_1 if item in lookup)
    return (matches / total_tokens) * 200.0


def fetch_document_hashes(
    url: str,
    *,
    stop_words: Collection[str],
    stemmed: bool,
    stemmer=None,
    session: requests.Session | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> list[int]:
    """Fetch an HTML document, preprocess paragraph text, and return deterministic hashes."""
    if timeout <= 0:
        raise ValueError("timeout must be a positive number.")

    normalized_url = validate_url(url)
    client = session if session is not None else requests
    response = client.get(normalized_url, timeout=timeout)
    response.raise_for_status()

    text = extract_paragraph_text(response.content)
    tokens = preprocess_tokens(
        text,
        stop_words,
        stemmed=stemmed,
        stemmer=stemmer,
    )
    return hash_tokens(tokens)


def compare_document_hashes(
    doc_hashes: Sequence[Sequence[int]],
    doc_names: Sequence[str] | None = None,
) -> tuple[list[PairSimilarityResult], int, int, int]:
    """Compare all unique (i < j) document pairs using precomputed hash sets."""
    names = (
        list(doc_names)
        if doc_names is not None
        else [f"w{index}" for index in range(1, len(doc_hashes) + 1)]
    )
    if len(names) != len(doc_hashes):
        raise ValueError("doc_names length must match doc_hashes length.")

    hash_sets = [frozenset(hashes) for hashes in doc_hashes]
    results: list[PairSimilarityResult] = []
    count_of_unique = 0
    count_of_ndd = 0
    count_of_sus = 0

    for i in range(len(doc_hashes)):
        for j in range(i + 1, len(doc_hashes)):
            similarity = compute_similarity_percentage(
                doc_hashes[i], doc_hashes[j], hashes_2_set=hash_sets[j]
            )
            classification = classify_similarity(similarity)
            if classification == "unique":
                count_of_unique += 1
            elif classification == "suspicious":
                count_of_sus += 1
            else:
                count_of_ndd += 1
            results.append(
                PairSimilarityResult(
                    doc_1=names[i],
                    doc_2=names[j],
                    similarity=similarity,
                    classification=classification,
                )
            )

    return results, count_of_unique, count_of_ndd, count_of_sus


def write_pairwise_results(
    results: Sequence[PairSimilarityResult],
    output_path: Path,
) -> None:
    """Write pairwise NDD-3 results to .csv, .xlsx, or .xls (header at row 0)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = output_path.suffix.lower()

    if suffix == ".csv":
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(RESULT_HEADERS)
            for item in results:
                writer.writerow(
                    (item.doc_1, item.doc_2, item.similarity, item.classification)
                )
        return

    if suffix == ".xlsx":
        try:
            import openpyxl
        except ImportError as error:
            raise RuntimeError(
                "openpyxl is required to write .xlsx files. Install 'openpyxl' "
                "or specify a .csv output path."
            ) from error

        workbook = openpyxl.Workbook(write_only=True)
        sheet = workbook.create_sheet(title="s1")
        sheet.append(RESULT_HEADERS)
        for item in results:
            sheet.append((item.doc_1, item.doc_2, item.similarity, item.classification))
        workbook.save(output_path)
        return

    if suffix == ".xls":
        if len(results) > XLS_MAX_DATA_ROWS:
            raise ValueError(
                f"Cannot write {len(results)} rows to legacy .xls format "
                f"(limit is {XLS_MAX_DATA_ROWS} data rows). Use a .csv or .xlsx output path."
            )
        import xlwt

        workbook = xlwt.Workbook()
        sheet = workbook.add_sheet("s1", cell_overwrite_ok=True)
        for col, header in enumerate(RESULT_HEADERS):
            sheet.write(0, col, header)
        for row, item in enumerate(results, start=1):
            sheet.write(row, 0, item.doc_1)
            sheet.write(row, 1, item.doc_2)
            sheet.write(row, 2, item.similarity)
            sheet.write(row, 3, item.classification)
        workbook.save(str(output_path))
        return

    raise ValueError(
        f"Unsupported output extension {output_path.suffix!r}. Use .csv, .xlsx, or .xls."
    )


def default_results_path(excel_path: Path, *, stemmed: bool) -> Path:
    """Build a safe default pairwise output filename inside the current directory."""
    variant = "stemmed" if stemmed else "unstemmed"
    return Path(f"result_{excel_path.stem}_{variant}.csv")


def run_ndd3(
    urls: Sequence[str],
    *,
    stemmed: bool,
    stop_words: Collection[str] | None = None,
    stemmer=None,
    timeout: float = DEFAULT_TIMEOUT,
    results_output: Path | None = None,
    summary_output: Path | None = None,
    input_label: str | None = None,
) -> tuple[list[PairSimilarityResult], int, int, int, float]:
    """Run NDD-3 over a list of URLs and optionally write pairwise and summary outputs."""
    start_time = time.perf_counter()

    active_stopwords = (
        frozenset(word.lower() for word in stop_words)
        if stop_words is not None
        else load_english_stopwords()
    )
    active_stemmer = (
        stemmer if (stemmer is not None or not stemmed) else load_porter_stemmer()
    )

    doc_hashes: list[list[int]] = []
    doc_names: list[str] = []
    with requests.Session() as session:
        for index, url in enumerate(urls, start=1):
            doc_names.append(f"w{index}")
            doc_hashes.append(
                fetch_document_hashes(
                    url,
                    stop_words=active_stopwords,
                    stemmed=stemmed,
                    stemmer=active_stemmer,
                    session=session,
                    timeout=timeout,
                )
            )

    results, count_of_unique, count_of_ndd, count_of_sus = compare_document_hashes(
        doc_hashes, doc_names
    )

    if results_output is not None:
        write_pairwise_results(results, results_output)

    elapsed = time.perf_counter() - start_time

    if summary_output is not None:
        variant_label = "stemmed" if stemmed else "unstemmed"
        dataset_label = input_label or "<in-memory>"
        summary_output.parent.mkdir(parents=True, exist_ok=True)
        with summary_output.open("a", encoding="utf-8") as report:
            report.write(
                f"{variant_label} {dataset_label} {count_of_unique} "
                f"{count_of_ndd} {count_of_sus} {elapsed}\n"
            )

    return results, count_of_unique, count_of_ndd, count_of_sus, elapsed


def build_arg_parser(
    *,
    description: str,
    default_variant: str | None = None,
) -> argparse.ArgumentParser:
    """Create a CLI argument parser for NDD-3 entry points."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "excel_file",
        type=Path,
        help="Excel workbook containing a 'links' column",
    )
    if default_variant is None:
        parser.add_argument(
            "--variant",
            choices=("stemmed", "unstemmed"),
            default="unstemmed",
            help="Preprocessing variant to run (default: unstemmed)",
        )
    parser.add_argument(
        "--results-output",
        type=Path,
        default=None,
        help=(
            "Output path for pairwise results (.csv, .xlsx, or .xls). "
            "Defaults to result_<dataset>_<variant>.csv"
        ),
    )
    parser.add_argument(
        "--summary-output",
        type=Path,
        default=None,
        help="Optional summary text file path to append single-line run metrics",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="HTTP request timeout in seconds (default: 15)",
    )
    return parser


def main_cli(
    *,
    description: str,
    default_variant: str | None = None,
    argv: Sequence[str] | None = None,
) -> None:
    """Run an NDD-3 CLI command."""
    parser = build_arg_parser(description=description, default_variant=default_variant)
    args = parser.parse_args(argv)

    if args.timeout <= 0:
        parser.error("--timeout must be a positive number")

    variant = default_variant if default_variant is not None else args.variant
    stemmed = variant == "stemmed"
    results_output = (
        args.results_output
        if args.results_output is not None
        else default_results_path(args.excel_file, stemmed=stemmed)
    )

    try:
        urls = load_urls(args.excel_file)
        _, count_of_unique, count_of_ndd, count_of_sus, elapsed = run_ndd3(
            urls,
            stemmed=stemmed,
            timeout=args.timeout,
            results_output=results_output,
            summary_output=args.summary_output,
            input_label=args.excel_file.name,
        )
    except (
        FileNotFoundError,
        ValueError,
        RuntimeError,
        requests.RequestException,
        pd.errors.ParserError,
    ) as error:
        parser.exit(1, f"Error: {error}\n")

    print(f"the number of unique pairs is: {count_of_unique}")
    print(f"the number of ndd pairs is: {count_of_ndd}")
    print(f"the number of suspicious pairs is: {count_of_sus}")
    print(f"Pairwise results written to: {results_output}")
    print(f"--- {elapsed:.4f} seconds ---")
