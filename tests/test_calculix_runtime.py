"""SYNTHETIC runtime identity tests; no native solver or library is executed."""

import copy
import hashlib
import json
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.calculix_runtime import CalculixBinary

_THIN = b"\xcf\xfa\xed\xfe\x0c\x00\x00\x01" + b"SYNTHETIC NONRUNNABLE IMAGE" * 2
_LIB = "Contents/Resources/lib/"
_BIN = "Contents/Resources/bin/ccx"
_NAMES = (
    "libarpack.2.1.0.dylib",
    "libopenblas.0.dylib",
    "libgfortran.5.dylib",
    "libomp.dylib",
    "libquadmath.0.dylib",
    "libgcc_s.1.1.dylib",
)
_SYSTEM = "/usr/lib/libSystem.B.dylib"
_LOADS = {
    _BIN: (
        "libarpack.2.dylib",
        "liblapack.3.dylib",
        "libblas.3.dylib",
        "libgfortran.5.dylib",
        "libomp.dylib",
    ),
    _LIB + _NAMES[0]: ("libblas.3.dylib", "liblapack.3.dylib", "libgfortran.5.dylib"),
    _LIB + _NAMES[1]: ("libgfortran.5.dylib", "libomp.dylib"),
    _LIB + _NAMES[2]: ("libquadmath.0.dylib", "libgcc_s.1.1.dylib"),
}
_SOURCE_PROOF = (
    (
        "ccx_2.23.c",
        "5b3fffaa55699b61f23c86ddb6bbf016b2411e6beb9a002231338bdd041fd144",
        [[117, 150]],
        'strcmp1(argv[i],"-v")==0\nprintf("\\nThis is Version 2.23\\n\\n")\n'
        "FORTRAN(stop,());\nFORTRAN(openfile,",
    ),
    (
        "stop.f",
        "83d423df43040caa5a53d7e4417b11f7851fe4c9d6c9e435500178e1f5706c68",
        [[20, 28]],
        "call closefile\ncall exit(201)",
    ),
    (
        "closefile.f",
        "7da3727fce180dade0a260e672d2db414064cf189902e0c138c001b0ce48c651",
        [[20, 47]],
        "close(1)\nclose(5)\nclose(8)\nclose(11)",
    ),
    (
        "spooles.c",
        "4a0b16423596d64a35c510e9ebe5c5fbb6780cb1ffb9c1427a1993bd90fd1fd2",
        [[644, 718]],
        'getenv("NUMBER_OF_CPUS")\ngetenv("CCX_NPROC_EQUATION_SOLVER")\n'
        'getenv("OMP_NUM_THREADS")',
    ),
    (
        "linstatic.c",
        "5fb7bca07b59886a35ff203ed7859c96a372f803477576320f0766d9b4e85fc8",
        [[493, 505]],
        "#ifdef SPOOLES\nspooles_factor(",
    ),
)


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


class CalculixRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.app = self.root / "Synthetic.app"
        self.path = self.app / _BIN
        self.path.parent.mkdir(parents=True)
        (self.app / _LIB).mkdir()
        for relative in (_BIN, *(_LIB + name for name in _NAMES)):
            (self.app / relative).write_bytes(_THIN)
            (self.app / relative).chmod(0o755)
        # Like the observed gcc_s library, this is a one-slice FAT container.
        fat = struct.pack(">7I", 0xCAFEBABE, 1, 0x0100000C, 0, 32, len(_THIN), 4)
        (self.app / _LIB / _NAMES[-1]).write_bytes(fat + b"\0" * 4 + _THIN)
        aliases = {
            "libarpack.2.dylib": _NAMES[0],
            "liblapack.3.dylib": _NAMES[1],
            "libblas.3.dylib": _NAMES[1],
        }
        for alias, target in aliases.items():
            (self.app / _LIB / alias).symlink_to(target)
        images, edges = [], []
        for relative in (_BIN, *(_LIB + name for name in _NAMES)):
            path = self.app / relative
            raw = path.read_bytes()
            loads = _LOADS.get(relative, ())
            images.append(
                {
                    "path": str(path),
                    "relative_to_app": relative,
                    "bytes": len(raw),
                    "sha256": _hash(raw),
                    "architectures": ["arm64"],
                    "signature": {"exit_code": 0},
                    "dependencies": [*("@rpath/" + name for name in loads), _SYSTEM],
                }
            )
            for name in loads:
                # Preserve the actual receipt's harmless bin/../lib spelling.
                alias = self.path.parent / ".." / "lib" / name
                edges.append(
                    {
                        "from": str(path),
                        "load_name": "@rpath/" + name,
                        "resolved_alias": str(alias),
                        "resolved_realpath": str(alias.resolve()),
                    }
                )
        self.data = {
            "schema_version": 1,
            "engine": "CalculiX CrunchiX",
            "version": "2.23",
            "architecture": "arm64",
            "binary_path": str(self.path),
            "binary_sha256": _hash(_THIN),
            "binary_bytes": len(_THIN),
            "signed_distribution": {
                "app": str(self.app),
                "strict_deep_after_probe_exit": 99,
            },
            "version_probe": {
                "arguments": [str(self.path), "-v"],
                "expected_exit_code": 201,
                "actual_exit_code": 201,
                "pass": True,
                "banner": "\nThis is Version 2.23\n\n",
                "report_sha256": "a" * 64,
            },
            "source_api_reference": {
                "source_archive_url": "https://www.dhondt.de/ccx_2.23.src.tar.bz2",
                "source_archive_sha256": (
                    "9c88385c10fb04f5dc6c4e98027a51bebdd8aee3920e05190d6c1dd08357d6e7"
                ),
                "source_archive_bytes": 1551289,
                "source_evidence": [
                    {
                        "path": name,
                        "sha256": checksum,
                        "line_ranges": ranges,
                        "excerpts": [excerpt],
                    }
                    for name, checksum, ranges, excerpt in _SOURCE_PROOF
                ],
            },
            "backend": {
                "selected_prospective_backend": "SPOOLES",
                "spooles_is_statically_linked": True,
                "defined_linked_symbols": [
                    "00001 T _spooles_factor",
                    "00002 T _spooles_solve",
                    "00003 T _spooles_cleanup",
                ],
            },
            "direct_serial_environment_for_future_worker": {
                "PYTHONDONTWRITEBYTECODE": "1",
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "NUMBER_OF_CPUS": "1",
                "CCX_NPROC_EQUATION_SOLVER": "1",
                "CCX_NPROC_STIFFNESS": "1",
                "CCX_NPROC_RESULTS": "1",
                "LC_ALL": "C",
            },
            "library_images_including_solver": images,
            "resolved_library_edges": edges,
            "system_dyld_cache_dependencies_not_file_hashed": [_SYSTEM],
        }
        self.receipt = self.root / "runtime.json"
        self.binary = self.pin(self.data)

    def pin(self, data):
        raw = json.dumps(data).encode()
        self.receipt.write_bytes(raw)
        return CalculixBinary(self.path, _hash(_THIN), self.receipt, _hash(raw))

    def test_synthetic_identity_is_read_only_without_whole_app_admission(self):
        with patch("subprocess.Popen") as popen, patch("subprocess.run") as run:
            self.assertIsNone(self.binary.verify_file())
        popen.assert_not_called()
        run.assert_not_called()
        self.assertEqual(self.binary.release_version, "2.23")
        self.assertEqual(self.binary.architecture, "arm64")
        self.assertEqual(
            self.binary.version, "2.23;arm64;serial;sha256=" + _hash(_THIN)
        )
        environment = self.binary.serial_environment
        environment["OMP_NUM_THREADS"] = "99"
        self.assertEqual(self.binary.serial_environment["OMP_NUM_THREADS"], "1")

    def test_synthetic_receipt_pin_and_file_hash_change_refused(self):
        self.receipt.write_bytes(self.receipt.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "receipt changed"):
            self.binary.verify_file()
        self.binary = self.pin(self.data)
        self.path.write_bytes(_THIN + b"changed")
        with self.assertRaisesRegex(ValueError, "image changed"):
            self.binary.verify_file()

    def test_synthetic_dependency_hash_change_refused(self):
        (self.app / _LIB / _NAMES[1]).write_bytes(_THIN + b"library changed")
        with self.assertRaisesRegex(ValueError, "image changed"):
            self.binary.verify_file()

    def test_synthetic_alias_escape_with_matching_bytes_refused(self):
        outside = self.root / "same-bytes.dylib"
        outside.write_bytes(_THIN)
        alias = self.app / _LIB / "libblas.3.dylib"
        alias.unlink()
        alias.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "alias or dependency escapes"):
            self.binary.verify_file()

    def test_synthetic_recorded_image_escape_refused_even_if_repinned(self):
        outside = self.root / "outside.dylib"
        outside.write_bytes(_THIN)
        self.data["library_images_including_solver"][1]["path"] = str(outside)
        with self.assertRaisesRegex(ValueError, "path escapes"):
            self.pin(self.data).verify_file()

    def test_synthetic_executable_permission_and_symlink_refused(self):
        self.path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "executable mode"):
            self.binary.verify_file()
        self.path.chmod(0o755)
        actual = self.root / "copy"
        actual.write_bytes(_THIN)
        self.path.unlink()
        self.path.symlink_to(actual)
        with self.assertRaisesRegex(ValueError, "path escapes"):
            self.binary.verify_file()

    def test_synthetic_missing_dependency_and_edge_refused(self):
        for key in ("library_images_including_solver", "resolved_library_edges"):
            changed = copy.deepcopy(self.data)
            changed[key].pop()
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.pin(changed).verify_file()

    def test_synthetic_semantic_probe_source_backend_thread_changes_refused(self):
        variants = []
        for field, value in (
            ("actual_exit_code", 0),
            ("expected_exit_code", 0),
            ("banner", "This is Version 2.24"),
            ("pass", False),
        ):
            data = copy.deepcopy(self.data)
            data["version_probe"][field] = value
            variants.append(data)
        data = copy.deepcopy(self.data)
        data["source_api_reference"]["source_archive_sha256"] = "0" * 64
        variants.append(data)
        data = copy.deepcopy(self.data)
        data["source_api_reference"]["source_evidence"][0]["excerpts"] = ["unproved"]
        variants.append(data)
        data = copy.deepcopy(self.data)
        data["backend"]["defined_linked_symbols"].pop()
        variants.append(data)
        data = copy.deepcopy(self.data)
        data["direct_serial_environment_for_future_worker"]["OMP_NUM_THREADS"] = "2"
        variants.append(data)
        for index, data in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.pin(data).verify_file()

    def test_synthetic_wrong_architecture_and_truncated_fat_refused(self):
        path = self.app / _LIB / _NAMES[-1]
        for raw in (
            b"ELF-not-Mach-O",
            struct.pack(">7I", 0xCAFEBABE, 1, 0x0100000C, 0, 1024, 100, 4),
        ):
            path.write_bytes(raw)
            data = copy.deepcopy(self.data)
            data["library_images_including_solver"][-1].update(
                bytes=len(raw), sha256=_hash(raw)
            )
            with self.subTest(raw=raw[:8]), self.assertRaisesRegex(ValueError, "arm64"):
                self.pin(data).verify_file()

    def test_absolute_paths_and_valid_pins_required(self):
        for change in (
            {"path": "ccx"},
            {"receipt_path": "runtime.json"},
            {"sha256": "invalid"},
            {"path": None},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.binary, **change)

    def test_synthetic_malformed_receipt_raises_value_error(self):
        for data in (
            [],
            {**self.data, "version_probe": []},
            {**self.data, "signed_distribution": {}},
        ):
            with self.subTest(data=type(data).__name__), self.assertRaises(ValueError):
                self.pin(data).verify_file()


if __name__ == "__main__":
    unittest.main()
