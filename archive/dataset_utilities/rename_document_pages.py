"""Safely rename a numbered range of HTML document pages.

The default mode is a preview. Pass --apply to perform the renames.
"""
import argparse
from pathlib import Path


def build_rename_plan(directory: Path, start: int, end: int, offset: int):
    if start <= 0 or end < start:
        raise ValueError("Page range must satisfy 1 <= start <= end.")
    if offset <= 0:
        raise ValueError("Offset must be greater than zero.")

    plan = [
        (directory / f"p{page}.html", directory / f"p{page + offset}.html")
        for page in range(start, end + 1)
    ]
    source_paths = {source.resolve() for source, _ in plan}
    destination_paths = {destination.resolve() for _, destination in plan}
    if source_paths & destination_paths:
        raise ValueError("Source and destination ranges must not overlap.")

    missing = [source for source, _ in plan if not source.is_file()]
    if missing:
        raise FileNotFoundError(
            "Source files are missing: " + ", ".join(str(path) for path in missing)
        )

    conflicts = [destination for _, destination in plan if destination.exists()]
    if conflicts:
        raise FileExistsError(
            "Destination files already exist: "
            + ", ".join(str(path) for path in conflicts)
        )
    return plan


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.cwd(),
                        help="Directory containing the HTML files (default: current directory).")
    parser.add_argument("--start", type=int, default=1, help="First source page number.")
    parser.add_argument("--end", type=int, default=300, help="Last source page number.")
    parser.add_argument("--offset", type=int, default=502,
                        help="Number added to each source page number.")
    parser.add_argument("--apply", action="store_true",
                        help="Perform the renames. Without this flag, only preview them.")
    return parser.parse_args()


def main():
    args = parse_args()
    directory = args.directory.expanduser().resolve()
    if not directory.is_dir():
        raise SystemExit(f"Directory does not exist: {directory}")

    try:
        plan = build_rename_plan(directory, args.start, args.end, args.offset)
    except (ValueError, FileNotFoundError, FileExistsError) as error:
        raise SystemExit(str(error)) from error

    for source, destination in plan:
        print(f"{source.name} -> {destination.name}")

    if not args.apply:
        print(f"Preview only: {len(plan)} rename(s). Pass --apply to execute.")
        return

    completed = []
    try:
        for source, destination in plan:
            source.rename(destination)
            completed.append((source, destination))
    except OSError:
        for source, destination in reversed(completed):
            if destination.exists() and not source.exists():
                destination.rename(source)
        raise

    print(f"Renamed {len(completed)} file(s).")


if __name__ == "__main__":
    main()
