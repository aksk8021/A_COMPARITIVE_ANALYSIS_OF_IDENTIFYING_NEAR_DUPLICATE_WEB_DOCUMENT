"""Generate legacy Excel URL datasets from a whitespace-delimited config file.

Each non-empty config line has either:
  name 0 start end
  name 1 start end extra_start extra_end

Page ranges retain the original Python range semantics: start is included,
end is excluded. Existing workbook files are not replaced without --overwrite.
"""
import argparse
from pathlib import Path
from urllib.parse import urlparse

from xlwt import Workbook


def parse_config(config_path: Path):
    configurations = []
    for line_number, raw_line in enumerate(
        config_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        fields = raw_line.split()
        if not fields:
            continue
        if len(fields) not in {4, 6}:
            raise ValueError(
                f"Line {line_number}: expected 4 or 6 fields, found {len(fields)}."
            )
        name = fields[0]
        try:
            mode, start, end = map(int, fields[1:4])
            extra_range = tuple(map(int, fields[4:6])) if len(fields) == 6 else None
        except ValueError as error:
            raise ValueError(f"Line {line_number}: page range and mode must be integers.") from error

        if mode not in {0, 1}:
            raise ValueError(f"Line {line_number}: mode must be 0 or 1.")
        if (mode == 0 and len(fields) != 4) or (mode == 1 and len(fields) != 6):
            raise ValueError(f"Line {line_number}: mode {mode} requires "
                             f"{4 if mode == 0 else 6} fields.")
        if start <= 0 or end <= start:
            raise ValueError(f"Line {line_number}: primary range must satisfy 1 <= start < end.")
        if extra_range and (extra_range[0] <= 0 or extra_range[1] <= extra_range[0]):
            raise ValueError(f"Line {line_number}: extra range must satisfy 1 <= start < end.")
        configurations.append((name, start, end, extra_range))
    if not configurations:
        raise ValueError(f"No dataset configurations found in {config_path}.")
    return configurations


def generate_urls(configuration, base_url: str):
    name, start, end, extra_range = configuration
    urls = [f"{base_url}/p{page}" for page in range(start, end)]
    if extra_range:
        urls.extend(f"{base_url}/p{page}" for page in range(*extra_range))
    return name, urls


def write_workbook(path: Path, urls: list[str], overwrite: bool = False):
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}. Use --overwrite to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.add_sheet("sheet1")
    sheet.write(0, 0, "links")
    for row, url in enumerate(urls, start=1):
        sheet.write(row, 0, url)
    workbook.save(str(path))


def parse_args():
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=script_dir / "test.txt")
    parser.add_argument("--output-dir", type=Path, default=Path("generated_workbooks"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace generated workbooks that already exist.")
    return parser.parse_args()


def main():
    args = parse_args()
    parsed = urlparse(args.base_url)
    if (args.base_url != args.base_url.strip()
            or any(character.isspace() for character in args.base_url)
            or parsed.scheme not in {"http", "https"} or not parsed.hostname):
        raise SystemExit("--base-url must be a valid HTTP or HTTPS URL without whitespace.")
    try:
        parsed.port
    except ValueError as error:
        raise SystemExit("--base-url contains an invalid port.") from error

    try:
        configurations = parse_config(args.config)
        for configuration in configurations:
            name, urls = generate_urls(configuration, args.base_url.rstrip("/"))
            output = args.output_dir / f"{name}.xls"
            write_workbook(output, urls, args.overwrite)
            print(f"Created {output}: {len(urls)} URL(s).")
    except (ValueError, FileNotFoundError, FileExistsError, OSError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
