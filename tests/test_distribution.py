"""Local package reproducibility, owned removal, isolation and explicit migration."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from aeroworkbench import __version__
from aeroworkbench.adapters.distribution import (
    ROOT,
    build_package,
    inspect_install,
    install_package,
    read_package,
    uninstall_package,
)
from aeroworkbench.adapters.release_diagnostics import migrate_snapshot
from aeroworkbench.domain.model import Project


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.archive = self.path / "package.zip"
        build_package(self.archive)

    def test_two_builds_are_byte_identical_and_contain_only_declared_payload(self):
        other = self.path / "other.zip"
        build_package(other)
        self.assertEqual(self.archive.read_bytes(), other.read_bytes())
        manifest, files = read_package(self.archive)
        self.assertEqual(manifest["version"], __version__)
        self.assertIn("InitGui.py", files)
        self.assertIn("scripts/check_span_sweep.py", files)
        for name in (
            "integrations/mcp/server.py",
            "docs/cad-tool-guide.md",
            "integrations/terminal_native/shim.cpp",
            "scripts/build_terminal.py",
            "src/aeroworkbench/adapters/freecad/resources/workspace.qss",
        ):
            self.assertIn(name, files)
        self.assertFalse(
            any(
                name.endswith((".pyc", ".dylib", ".exe", ".cfg", ".pem", ".key"))
                or ".deps/" in name
                for name in files
            )
        )

    def test_install_remove_preserves_other_addons(self):
        mod = self.path / "Mod"
        foreign = mod / "OtherAddon"
        foreign.mkdir(parents=True)
        (foreign / "keep.txt").write_text("preserve")
        target = install_package(self.archive, mod)
        self.assertEqual(inspect_install(target)["name"], "AeroWorkbench")
        with self.assertRaises(FileExistsError):
            install_package(self.archive, mod)
        uninstall_package(target)
        self.assertFalse(target.exists())
        self.assertEqual((foreign / "keep.txt").read_text(), "preserve")

    def test_modified_or_unlisted_content_refuses_removal_before_any_deletion(self):
        target = install_package(self.archive, self.path / "Mod")
        sentinel = target / "my-design.FCStd"
        sentinel.write_bytes(b"private project")
        before = (target / "Init.py").read_bytes()
        with self.assertRaisesRegex(ValueError, "Unlisted"):
            uninstall_package(target)
        self.assertEqual((target / "Init.py").read_bytes(), before)
        sentinel.unlink()
        (target / "Init.py").write_text("modified source")
        with self.assertRaisesRegex(ValueError, "Modified"):
            uninstall_package(target)
        self.assertTrue((target / "package.xml").exists())

    def test_symlink_mod_or_developer_addon_is_not_adopted(self):
        mod = self.path / "linked-mod"
        mod.symlink_to(self.path, target_is_directory=True)
        with self.assertRaises(ValueError):
            install_package(self.archive, mod)
        actual = self.path / "Mod"
        actual.mkdir()
        (actual / "AeroWorkbench").symlink_to(ROOT / "freecad/AeroWorkbench")
        with self.assertRaises(FileExistsError):
            install_package(self.archive, actual)
        self.assertTrue((actual / "AeroWorkbench").is_symlink())

    def test_traversal_symlink_and_duplicate_zip_members_refuse(self):
        for index, (name, mode, duplicate) in enumerate(
            (
                ("AeroWorkbench/../escape.py", stat.S_IFREG, False),
                ("AeroWorkbench/linked", stat.S_IFLNK, False),
                ("AeroWorkbench/repeated", stat.S_IFREG, True),
            )
        ):
            archive = self.path / f"bad-{index}.zip"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(archive, "w") as stream:
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = (mode | 0o644) << 16
                    stream.writestr(entry, b"bad")
                    if duplicate:
                        stream.writestr(entry, b"duplicate")
            with self.assertRaises(ValueError):
                read_package(archive)
        self.assertFalse((self.path / "escape.py").exists())

    def test_installed_cli_uses_its_own_source_outside_checkout(self):
        target = install_package(self.archive, self.path / "Mod")
        run = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(target / "scripts/aeroworkbench_package.py"),
                "diagnose",
            ],
            cwd=self.path,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["package_version"], __version__)
        self.assertTrue(
            Path(report["package_module_file"]).is_relative_to(target.resolve())
        )
        self.assertEqual(report["host"], "not_observed_in_this_process")

    def test_schema1_snapshot_copy_migration_preserves_identity_and_source(self):
        data = json.loads((ROOT / "examples/durable-wing/wing.awb.json").read_text())[
            "project"
        ]
        self.assertEqual(data["schema_version"], 1)
        source = self.path / "old.json"
        source.write_text(json.dumps(data))
        before = source.read_bytes()
        output = self.path / "new.json"
        result = migrate_snapshot(source, output)
        self.assertEqual((result["from_schema"], result["to_schema"]), (1, 2))
        self.assertEqual(
            Project.from_json(output.read_text()).geometry,
            Project.from_json(source.read_text()).geometry,
        )
        self.assertEqual(source.read_bytes(), before)
        with self.assertRaises(FileExistsError):
            migrate_snapshot(source, output)

    def test_deliberate_future_schema_refuses_before_writing(self):
        data = json.loads((ROOT / "examples/durable-wing/wing.awb.json").read_text())[
            "project"
        ]
        data["schema_version"] = 999
        source = self.path / "future.json"
        source.write_text(json.dumps(data))
        output = self.path / "unsupported.json"
        with self.assertRaises(ValueError):
            migrate_snapshot(source, output)
        self.assertFalse(output.exists())

    def test_future_package_inventory_refuses_removal(self):
        target = install_package(self.archive, self.path / "Mod")
        data = json.loads((target / "awb-package.json").read_text())
        data["schema_version"] = 99
        (target / "awb-package.json").write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "schema"):
            uninstall_package(target)
        self.assertTrue((target / "Init.py").exists())
