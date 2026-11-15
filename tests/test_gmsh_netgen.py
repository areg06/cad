"""Recorded source contracts and SYNTHETIC signatures; no native engine runs."""

import json
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aeroworkbench.adapters.gmsh import (
    NETGEN_PLAN_SHA256,
    PLAN_SHA256,
    GmshRuntime,
    _hash,
    capture_case,
    optimization_plan,
    verify_case,
)
from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.meshing import SlipMeshSettings, SurfaceSnapshot
from aeroworkbench.workers.gmsh_native import _boundary_signature

BENCHMARK = Path(__file__).resolve().parents[1] / "benchmarks/meshing"


def runtime_fixture(root):
    """Recorded runtime identity, availability is explicitly mocked by tests."""
    sdk = root / "sdk"
    sdk.mkdir()
    shutil.copyfile(BENCHMARK / "runtime.json", sdk / "runtime.json")
    receipt = json.loads((sdk / "runtime.json").read_text())
    return GmshRuntime(
        str(sdk),
        _hash((sdk / "runtime.json").read_bytes()),
        receipt["binary_sha256"],
        receipt["api_module_sha256"],
        receipt["native_library_sha256"],
    )


def synthetic_model(
    *,
    renumber=False,
    reverse_winding=False,
    perturb=False,
    duplicate=False,
    bad_name=False,
):
    """Two invented triangles and physical groups; not a valid fluid-volume mesh."""
    points = [
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        (0.0, 0.0, 2.0),
        (1.0, 0.0, 2.0),
        (0.0, 1.0, 2.0),
    ]
    if perturb:
        points[0] = (1e-12, 0.0, 0.0)
    if duplicate:
        points[1] = points[0]
    offset = 1000 if renumber else 0
    coordinates = {i + 1 + offset: p for i, p in enumerate(points)}
    triangles = {
        21: [1 + offset, 2 + offset, 3 + offset],
        22: [4 + offset, 5 + offset, 6 + offset],
    }
    if renumber:
        triangles = {
            tag: nodes[1:] + nodes[:1]
            for tag, nodes in reversed(list(triangles.items()))
        }
    if reverse_winding:
        triangles[21] = list(reversed(triangles[21]))

    def get_nodes(dim=-1, tag=-1, **_kwargs):
        tags = list(reversed(coordinates)) if dim == -1 else sorted(triangles[tag])
        return tags, [v for node in tags for v in coordinates[node]], []

    mesh = SimpleNamespace(
        getNodes=get_nodes,
        getElements=lambda _dim, tag: ([2], [[700 + tag + offset]], [triangles[tag]]),
    )
    physical = {
        (3, 1): ("fluid", [71]),
        (2, 11): ("changed_wall" if bad_name else "wall", [21]),
        (2, 12): ("farfield", [22]),
    }
    return SimpleNamespace(
        model=SimpleNamespace(
            mesh=mesh,
            getPhysicalGroups=lambda: list(reversed(physical)),
            getPhysicalName=lambda dim, tag: physical[dim, tag][0],
            getEntitiesForPhysicalGroup=lambda dim, tag: physical[dim, tag][1],
        )
    )


