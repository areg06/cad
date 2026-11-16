"""Wing mesh/deck and SYNTHETIC U/RF bookkeeping tests; no native solve."""

import copy
import unittest

from aeroworkbench.adapters.calculix_wing_data import (
    WingOutput,
    assess_wing_output,
    parse_wing_dat,
)
from aeroworkbench.adapters.calculix_wing_input import (
    generate_wing_mesh,
    read_wing_mesh,
    verify_wing_deck,
    wing_deck,
)
from aeroworkbench.domain.load_transfer import (
    AeroLoadCase,
    PressurePatch,
    WingGeometry,
    map_loads,
    to_solver,
)
from aeroworkbench.domain.structures import IsotropicMaterial
from aeroworkbench.domain.validation import new_id


def fixture():
    geometry = WingGeometry(new_id(), new_id(), 0.2, 1, 0.04)
    case = AeroLoadCase(
        new_id(),
        "SYNTHETIC bookkeeping patch",
        geometry,
        "analytic load, no native result",
        pressures=(
            PressurePatch(0.05, 0.15, 0.13, 0.87, 101225, 101325, "chosen analytic Pa"),
        ),
    )
    mesh = generate_wing_mesh(geometry, (2, 2, 2))
    material = IsotropicMaterial(
        "Mathematical material",
        200e9,
        0.3,
        7850,
        "chosen reference values, not measured hardware",
    )
    mapping = map_loads(case, mesh.receiver, geometry)
    raw = wing_deck(mesh, material, mapping)
    return mesh, material, mapping, raw, verify_wing_deck(raw, mesh, material, mapping)


def synthetic_fields(mesh, report):
    # An analytic support force and force pair balance this patch; these are
    # deliberately injected vectors, not a stiffness solution or solver result.
    cload = {
        row["node"]: tuple(row["force_N"])
        for row in report["decoded_nodal_loads_solver_N"]
    }
    reactions = {node: [0.0, 0.0, 0.0] for node in mesh.fixed}

    def at(x, z):
        return next(
            n
            for n in mesh.fixed
            if abs(to_solver(mesh.nodes[n - 1])[0] - x) < 1e-12
            and abs(to_solver(mesh.nodes[n - 1])[2] - z) < 1e-12
        )

    # FRD root resultant(0,0,7.4), moment(3.7,-.74,0) aboutleadingedgeorigin.
    for n, force in (
        (at(0.1, 0), (0, 0, 7.4)),
        (at(0.1, -0.02), (0, 92.5, 0)),
        (at(0.1, 0.02), (0, -92.5, 0)),
    ):
        reactions[n] = list(to_solver(force))
    raw = {
        n: tuple(a + b for a, b in zip(reactions[n], cload.get(n, (0, 0, 0))))
        for n in mesh.fixed
    }
    u = {
        n: tuple(v * 1e-9 for v in cload.get(n, (0, 0, 0)))
        if n not in mesh.fixed
        else (0, 0, 0)
        for n in range(1, len(mesh.nodes) + 1)
    }
    return WingOutput(u, raw)


