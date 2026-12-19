"""Core preprocessing, scoring, and CLI helpers for NDD-1.
Preserves the existing NDD-1 scoring formulas, coefficients, and classification
thresholds while fixing preprocessing bugs, zero-count handling, alignment,
HTTP robustness, and computational efficiency.
"""
from __future__ import annotations

import argparse
import math
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Collection, Iterable, Sequence
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

# Preserves the exact punctuation set used in historical NDD-1 scripts.
PUNCTUATION_CHARS = """!()-[]{};:'"\\,<>./?@#$%^&*_~”’“‘|—•"""
PUNCTUATION_TABLE = str.maketrans({ch: " " for ch in PUNCTUATION_CHARS})

DEFAULT_TOP_N = 15
SSM_THRESHOLD = 19.50
SDT_SCALE = 16
DEFAULT_TIMEOUT = 15

@dataclass(frozen=True)
class TermEntry:
    """Single top-term entry with its 1-based rank, token, and positive count."""
    rank: int
    word: str
    count: int

@dataclass(frozen=True)
class ScoredTerm:
    """A term paired directly with its computed SDC or SDT contribution."""
    term_1: TermEntry | None
    term_2: TermEntry | None
    score: float

@dataclass(frozen=True)
class PairSSMResult:
    """Aligned pairwise NDD-1 comparison result."""
    doc_1: str
    doc_2: str
    ssm: float
    classification: str
    sdc_terms: tuple[ScoredTerm, ...]
    sdt1_terms: tuple[ScoredTerm, ...]
    sdt2_terms: tuple[ScoredTerm, ...]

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
    """Normalize punctuation, lowercase, remove stop words/numbers, and optionally stem once."""
    normalized_stopwords = frozenset(word.lower() for word in stop_words)
    cleaned = text.translate(PUNCTUATION_TABLE)

    tokens: list[str] = []
    for raw_token in cleaned.split():
        token = raw_token.lower()
        if not token or token.isnumeric() or token in normalized_stopwords:
            continue
        tokens.append(token)

    if not stemmed:
        return tokens

    active_stemmer = stemmer if stemmer is not None else load_porter_stemmer()
    stemmed_tokens: list[str] = []
    for token in tokens:
        stemmed_word = active_stemmer.stem(token).lower()
        if stemmed_word and not stemmed_word.isnumeric():
            stemmed_tokens.append(stemmed_word)
    return stemmed_tokens

def build_top_terms(
        tokens: Iterable[str],
        top_n: int = DEFAULT_TOP_N,
) -> list[TermEntry]:
    """Count tokens using Counter and return the top_n entries with 1-based ranks."""
    if top_n <= 0:
        raise ValueError("top_n must be a positive integer.")
    counts = Counter(tokens)
    sorted_words = sorted(counts.keys(), key=counts.__getitem__, reverse=True)
    return [
        TermEntry(rank=rank, word=word, count=counts[word])
        for rank, word in enumerate(sorted_words[:top_n], start=1)
    ]

def compute_pair_ssm(
        terms_1: Sequence[TermEntry],
        terms_2: Sequence[TermEntry],
        *,
        doc_1: str = "w1",
        doc_2: str = "w2",
        top_n: int = DEFAULT_TOP_N,
        threshold: float = SSM_THRESHOLD,
        sdt_scale: float = SDT_SCALE,
        use_sdt2_plus_one: bool = True,
) -> PairSSMResult:
    """Compute NDD-1 SDC, SDT1, SDT2, and SSM while preserving exact historical formulas.

    Methodology-sensitive behaviors intentionally preserved unchanged:
    - SDC_VAL is signed: log10(count_1 / count_2) * abs(1 + rank_1 - rank_2).
    - SDT1_VAL uses log10(count) * 16.
    - SDT2_VAL uses log10(abs(count) + 1) * 16 when use_sdt2_plus_one=True
      (ndd_01_stemmed.py and ndd_01_unstemmed.py), or log10(count) * 16 when
      use_sdt2_plus_one=False (ndd_01.py).
    - Total SSM is divided by top_n (15) and classified as NDD if ssm < 19.50.
    """
    if top_n <= 0:
        raise ValueError("top_n must be a positive integer.")

    for entry in (*terms_1, *terms_2):
        if entry.count <= 0:
            raise ValueError(
                f"Term count must be positive for word {entry.word!r}, got {entry.count}."
            )

    # Empty extracted documents have no term contributions. Preserve the
    # historical zero-sum behavior instead of failing during pair comparison.
    if not terms_1 and not terms_2:
        ssm = 0.0
        return PairSSMResult(
            doc_1=doc_1,
            doc_2=doc_2,
            ssm=ssm,
            classification="NDD" if ssm < threshold else "UNIQUE",
            sdc_terms=(),
            sdt1_terms=(),
            sdt2_terms=(),
        )

    terms_2_by_word = {entry.word: entry for entry in terms_2}
    matched_words: set[str] = set()

    sdc_terms: list[ScoredTerm] = []
    sdt1_terms: list[ScoredTerm] = []

    for entry_1 in terms_1:
        entry_2 = terms_2_by_word.get(entry_1.word)
        if entry_2 is not None:
            matched_words.add(entry_1.word)
            val1 = math.log10(entry_1.count / entry_2.count)
            val2 = abs(1 + entry_1.rank - entry_2.rank)
            sdc_terms.append(ScoredTerm(entry_1, entry_2, val1 * val2))
        else:
            sdt1_score = math.log10(entry_1.count) * sdt_scale
            sdt1_terms.append(ScoredTerm(entry_1, None, sdt1_score))

    sdt2_terms: list[ScoredTerm] = []
    for entry_2 in terms_2:
        if entry_2.word in matched_words:
            continue
        if use_sdt2_plus_one:
            sdt2_score = math.log10(abs(entry_2.count) + 1) * sdt_scale
        else:
            sdt2_score = math.log10(entry_2.count) * sdt_scale
        sdt2_terms.append(ScoredTerm(None, entry_2, sdt2_score))

    sdc_sum = sum(item.score for item in sdc_terms)
    sdt1_sum = sum(item.score for item in sdt1_terms)
    sdt2_sum = sum(item.score for item in sdt2_terms)
    ssm = (sdc_sum + sdt1_sum + sdt2_sum) / top_n
    classification = "NDD" if ssm < threshold else "UNIQUE"

    return PairSSMResult(
        doc_1=doc_1,
        doc_2=doc_2,
        ssm=ssm,
        classification=classification,
        sdc_terms=tuple(sdc_terms),
        sdt1_terms=tuple(sdt1_terms),
        sdt2_terms=tuple(sdt2_terms),
    )

