"""Generate an Excel workbook containing local document URLs.

By default, the workbook contains sequential page URLs (p1, p2, ...).
Use --repeat-url when intentionally creating repeated entries for duplicate tests.
"""

import argparse
from pathlib import Path
from urllib.parse import urlparse

from xlwt import Workbook


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate an .xls workbook with a 'links' column."
    )
    parser.add_argument("--count", type=int, default=10, help="Number of URLs to write.")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Base URL of the local document server.",
    )
    parser.add_argument(
        "--start-page", type=int, default=1, help="First page number to include."
    )
    parser.add_argument(
        "--output", type=Path, default=Path("custom.xls"), help="Output .xls path."
    )
    parser.add_argument(
        "--repeat-url",
        action="store_true",
        help="Repeat the first page URL instead of generating sequential page URLs.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    parsed_url = urlparse(args.base_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise SystemExit("--base-url must be a valid HTTP or HTTPS URL.")
    if args.count <= 0:
        raise SystemExit("--count must be greater than zero.")
    if args.start_page <= 0:
        raise SystemExit("--start-page must be greater than zero.")

    base_url = args.base_url.rstrip("/")
    workbook = Workbook()
    sheet = workbook.add_sheet("sheet1")
    sheet.write(0, 0, "links")

    for row in range(args.count):
        page_number = args.start_page if args.repeat_url else args.start_page + row
        sheet.write(row + 1, 0, f"{base_url}/p{page_number}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(str(args.output))
    print(f"Created {args.output} with {args.count} URL(s).")


if __name__ == "__main__":
    main()
