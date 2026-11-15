"""Build pinned native QTermWidget against the installed FreeCAD Qt, one CPU."""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "qtermwidget.tar.gz": (
        "https://api.github.com/repos/lxqt/qtermwidget/tarball/2.5.0",
        "1858e122f0e09e4aef1c016e7e5039bae014fe56b2ed9a048ca5f49d8a39e890",
    ),
    "qt-sdk.conda": (
        "https://conda.anaconda.org/conda-forge/osx-arm64/"
        "qt6-main-6.11.3-pl5321h5e99df6_1.conda",
        "fbff9ab420475d84097327a7a58a74fda0d5c6041cdac6884cb7e5b03b60c74e",
    ),
}


def download(directory, name):
    url, expected = SOURCES[name]
    path = directory / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read(64 * 1024 * 1024))
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Dependency hash mismatch: " + name)
    return path


def extract(archive, target, strip_prefix=False):
    total = 0
    prefix = None
    for item in archive:
        path = Path(item.name)
        if strip_prefix:
            prefix = prefix or path.parts[0]
            path = path.relative_to(prefix)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Unsafe dependency path")
        destination = target / path
        if item.isfile():
            total += item.size
            if total > 512 * 1024 * 1024:
                raise ValueError("Dependency exceeds512MiB extracted-file budget")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.extractfile(item).read())
            destination.chmod(item.mode)
        elif item.issym() and not destination.exists():
            link = Path(item.linkname)
            if not link.is_absolute() and ".." not in link.parts:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.symlink_to(item.linkname)


def build(args):
    import zstandard

    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError(
            "This pinned terminal build targets the audited Apple Silicon Mac"
        )
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = work / "qtermwidget-src"
    sdk = work / "qt-sdk"
    if not (source / "lib/qtermwidget.cpp").exists():
        with tarfile.open(download(work, "qtermwidget.tar.gz")) as archive:
            extract(archive, source, strip_prefix=True)
    if not (sdk / "include/qt6/QtWidgets/QWidget").exists():
        with zipfile.ZipFile(download(work, "qt-sdk.conda")) as wheel:
            entry = next(
                name
                for name in wheel.namelist()
                if name.startswith("pkg-") and name.endswith(".tar.zst")
            )
            with wheel.open(entry) as compressed:
                with zstandard.ZstdDecompressor().stream_reader(compressed) as reader:
                    with tarfile.open(fileobj=reader, mode="r|") as archive:
                        extract(archive, sdk)
    cmake = args.cmake.resolve()
    resources = args.host_resources.resolve()
    native_build = work / "native-build"
    log_path = work / "build.log"
    with log_path.open("wb") as log:
        for command in (
            [
                str(cmake),
                "-S",
                str(ROOT / "integrations/terminal_native"),
                "-B",
                str(native_build),
                "-DCMAKE_BUILD_TYPE=Release",
                "-DCMAKE_PREFIX_PATH=" + str(sdk),
                "-DAWB_QTERM_SOURCE=" + str(source),
                "-DAWB_HOST_RESOURCES=" + str(resources),
            ],
            [
                "/usr/bin/time",
                "-l",
                str(cmake),
                "--build",
                str(native_build),
                "--parallel",
                "1",
            ],
        ):
            result = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=300,
            )
            if result.returncode:
                raise RuntimeError("Native build failed; inspect " + str(log_path))
    install = ROOT / ".deps/terminal-native"
    install.mkdir(parents=True, exist_ok=True)
    # Existing GUI processes can retain the old mapped inode until restart.
    # Never rewrite a dylib that may still be mapped by a live host.
    with tempfile.NamedTemporaryFile(
        dir=install, prefix=".awb-terminal-", delete=False
    ) as temp:
        temporary = Path(temp.name)
    try:
        shutil.copy2(native_build / "libawb_terminal.dylib", temporary)
        temporary.replace(install / "libawb_terminal.dylib")
    finally:
        temporary.unlink(missing_ok=True)
    for name in ("color-schemes", "kb-layouts"):
        shutil.copytree(source / "lib" / name, install / name, dirs_exist_ok=True)
    for name in ("LICENSE", "COPYING", "COPYING.LIB"):
        if (source / name).exists():
            shutil.copy2(source / name, install / name)
    manifest = {
        "qtermwidget": "2.5.0",
        "qt": "6.11.3",
        "architecture": "arm64",
        "host_resources": str(resources),
        "resource_dir": str(install),
        "library_sha256": hashlib.sha256(
            (install / "libawb_terminal.dylib").read_bytes()
        ).hexdigest(),
        "shim_sha256": hashlib.sha256(
            (ROOT / "integrations/terminal_native/shim.cpp").read_bytes()
        ).hexdigest(),
        "dependency_sources": {
            name: {"url": url, "sha256": sha} for name, (url, sha) in SOURCES.items()
        },
    }
    (install / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Native terminal installed locally; live acceptance still required.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-resources", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "tmp/terminal-build")
    parser.add_argument("--cmake", type=Path, default=ROOT / ".venv/bin/cmake")
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
