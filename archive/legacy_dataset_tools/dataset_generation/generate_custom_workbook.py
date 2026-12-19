"""Generate an Excel workbook containing local document URLs.

By default, the workbook contains sequential page URLs (p1, p2, ...).
Use --repeat-url when intentionally creating repeated entries for duplicate tests.
Existing output files are protected unless --overwrite is supplied.
"""
import argparse
from pathlib import Path
from urllib.parse import urlparse

from xlwt import Workbook


def validate_base_url(value: str) -> str:
    if value != value.strip() or any(character.isspace() for character in value):
        raise ValueError("Base URL must not contain leading, trailing, or embedded whitespace.")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Base URL must be a valid HTTP or HTTPS URL with a hostname.")
    try:
        parsed.port
    except ValueError as error:
        raise ValueError("Base URL contains an invalid port.") from error
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Base URL must not contain credentials, a query, or a fragment.")
    return value.rstrip("/")


def create_workbook(output: Path, base_url: str, count: int = 10,
                    start_page: int = 1, repeat_url: bool = False,
                    overwrite: bool = False) -> list[str]:
    if count <= 0 or start_page <= 0:
        raise ValueError("count and start_page must be greater than zero.")
    if output.suffix.lower() != ".xls":
        raise ValueError("Output filename must use the .xls extension.")
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {output}. Use --overwrite to replace it.")

    base_url = validate_base_url(base_url)
    urls = [
        f"{base_url}/p{start_page if repeat_url else start_page + index}"
        for index in range(count)
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.add_sheet("sheet1")
    sheet.write(0, 0, "links")
    for row, url in enumerate(urls, start=1):
        sheet.write(row, 0, url)
    workbook.save(str(output))
    return urls


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--output", type=Path, default=Path("custom.xls"))
    parser.add_argument("--repeat-url", action="store_true")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace the output workbook if it already exists.")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        urls = create_workbook(args.output, args.base_url, args.count,
                               args.start_page, args.repeat_url, args.overwrite)
    except (ValueError, FileExistsError, OSError) as error:
        raise SystemExit(str(error)) from error
    print(f"Created {args.output} with {len(urls)} URL(s): {urls[0]} .. {urls[-1]}")


if __name__ == "__main__":
    main()