def synthetic_dat(output):
    lines = [
        "STEP 1",
        "INCREMENT 1",
        " displacements (vx,vy,vz) for set NALL and time 1.000000E+00",
    ]
    lines += [
        f"{n:10d}" + "".join(f"{v:13.6E}" for v in row)
        for n, row in sorted(output.displacements.items())
    ]
    lines += [" forces (fx,fy,fz) for set FIXED and time 1.000000E+00"]
    lines += [
        f"{n:10d}" + "".join(f"{v:13.6E}" for v in row)
        for n, row in sorted(output.printed_external_RF.items())
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


class WingInputTests(unittest.TestCase):
    def test_mesh_affine_coverage_receiver_binding_and_native_deck_roundtrip(self):
        mesh, material, mapping, raw, report = fixture()
        self.assertEqual(read_wing_mesh(mesh.to_dict()), mesh)
        self.assertEqual(
            (len(mesh.nodes), len(mesh.elements), len(mesh.fixed)), (27, 8, 9)
        )
        self.assertEqual(report["mesh_validation"]["constraint_rank"], 6)
        self.assertTrue(report["fixed_loaded_nodes"])
        self.assertLessEqual(report["maximum_real_token_characters"], 20)
        # Semantic verification accepts harmless source comments, not byte equality.
        changed = raw.replace(b"*NODE\n", b"** SYNTHETIC test comment\n*NODE\n", 1)
        self.assertEqual(
            verify_wing_deck(changed, mesh, material, mapping)[
                "decoded_load_totals_FRD"
            ],
            report["decoded_load_totals_FRD"],
        )

    def test_bad_mesh_orientation_sharing_units_and_clamp_refuse(self):
        mesh, *_ = fixture()
        raw = mesh.to_dict()
        for key, value in (
            ("length_unit", "mm"),
            ("fixed_nodes", []),
            ("schema_version", True),
        ):
            changed = copy.deepcopy(raw)
            changed[key] = value
            with self.assertRaises(ValueError):
                read_wing_mesh(changed)
        changed = copy.deepcopy(raw)
        changed["elements"][0][0], changed["elements"][0][1] = (
            changed["elements"][0][1],
            changed["elements"][0][0],
        )
        with self.assertRaises(ValueError):
            read_wing_mesh(changed)
        changed = copy.deepcopy(raw)
        changed["nodes_m"][0] = None
        with self.assertRaises(ValueError):
            read_wing_mesh(changed)

    def test_native_deck_refuses_changed_load_units_material_and_boundary(self):
        mesh, material, mapping, raw, _ = fixture()
        cases = [
            raw.replace(b"2.0000000000000E+11", b"2.1000000000000E+11"),
            raw.replace(b"FIXED,1,3,0", b"FIXED,1,2,0"),
            raw.replace(b"*CLOAD", b"*DLOAD"),
            raw.replace(b"TYPE=C3D8", b"TYPE=C3D8R"),
            raw.replace(
                b"*STEP,NLGEOM=NO", b"*TRANSFORM,NSET=NALL\n1,0,0\n*STEP,NLGEOM=NO"
            ),
        ]
        lines = raw.splitlines()
        i = lines.index(b"*CLOAD") + 1
        fields = lines[i].split(b",")
        fields[1] = b"4"
        lines[i] = b",".join(fields)
        cases.append(b"\n".join(lines) + b"\n")
        for changed in cases:
            with self.assertRaises(ValueError):
                verify_wing_deck(changed, mesh, material, mapping)


class SyntheticNativeWingOutputTests(unittest.TestCase):
    def test_root_cload_is_subtracted_from_printed_RF_not_dropped(self):
        mesh, _, mapping, _, report = fixture()
        fields = synthetic_fields(mesh, report)
        output = parse_wing_dat(synthetic_dat(fields), mesh)
        assessed = assess_wing_output(mesh, mapping, report, output)
        self.assertEqual(assessed["status"], "PASS")
        self.assertNotEqual(
            assessed["raw_printed_RF_FRD"]["force_N"],
            assessed["physical_support_reaction_FRD"]["force_N"],
        )
        self.assertGreater(abs(assessed["applied_CLOAD_on_FIXED_FRD"]["force_N"][2]), 0)
        # Deliberately losing root-load accounting makes this real sign/offset
        # error visible, even though the force was applied at zero displacement.
        incorrect = copy.deepcopy(report)
        for row in incorrect["decoded_nodal_loads_solver_N"]:
            if row["node"] in mesh.fixed:
                row["force_N"] = [0, 0, 0]
        self.assertEqual(
            assess_wing_output(mesh, mapping, incorrect, output)["status"], "FAIL"
        )

    def test_reaction_sign_error_missing_duplicate_or_nonfinite_DAT_refuses(self):
        mesh, _, mapping, _, report = fixture()
        fields = synthetic_fields(mesh, report)
        changed = WingOutput(
            fields.displacements,
            {
                n: tuple(-v for v in row)
                for n, row in fields.printed_external_RF.items()
            },
        )
        self.assertEqual(
            assess_wing_output(mesh, mapping, report, changed)["status"], "FAIL"
        )
        raw = synthetic_dat(fields)
        lines = raw.splitlines()
        first = lines[3]
        for invalid in (
            raw + b"1 0 0 0\n",
            raw.replace(first + b"\n", b"", 1),
            raw.replace(first + b"\n", first + b"\n" + first + b"\n", 1),
            raw.replace(b"1.000000E+00", b"nan", 1),
        ):
            with self.assertRaises(ValueError):
                parse_wing_dat(invalid, mesh)


if __name__ == "__main__":
    unittest.main()
