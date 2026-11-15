"""Reproduce the pinned author-source XFOIL6.996 build on macOS arm64."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.adapters.xfoil import SOURCE_ARCHIVE_SHA256, SOURCE_VERSION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument(
        "--compiler", type=Path, default=Path("/opt/homebrew/bin/gfortran")
    )
    parser.add_argument("--x11-prefix", type=Path, default=Path("/opt/homebrew"))
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("This reproducible configuration requires macOS arm64")
    checksum = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if checksum != SOURCE_ARCHIVE_SHA256:
        raise SystemExit("Archive differs from inspected MIT6.996 snapshot")
    work = args.build_dir.resolve()
    prefix = args.prefix.resolve()
    if prefix.exists():
        raise SystemExit("Use a new install prefix; preserve existing builds")
    work.mkdir(parents=True, exist_ok=False)
    with tarfile.open(args.archive) as archive:
        archive.extractall(work, filter="data")
    source = work / "Xfoil"
    sdk = subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip()
    flags = "-O2 -std=legacy -fallow-argument-mismatch -fdefault-real-8"
    common = [f"FC={args.compiler.resolve()}", "CC=/usr/bin/clang", f"FFLAGS={flags}"]
    commands = [
        [
            "make",
            "-j1",
            "-C",
            str(source / "plotlib"),
            "gfortranDP",
            *common,
            f"INCDIR=-I{args.x11_prefix}/include",
            f"LINKLIB=-L{args.x11_prefix}/lib -lX11",
        ],
        [
            "make",
            "-j1",
            "-C",
            str(source / "bin"),
            "-f",
            "Makefile_gfortran",
            "xfoil",
            *common,
            f"FFLOPT={flags}",
            "OSOBJ=frplot0.o",
            f"PLTLIB=-L{args.x11_prefix}/lib -lX11",
            "INSTALLCMD=/usr/bin/true",
            f"FTNLIB=-Wl,-syslibroot,{sdk}",
        ],
    ]
    started = time.monotonic()
    for index, command in enumerate(commands):
        with (work / f"build-{index}.log").open("wb") as log:
            subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=dict(os.environ, SDKROOT=sdk),
                check=True,
                timeout=120,
            )
    (prefix / "bin").mkdir(parents=True)
    binary = prefix / "bin/xfoil"
    shutil.copy2(source / "bin/xfoil", binary)
    architecture = subprocess.check_output(
        ["file", "-b", str(binary)], text=True
    ).strip()
    if "arm64" not in architecture:
        raise SystemExit("Unexpected executable architecture")
    compiler = subprocess.check_output(
        [str(args.compiler), "--version"], text=True
    ).splitlines()[0]
    report = {
        "status": "PASS",
        "source_url": "https://web.mit.edu/drela/Public/web/xfoil/xfoil6.996.tgz",
        "source_version": SOURCE_VERSION,
        "archive_bytes": args.archive.stat().st_size,
        "archive_sha256": checksum,
        "checksum_basis": "pinned observed author HTTPS archive; "
        "no published digest found",
        "architecture": platform.machine(),
        "executable_format": architecture,
        "compiler": compiler,
        "sdk": sdk,
        "commands": commands,
        "source_code_modified": False,
        "plot_config": "upstream gfortranDP target; explicit X11 include/link prefix",
        "ts_frequency_plotting": "disabled with upstream frplot0 stub; "
        "BL/e^n solver retained",
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "binary_bytes": binary.stat().st_size,
        "elapsed_s": time.monotonic() - started,
        "linked_libraries": subprocess.check_output(
            ["otool", "-L", str(binary)], text=True
        ),
    }
    (prefix / "build.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: report[k]
                for k in ("status", "source_version", "architecture", "elapsed_s")
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
