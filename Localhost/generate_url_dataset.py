"""Generate an Excel dataset containing the local document URLs."""

from xlwt import Workbook

HOST = "http://127.0.0.1:8000"
DOCUMENT_COUNT = 802
OUTPUT_FILE = "local_document_urls.xls"


def main() -> None:
    workbook = Workbook()
    worksheet = workbook.add_sheet("links")
    worksheet.write(0, 0, "links")

    for page_id in range(1, DOCUMENT_COUNT + 1):
        worksheet.write(page_id, 0, f"{HOST}/p{page_id}")

    workbook.save(OUTPUT_FILE)
    print(f"Created {OUTPUT_FILE} with {DOCUMENT_COUNT} document URLs.")


if __name__ == "__main__":
    main()
