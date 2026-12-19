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


def validate_base_url(value: str) -> str:
    if value != value.strip() or any(character.isspace() for character in value):
        raise ValueError("Base URL must not contain whitespace.")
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
        if name in {".", ".."} or "/" in name or "\\" in name:
            raise ValueError(f"Line {line_number}: dataset name must be a filename, not a path.")
        try:
            mode, start, end = map(int, fields[1:4])
            extra_range = tuple(map(int, fields[4:6])) if len(fields) == 6 else None
        except ValueError as error:
            raise ValueError(
                f"Line {line_number}: mode and page ranges must be integers."
            ) from error

        if mode not in {0, 1}:
            raise ValueError(f"Line {line_number}: mode must be 0 or 1.")
        if (mode == 0 and len(fields) != 4) or (mode == 1 and len(fields) != 6):
            expected = 4 if mode == 0 else 6
            raise ValueError(f"Line {line_number}: mode {mode} requires {expected} fields.")
        if start <= 0 or end <= start:
            raise ValueError(f"Line {line_number}: primary range must satisfy 1 <= start < end.")
        if extra_range and (extra_range[0] <= 0 or extra_range[1] <= extra_range[0]):
            raise ValueError(f"Line {line_number}: extra range must satisfy 1 <= start < end.")
        configurations.append((name, start, end, extra_range))

    if not configurations:
        raise ValueError(f"No dataset configurations found in {config_path}.")
    names = [configuration[0] for configuration in configurations]
    if len(names) != len(set(names)):
        raise ValueError("Dataset configuration contains duplicate output names.")
    return configurations


def generate_urls(configuration, base_url: str):
    name, start, end, extra_range = configuration
    urls = [f"{base_url}/p{page}" for page in range(start, end)]
    if extra_range:
        urls.extend(f"{base_url}/p{page}" for page in range(*extra_range))
    return name, urls


def write_workbook(path: Path, urls: list[str], overwrite: bool = False):
    if path.exists() and not overwrite:
        raise FileExistsError(
            f"Output already exists: {path}. Use --overwrite to replace it."
        )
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
    try:
        base_url = validate_base_url(args.base_url)
        configurations = parse_config(args.config)
        outputs = [
            (args.output_dir / f"{name}.xls", generate_urls(config, base_url)[1])
            for config in configurations
            for name in [config[0]]
        ]
        if not args.overwrite:
            existing = [path for path, _ in outputs if path.exists()]
            if existing:
                raise FileExistsError(
                    "Existing output file(s): " + ", ".join(map(str, existing))
                    + ". Use --overwrite to replace them."
                )
        for output, urls in outputs:
            write_workbook(output, urls, args.overwrite)
            print(f"Created {output}: {len(urls)} URL(s).")
    except (ValueError, FileNotFoundError, FileExistsError, OSError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