class GmshNetgenTests(unittest.TestCase):
    def test_recorded_registration_candidate_changes_only_netgen_option(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runtime = runtime_fixture(root)
            with patch.object(GmshRuntime, "verify_file"):
                spec, sources = capture_case(
                    root / "candidate",
                    runtime,
                    BENCHMARK / "source",
                    SlipMeshSettings(8),
                    optimization_profile="netgen_once_occ",
                )
            actual_runtime, source, settings, plan = verify_case(
                spec, root / "candidate"
            )
            self.assertEqual(actual_runtime, runtime)
            base = settings.plan(source)
            self.assertEqual(
                {k: (base[k], plan[k]) for k in base if base[k] != plan[k]},
                {"optimize_netgen": (0, 1)},
            )
            captured = json.loads(spec.settings_json)
            self.assertEqual(captured["netgen_plan_sha256"], NETGEN_PLAN_SHA256)
            self.assertEqual(captured["mesh_plan_sha256"], PLAN_SHA256)
            self.assertEqual(
                _hash(sources["netgen-plan.json"].read_bytes()), NETGEN_PLAN_SHA256
            )
            sources["netgen-plan.json"].write_bytes(b"{}")
            altered = replace(
                spec,
                inputs=tuple(
                    replace(i, sha256=_hash(b"{}"), bytes=2)
                    if i.name == "netgen-plan.json"
                    else i
                    for i in spec.inputs
                ),
            )
            with self.assertRaisesRegex(ValueError, "Frozen Netgen"):
                verify_case(altered, root / "candidate")

    def test_recorded_baseline_old_settings_without_profile_still_verify(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runtime = runtime_fixture(root)
            with patch.object(GmshRuntime, "verify_file"):
                spec, sources = capture_case(
                    root / "baseline",
                    runtime,
                    BENCHMARK / "source",
                    SlipMeshSettings(8),
                )
            self.assertNotIn("netgen-plan.json", sources)
            original = json.loads(spec.settings_json)
            self.assertNotIn("optimization_profile", original)
            self.assertEqual(
                verify_case(spec, root / "baseline")[3]["optimize_netgen"], 0
            )
            explicit = replace(
                spec,
                settings_json=canonical(
                    {**original, "optimization_profile": "baseline"}
                ),
            )
            self.assertEqual(
                verify_case(explicit, root / "baseline")[3]["optimize_netgen"], 0
            )

    def test_recorded_candidate_cannot_use_fine_or_changed_caps(self):
        source = SurfaceSnapshot.from_dict(
            json.loads((BENCHMARK / "source/source.json").read_text())
        )
        raw = {"netgen-plan.json": (BENCHMARK / "source/netgen-plan.json").read_bytes()}
        with tempfile.TemporaryDirectory() as temp:
            runtime = runtime_fixture(Path(temp))
            for settings in (
                SlipMeshSettings(16),
                SlipMeshSettings(8, max_cells=40000),
            ):
                with (
                    self.subTest(settings=settings),
                    self.assertRaisesRegex(ValueError, "exact coarse"),
                ):
                    optimization_plan(raw, source, runtime, settings, "netgen_once_occ")
            with self.assertRaisesRegex(ValueError, "Known baseline"):
                optimization_plan(
                    raw, source, runtime, SlipMeshSettings(8), "fully_discrete"
                )

    def test_synthetic_signature_ignores_node_element_ids_and_triangle_cycles(self):
        entities = {"fluid": [71], "wall": [21], "farfield": [22]}
        before = _boundary_signature(synthetic_model(), entities)
        renumbered = _boundary_signature(synthetic_model(renumber=True), entities)
        self.assertEqual(before, renumbered)
        self.assertEqual(before["boundary_groups"]["wall"]["triangles"], 1)
        self.assertNotEqual(
            before["boundary_groups"]["wall"]["signature_sha256"],
            before["boundary_groups"]["farfield"]["signature_sha256"],
        )

    def test_synthetic_signature_detects_coordinate_and_winding_change(self):
        entities = {"fluid": [71], "wall": [21], "farfield": [22]}
        before = _boundary_signature(synthetic_model(), entities)
        for changes in ({"perturb": True}, {"reverse_winding": True}):
            with self.subTest(changes=changes):
                after = _boundary_signature(synthetic_model(**changes), entities)
                self.assertNotEqual(
                    before["signature_sha256"], after["signature_sha256"]
                )
        with self.assertRaisesRegex(ValueError, "physical names"):
            _boundary_signature(synthetic_model(bad_name=True), entities)
        with self.assertRaisesRegex(ValueError, "Coincident"):
            _boundary_signature(synthetic_model(duplicate=True), entities)


if __name__ == "__main__":
    unittest.main()
