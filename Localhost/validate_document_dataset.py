"""Find exact matches using the first N words of paragraph text."""

import argparse
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup


def validate_url(url: str) -> str:
    """Return a normalized HTTP(S) URL or raise ValueError."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Document URL must not be empty.")

    normalized = url.strip()
    parsed = urlparse(normalized)
    try:
        parsed.port  # Accessing this also validates that a supplied port is numeric and in range.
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


def extract_document_words(url: str, word_limit: int = 400, timeout: int = 15) -> list[str]:
    """Fetch a page and return up to word_limit words from its paragraph text."""
    if word_limit <= 0:
        raise ValueError("word_limit must be a positive integer.")
    if timeout <= 0:
        raise ValueError("timeout must be a positive number.")

    normalized_url = validate_url(url)
    response = requests.get(normalized_url, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    paragraph_text = " ".join(
        paragraph.get_text(" ", strip=True) for paragraph in soup.find_all("p")
    )
    words = paragraph_text.split()[:word_limit]

    if not words:
        raise ValueError(f"No paragraph text was extracted from {normalized_url}")

    return words


def load_urls(excel_path: Path) -> list[str]:
    """Load and validate document URLs from the workbook's 'links' column."""
    if not excel_path.is_file():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    dataframe = pd.read_excel(excel_path)
    if "links" not in dataframe.columns:
        raise ValueError("The Excel file must contain a 'links' column.")

    raw_urls = dataframe["links"].dropna().tolist()
    if not raw_urls:
        raise ValueError("No document URLs were found in the 'links' column.")

    urls = []
    for row_number, raw_url in enumerate(raw_urls, start=2):
        try:
            urls.append(validate_url(str(raw_url)))
        except ValueError as error:
            raise ValueError(f"Invalid URL in Excel row {row_number}: {error}") from error

    return urls


def find_duplicate_pairs(
    urls: list[str], word_limit: int = 400, timeout: int = 15
) -> list[tuple[str, str]]:
    """Return each pair whose extracted word lists are exactly equal."""
    if len(urls) < 2:
        return []

    documents = []
    for index, url in enumerate(urls, start=1):
        print(f"Fetching document {index}/{len(urls)}: {url}")
        try:
            documents.append(extract_document_words(url, word_limit, timeout))
        except (ValueError, requests.RequestException) as error:
            raise RuntimeError(f"Could not process document URL {url!r}: {error}") from error

    return [
        (urls[first], urls[second])
        for first, second in combinations(range(len(urls)), 2)
        if documents[first] == documents[second]
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Identify documents with identical first-N-word paragraph text."
    )
    parser.add_argument(
        "excel_file", type=Path, help="Excel file containing a 'links' column"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("res.txt"), help="Output report path"
    )
    parser.add_argument(
        "--word-limit", type=int, default=400, help="Words to compare per document"
    )
    parser.add_argument(
        "--timeout", type=int, default=15, help="HTTP request timeout in seconds"
    )
    args = parser.parse_args()

    if args.word_limit <= 0 or args.timeout <= 0:
        parser.error("--word-limit and --timeout must be positive integers")

    try:
        urls = load_urls(args.excel_file)
        matches = find_duplicate_pairs(urls, args.word_limit, args.timeout)
    except (FileNotFoundError, ValueError, RuntimeError, pd.errors.ParserError) as error:
        parser.exit(1, f"Error: {error}\n")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as report:
        if not matches:
            report.write("No exact matches found.\n")
        else:
            for first_url, second_url in matches:
                report.write(f"{first_url}\n{second_url}\n\n")

    print(f"Compared {len(urls)} documents; found {len(matches)} matching pairs.")
    print(f"Report written to: {args.output}")


if __name__ == "__main__":
    main()
