"""Read-only identity checks for the observed, bundled native CalculiX runtime.

The explicitly pinned receipt records historical image signatures and a safe
version probe. Matching those image bytes is not a fresh whole-app admission,
a source-build attestation, or a physical structural validation.
"""

import os
import re
import stat
import struct
from dataclasses import dataclass
from pathlib import Path

from aeroworkbench.domain.jobs import sha256

from .job_store import file_digest, read_json

RELEASE_VERSION = "2.23"
SOURCE_ARCHIVE_SHA256 = (
    "9c88385c10fb04f5dc6c4e98027a51bebdd8aee3920e05190d6c1dd08357d6e7"
)
SERIAL_ENVIRONMENT = {
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "NUMBER_OF_CPUS": "1",
    "CCX_NPROC_EQUATION_SOLVER": "1",
    "CCX_NPROC_STIFFNESS": "1",
    "CCX_NPROC_RESULTS": "1",
    "LC_ALL": "C",
}
_BIN = "Contents/Resources/bin/ccx"
_LIB = "Contents/Resources/lib/"
_IMAGES = {
    _BIN,
    *(
        _LIB + name
        for name in (
            "libarpack.2.1.0.dylib",
            "libopenblas.0.dylib",
            "libgfortran.5.dylib",
            "libomp.dylib",
            "libquadmath.0.dylib",
            "libgcc_s.1.1.dylib",
        )
    ),
}
_ALIASES = {
    "libarpack.2.dylib": "libarpack.2.1.0.dylib",
    "liblapack.3.dylib": "libopenblas.0.dylib",
    "libblas.3.dylib": "libopenblas.0.dylib",
    **{
        name: name
        for name in (
            "libgfortran.5.dylib",
            "libomp.dylib",
            "libquadmath.0.dylib",
            "libgcc_s.1.1.dylib",
        )
    },
}
_SYSTEM = "/usr/lib/libSystem.B.dylib"
_SOURCE_PROOFS = {
    "ccx_2.23.c": (
        "5b3fffaa55699b61f23c86ddb6bbf016b2411e6beb9a002231338bdd041fd144",
        [[117, 150]],
        (
            'strcmp1(argv[i],"-v")==0',
            'printf("\\nThis is Version 2.23\\n\\n")',
            "FORTRAN(stop,());",
            "FORTRAN(openfile,",
        ),
    ),
    "stop.f": (
        "83d423df43040caa5a53d7e4417b11f7851fe4c9d6c9e435500178e1f5706c68",
        [[20, 28]],
        ("call closefile", "call exit(201)"),
    ),
    "closefile.f": (
        "7da3727fce180dade0a260e672d2db414064cf189902e0c138c001b0ce48c651",
        [[20, 47]],
        ("close(1)", "close(5)", "close(8)", "close(11)"),
    ),
    "spooles.c": (
        "4a0b16423596d64a35c510e9ebe5c5fbb6780cb1ffb9c1427a1993bd90fd1fd2",
        [[644, 718]],
        (
            'getenv("NUMBER_OF_CPUS")',
            'getenv("CCX_NPROC_EQUATION_SOLVER")',
            'getenv("OMP_NUM_THREADS")',
        ),
    ),
    "linstatic.c": (
        "5fb7bca07b59886a35ff203ed7859c96a372f803477576320f0766d9b4e85fc8",
        [[493, 505]],
        ("#ifdef SPOOLES", "spooles_factor("),
    ),
}


def _arm64_image(path, size):
    """Accept thin arm64 or the observed FAT wrapper with one arm64 slice."""
    thin = b"\xcf\xfa\xed\xfe\x0c\x00\x00\x01"
    with path.open("rb") as stream:
        header = stream.read(28)
        if header[:8] == thin:
            return True
        if len(header) != 28 or header[:8] != b"\xca\xfe\xba\xbe\x00\x00\x00\x01":
            return False
        cpu, _subtype, offset, length, alignment = struct.unpack(">IIIII", header[8:])
        if (
            cpu != 0x0100000C
            or offset < 28
            or length < 8
            or offset + length > size
            or alignment > 31
            or offset % (1 << alignment)
        ):
            return False
        stream.seek(offset)
        return stream.read(8) == thin