def fetch_document_terms(
        url: str,
        *,
        stop_words: Collection[str],
        stemmed: bool,
        stemmer=None,
        session: requests.Session | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        top_n: int = DEFAULT_TOP_N,
) -> list[TermEntry]:
    """Fetch an HTML document, preprocess paragraph text, and return top N terms."""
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
    return build_top_terms(tokens, top_n=top_n)

def run_ndd1(
        urls: Sequence[str],
        *,
        stemmed: bool,
        stop_words: Collection[str] | None = None,
        stemmer=None,
        timeout: float = DEFAULT_TIMEOUT,
        top_n: int = DEFAULT_TOP_N,
        threshold: float = SSM_THRESHOLD,
        use_sdt2_plus_one: bool = True,
        summary_output: Path | None = None,
        input_label: str | None = None,
        verbose: bool = True,
) -> tuple[list[PairSSMResult], int, int, float]:
    """Run NDD-1 over a list of URLs and optionally append a summary line."""
    start_time = time.perf_counter()

    active_stopwords = (
        frozenset(word.lower() for word in stop_words)
        if stop_words is not None
        else load_english_stopwords()
    )
    active_stemmer = (
        stemmer if (stemmer is not None or not stemmed) else load_porter_stemmer()
    )

    documents: list[list[TermEntry]] = []
    doc_names: list[str] = []
    with requests.Session() as session:
        for index, url in enumerate(urls, start=1):
            doc_names.append(f"w{index}")
            documents.append(
                fetch_document_terms(
                    url,
                    stop_words=active_stopwords,
                    stemmed=stemmed,
                    stemmer=active_stemmer,
                    session=session,
                    timeout=timeout,
                    top_n=top_n,
                )
            )

    results: list[PairSSMResult] = []
    count_of_unique = 0
    count_of_ndd = 0

    for i in range(len(documents)):
        for j in range(i + 1, len(documents)):
            pair = compute_pair_ssm(
                documents[i],
                documents[j],
                doc_1=doc_names[i],
                doc_2=doc_names[j],
                top_n=top_n,
                threshold=threshold,
                use_sdt2_plus_one=use_sdt2_plus_one,
            )
            results.append(pair)
            if pair.classification == "NDD":
                count_of_ndd += 1
            else:
                count_of_unique += 1
            if verbose:
                print(
                    f"AFTER CALCULATION THE SSM IS {pair.ssm} "
                    f"for the datasets [{pair.doc_1}, {pair.doc_2}]"
                )
                print(pair.classification)

    elapsed = time.perf_counter() - start_time

    if summary_output is not None:
        variant_label = "stemmed" if stemmed else "unstemmed"
        dataset_label = input_label or "<in-memory>"
        summary_output.parent.mkdir(parents=True, exist_ok=True)
        with summary_output.open("a", encoding="utf-8") as report:
            report.write(
                f"{variant_label} {dataset_label} {count_of_unique} "
                f"{count_of_ndd} {elapsed}\n"
            )

    return results, count_of_unique, count_of_ndd, elapsed

def build_arg_parser(
        *,
        description: str,
        default_variant: str | None = None,
) -> argparse.ArgumentParser:
    """Create a CLI argument parser for NDD-1 entry points."""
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
        "--output",
        type=Path,
        default=None,
        help="Optional summary text file path to append run metrics",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="HTTP request timeout in seconds (default: 15)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-pair output",
    )
    return parser

def main_cli(
        *,
        description: str,
        default_variant: str | None = None,
        use_sdt2_plus_one: bool = True,
        argv: Sequence[str] | None = None,
) -> None:
    """Run an NDD-1 CLI command."""
    parser = build_arg_parser(description=description, default_variant=default_variant)
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be a positive number")
    variant = default_variant if default_variant is not None else args.variant
    stemmed = variant == "stemmed"
    try:
        urls = load_urls(args.excel_file)
        _, count_of_unique, count_of_ndd, elapsed = run_ndd1(
            urls,
            stemmed=stemmed,
            timeout=args.timeout,
            use_sdt2_plus_one=use_sdt2_plus_one,
            summary_output=args.output,
            input_label=args.excel_file.name,
            verbose=not args.quiet,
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
    print(f"--- {elapsed:.4f} seconds ---")