#!/usr/bin/env python3
"""Open the corrected coursework model through the standard modern workspace."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    model = (
        ROOT
        / "projects/coursework-variant1/print-kit-v2/low-metal-v3"
        / "Variant1-assembly.FCStd"
    )
    subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/open_workspace.py"), str(model)],
        check=True,
    )


if __name__ == "__main__":
    main()