@dataclass(frozen=True)
class CalculixBinary:
    path: str
    sha256: str
    receipt_path: str
    receipt_sha256: str

    def __post_init__(self):
        sha256(self.sha256)
        sha256(self.receipt_sha256)
        for name in ("path", "receipt_path"):
            value = getattr(self, name)
            if not isinstance(value, (str, os.PathLike)):
                raise ValueError(
                    "Absolute CalculiX binary and runtime receipt required"
                )
            path = Path(value)
            if not path.is_absolute():
                raise ValueError(
                    "Absolute CalculiX binary and runtime receipt required"
                )
            object.__setattr__(self, name, str(path))

    @property
    def release_version(self):
        return RELEASE_VERSION

    @property
    def architecture(self):
        return "arm64"

    @property
    def version(self):
        return f"{RELEASE_VERSION};arm64;serial;sha256={self.sha256}"

    @property
    def serial_environment(self):
        """Controls to apply directly to a future owned native child."""
        return dict(SERIAL_ENVIRONMENT)

    def verify_file(self):
        """Verify local bytes and the recorded API facts; launch no process."""
        try:
            receipt = Path(self.receipt_path)
            if receipt.is_symlink() or not receipt.is_file():
                raise ValueError("Regular pinned CalculiX runtime receipt required")
            if file_digest(receipt, 256 * 1024)[1] != self.receipt_sha256:
                raise ValueError("CalculiX runtime receipt changed")
            data = read_json(receipt)
            self._verify_api(data)
            self._verify_images(data)
        except (OSError, TypeError, KeyError, AttributeError, RuntimeError) as error:
            raise ValueError(
                "Invalid or unavailable pinned CalculiX runtime"
            ) from error

    def _verify_api(self, data):
        required = {
            "schema_version": 1,
            "engine": "CalculiX CrunchiX",
            "version": RELEASE_VERSION,
            "architecture": self.architecture,
            "binary_path": self.path,
            "binary_sha256": self.sha256,
        }
        if any(data.get(k) != v for k, v in required.items()):
            raise ValueError("Matching native CalculiX runtime receipt required")
        probe = data["version_probe"]
        expected = {
            "arguments": [self.path, "-v"],
            "expected_exit_code": 201,
            "actual_exit_code": 201,
            "pass": True,
        }
        if (
            any(probe.get(k) != v for k, v in expected.items())
            or probe["banner"].strip() != "This is Version 2.23"
        ):
            raise ValueError("Observed source-backed CalculiX version probe required")
        sha256(probe["report_sha256"])
        source = data["source_api_reference"]
        if (
            source["source_archive_sha256"] != SOURCE_ARCHIVE_SHA256
            or source["source_archive_bytes"] != 1551289
            or source["source_archive_url"]
            != "https://www.dhondt.de/ccx_2.23.src.tar.bz2"
        ):
            raise ValueError("Pinned official CalculiX 2.23 API source required")
        proofs = source["source_evidence"]
        if len(proofs) != len(_SOURCE_PROOFS):
            raise ValueError("Complete CalculiX version and backend API proof required")
        names = set()
        for proof in proofs:
            name = Path(proof["path"]).name
            if name in names or name not in _SOURCE_PROOFS:
                raise ValueError("Unique pinned CalculiX API source proof required")
            names.add(name)
            checksum, ranges, tokens = _SOURCE_PROOFS[name]
            excerpt = "\n".join(proof["excerpts"])
            if (
                proof["sha256"] != checksum
                or proof["line_ranges"] != ranges
                or not all(token in excerpt for token in tokens)
            ):
                raise ValueError("CalculiX API source proof changed")
        backend = data["backend"]
        symbols = "\n".join(backend["defined_linked_symbols"])
        if (
            backend["selected_prospective_backend"] != "SPOOLES"
            or backend["spooles_is_statically_linked"] is not True
            or not all(
                re.search(r"(?m)^\S+ T " + name + r"$", symbols)
                for name in ("_spooles_factor", "_spooles_solve", "_spooles_cleanup")
            )
        ):
            raise ValueError("Observed linked SPOOLES backend evidence required")
        environment = data["direct_serial_environment_for_future_worker"]
        if any(environment.get(k) != v for k, v in SERIAL_ENVIRONMENT.items()):
            raise ValueError("Direct serial CalculiX environment receipt required")

    def _verify_images(self, data):
        app = Path(data["signed_distribution"]["app"])
        if (
            not app.is_absolute()
            or app.resolve(strict=True) != app
            or Path(self.path) != app / _BIN
        ):
            raise ValueError("CalculiX image path escapes its recorded app")
        images = data["library_images_including_solver"]
        if len(images) != len(_IMAGES):
            raise ValueError("Complete seven-image CalculiX library closure required")
        by_path = {}
        for image in images:
            relative = image["relative_to_app"]
            path = Path(image["path"])
            if (
                relative not in _IMAGES
                or path != app / relative
                or path in by_path
                or path.resolve(strict=True) != path
            ):
                raise ValueError("CalculiX library image path escapes or duplicates")
            mode = path.stat().st_mode
            if not stat.S_ISREG(mode):
                raise ValueError("Regular CalculiX runtime image required")
            if relative == _BIN and (
                stat.S_IMODE(mode) != 0o755 or not os.access(path, os.X_OK)
            ):
                raise ValueError("CalculiX executable mode changed or unavailable")
            sha256(image["sha256"])
            if file_digest(path, 64 * 1024 * 1024) != (image["bytes"], image["sha256"]):
                raise ValueError("Pinned CalculiX runtime image changed: " + path.name)
            if relative == _BIN and (
                image["sha256"] != self.sha256 or image["bytes"] != data["binary_bytes"]
            ):
                raise ValueError("CalculiX binary and closure identities differ")
            if (
                not _arm64_image(path, image["bytes"])
                or image["architectures"] != ["arm64"]
                or image["signature"]["exit_code"] != 0
            ):
                raise ValueError("Observed signed arm64 CalculiX image required")
            by_path[path] = image
        self._verify_edges(data, app, by_path)

    def _verify_edges(self, data, app, images):
        edges = data["resolved_library_edges"]
        observed = set()
        for edge in edges:
            origin = Path(edge["from"])
            load = edge["load_name"]
            alias = Path(edge["resolved_alias"])
            target = Path(edge["resolved_realpath"])
            name = load.removeprefix("@rpath/")
            if (
                origin not in images
                or not load.startswith("@rpath/")
                or name not in _ALIASES
                or Path(os.path.normpath(alias)) != app / _LIB / name
                or target != app / _LIB / _ALIASES[name]
                or alias.resolve(strict=True) != target
                or target not in images
                or (origin, load) in observed
            ):
                raise ValueError("CalculiX library alias or dependency escapes closure")
            observed.add((origin, load))
        required = set()
        for path, image in images.items():
            dependencies = image["dependencies"]
            if not isinstance(dependencies, list) or len(set(dependencies)) != len(
                dependencies
            ):
                raise ValueError("Unique CalculiX library dependencies required")
            required.update((path, name) for name in dependencies if name != _SYSTEM)
        if (
            observed != required
            or len(edges) != 12
            or data["system_dyld_cache_dependencies_not_file_hashed"] != [_SYSTEM]
        ):
            raise ValueError("CalculiX dependency graph differs from pinned closure")
