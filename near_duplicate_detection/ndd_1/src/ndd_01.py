"""CLI entry point preserving the historical ndd_01.py SDT2 variant."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Sequence

def _load_core():
    core_path = Path(__file__).resolve().parent / "ndd_01_core.py"
    spec = importlib.util.spec_from_file_location("ndd_01_core", core_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def main(argv: Sequence[str] | None = None) -> None:
    core = _load_core()
    core.main_cli(
        description=(
            "Run historical NDD-1 variant (unstemmed, SDT2 without +1 offset)."
        ),
        default_variant="unstemmed",
        use_sdt2_plus_one=False,
        argv=argv,
    )
if __name__ == "__main__":
    main()