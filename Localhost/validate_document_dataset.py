"""Find exact near-duplicate matches using the first N words of paragraph text."""

import argparse
from itertools import combinations
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup


def extract_document_words(url: str, word_limit: int = 400, timeout: int = 15) -> list[str]:
    """Fetch a page and return up to word_limit words from its paragraph text."""
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    paragraph_text = " ".join(
        paragraph.get_text(" ", strip=True) for paragraph in soup.find_all("p")
    )
    return paragraph_text.split()[:word_limit]


def load_urls(excel_path: Path) -> list[str]:
    """Load document URLs from the workbook's 'links' column."""
    dataframe = pd.read_excel(excel_path)

    if "links" not in dataframe.columns:
        raise ValueError("The Excel file must contain a 'links' column.")

    urls = dataframe["links"].dropna().astype(str).str.strip().tolist()
    if not urls:
        raise ValueError("No document URLs were found in the 'links' column.")

    return urls


def find_duplicate_pairs(
    urls: list[str], word_limit: int, timeout: int
) -> list[tuple[str, str]]:
    """Return each pair whose extracted word lists are exactly equal."""
    documents = []
    for index, url in enumerate(urls, start=1):
        print(f"Fetching document {index}/{len(urls)}: {url}")
        documents.append(extract_document_words(url, word_limit, timeout))

    matches = []
    for first_index, second_index in combinations(range(len(urls)), 2):
        if documents[first_index] == documents[second_index]:
            matches.append((urls[first_index], urls[second_index]))

    return matches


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

    urls = load_urls(args.excel_file)
    matches = find_duplicate_pairs(urls, args.word_limit, args.timeout)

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
