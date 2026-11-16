"""SYNTHETIC input/deck checks only; no CalculiX, FreeCAD or FE execution."""

import math
import unittest
from dataclasses import replace
from unittest.mock import patch

from aeroworkbench.adapters.calculix_beam_input import (
    MAX_DECK_BYTES,
    generate_deck,
    verify_deck,
)
from aeroworkbench.adapters.calculix_beam_mesh import generate_mesh
from aeroworkbench.domain.structures import IsotropicMaterial, RectangularBeam


def block_lines(raw, header):
    lines = raw.decode().splitlines()
    start = lines.index(header) + 1
    end = next(
        (i for i in range(start, len(lines)) if lines[i].startswith("*")), len(lines)
    )
    return lines[start:end]


def replace_block(raw, header, records):
    lines = raw.decode().splitlines()
    start = lines.index(header) + 1
    end = next(
        (i for i in range(start, len(lines)) if lines[i].startswith("*")), len(lines)
    )
    return ("\n".join(lines[:start] + list(records) + lines[end:]) + "\n").encode()


class BeamDeckTests(unittest.TestCase):
    def setUp(self):
        self.beam = RectangularBeam(1, 0.02, 0.02)
        self.material = IsotropicMaterial(
            "SYNTHETIC test-only definition",
            2e11,
            0.3,
            7850,
            "SYNTHETIC mathematical inputs; not measured alloy properties",
        )
        self.mesh = generate_mesh(self.beam, (2, 1, 1))
        self.raw = generate_deck(self.beam, self.material, self.mesh, -1)

    def verify(self, raw):
        return verify_deck(raw, self.beam, self.material, self.mesh, -1)

    def test_registered_levels_wrap_actual_connectivity_and_groups(self):
        for divisions, nodes, elements, face in (
            ((10, 1, 1), 128, 10, 8),
            ((20, 2, 2), 621, 80, 21),
            ((40, 4, 4), 3665, 640, 65),
        ):
            with self.subTest(divisions=divisions):
                mesh = generate_mesh(self.beam, divisions)
                raw = generate_deck(self.beam, self.material, mesh, -1)
                report = verify_deck(raw, self.beam, self.material, mesh, -1)
                self.assertEqual(
                    (report["nodes"], report["elements"]), (nodes, elements)
                )
                self.assertEqual(
                    report["groups"], {"NALL": nodes, "FIXED": face, "TIP": face}
                )
                self.assertEqual(report["native_execution"], "UNRUN")
                self.assertEqual(report["rigid_body_rank"], 6)
                rounding = report["input_rounding"]
                self.assertLessEqual(rounding["maximum_real_token_characters"], 20)
                self.assertLessEqual(rounding["maximum_coordinate_abs_error_m"], 1e-12)
                self.assertLessEqual(rounding["force_resultant_abs_error_N"], 1e-12)
                self.assertLessEqual(rounding["moment_resultant_abs_error_N_m"], 1e-12)
                cell_rows = block_lines(raw, "*ELEMENT,TYPE=C3D20R,ELSET=EALL")
                for i, (first, second) in enumerate(
                    zip(cell_rows[::2], cell_rows[1::2])
                ):
                    self.assertTrue(first.endswith(","))
                    a, b = first[:-1].split(","), second.split(",")
                    self.assertEqual((len(a), len(b)), (16, 5))
                    self.assertEqual(int(a[0]), i + 1)
                    self.assertEqual(tuple(map(int, a[1:] + b)), mesh.elements[i])
                for name in ("NALL", "FIXED", "TIP"):
                    self.assertTrue(
                        all(
                            len(line.split(",")) <= 16
                            for line in block_lines(raw, "*NSET,NSET=" + name)
                        )
                    )
                self.assertNotIn(b"*DLOAD", raw)
                self.assertNotIn(b"*NODE FILE", raw)
                self.assertEqual(raw.count(b"*STEP,"), 1)

    def test_verifier_accepts_equivalent_field_spelling_without_generating(self):
        fixed = block_lines(self.raw, "*NSET,NSET=FIXED")[0].split(",")
        raw = replace_block(self.raw, "*NSET,NSET=FIXED", [",".join(reversed(fixed))])
        raw = replace_block(raw, "*ELASTIC", ["2D11,0.3"])
        raw = raw.replace(
            b"*ELEMENT,TYPE=C3D20R,ELSET=EALL", b"*ELEMENT,ELSET=EALL,TYPE=C3D20R"
        )
        with patch(
            "aeroworkbench.adapters.calculix_beam_input.generate_deck",
            side_effect=AssertionError("Verifier must not regenerate"),
        ):
            self.assertEqual(self.verify(raw)["status"], "PASS")

    def test_parsed_consistent_forces_have_both_signs_and_correct_moment(self):
        loads = [
            (int(n), int(dof), float(f))
            for n, dof, f in (
                line.split(",") for line in block_lines(self.raw, "*CLOAD")
            )
        ]
        self.assertEqual({dof for _, dof, _ in loads}, {3})
        self.assertEqual(len({node for node, _, _ in loads}), len(loads))
        self.assertTrue(any(f > 0 for _, _, f in loads))
        self.assertTrue(any(f < 0 for _, _, f in loads))
        force = math.fsum(f for _, _, f in loads)
        mx = math.fsum(self.mesh.nodes[n - 1][1] * f for n, _, f in loads)
        my = math.fsum(-self.mesh.nodes[n - 1][0] * f for n, _, f in loads)
        self.assertAlmostEqual(force, -1, delta=1e-12)
        self.assertAlmostEqual(mx, 0, delta=1e-12)
        self.assertAlmostEqual(my, 1, delta=1e-12)
        report = self.verify(self.raw)
        self.assertEqual(report["applied_force_N"], [0, 0, force])
        self.assertEqual(report["applied_moment_N_m"], [mx, my, 0])

    def test_equal_force_resultant_cannot_hide_changed_torsional_moment(self):
        records = [line.split(",") for line in block_lines(self.raw, "*CLOAD")]
        a = next(
            i
            for i, row in enumerate(records)
            if self.mesh.nodes[int(row[0]) - 1][1] == -0.01
        )
        b = next(
            i
            for i, row in enumerate(records)
            if self.mesh.nodes[int(row[0]) - 1][1] == 0.01
        )
        records[a][2] = repr(float(records[a][2]) + 0.01)
        records[b][2] = repr(float(records[b][2]) - 0.01)
        self.assertAlmostEqual(math.fsum(float(row[2]) for row in records), -1)
        self.assertGreater(
            abs(
                math.fsum(
                    self.mesh.nodes[int(row[0]) - 1][1] * float(row[2])
                    for row in records
                )
            ),
            1e-5,
        )
        with self.assertRaisesRegex(ValueError, "CLOAD"):
            self.verify(
                replace_block(self.raw, "*CLOAD", [",".join(row) for row in records])
            )

    def test_missing_material_mesh_or_incomplete_supports_are_refused(self):
        for material, mesh, dofs in (
            (None, self.mesh, (1, 2, 3)),
            (self.material.to_dict(), self.mesh, (1, 2, 3)),
            (self.material, None, (1, 2, 3)),
            (self.material, replace(self.mesh, fixed=()), (1, 2, 3)),
            (self.material, self.mesh, (1, 2)),
            (self.material, self.mesh, (1, 2, 2)),
            (self.material, self.mesh, (True, 2, 3)),
        ):
            with (
                self.subTest(material=type(material), dofs=dofs),
                self.assertRaises(ValueError),
            ):
                generate_deck(self.beam, material, mesh, -1, support_dofs=dofs)

    def test_forged_fixed_or_tip_group_preserving_count_is_refused(self):
        for name, foreign in (("FIXED", self.mesh.tip[0]), ("TIP", self.mesh.fixed[0])):
            header = "*NSET,NSET=" + name
            group = block_lines(self.raw, header)[0].split(",")
            group[0] = str(foreign)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "group"):
                self.verify(replace_block(self.raw, header, [",".join(group)]))

    def test_changed_source_coordinates_or_connectivity_are_refused(self):
        nodes = block_lines(self.raw, "*NODE")
        a = nodes[0].split(",")
        a[1] = "0.001"
        nodes[0] = ",".join(a)
        with self.assertRaisesRegex(ValueError, "coordinates"):
            self.verify(replace_block(self.raw, "*NODE", nodes))
        cells = block_lines(self.raw, "*ELEMENT,TYPE=C3D20R,ELSET=EALL")
        a = cells[0][:-1].split(",")
        a[3], a[4] = a[4], a[3]
        cells[0] = ",".join(a) + ","
        with self.assertRaisesRegex(ValueError, "connectivity"):
            self.verify(
                replace_block(self.raw, "*ELEMENT,TYPE=C3D20R,ELSET=EALL", cells)
            )

    def test_field_overflow_and_alternative_element_wrapping_are_refused(self):
        header = "*ELEMENT,TYPE=C3D20R,ELSET=EALL"
        cells = block_lines(self.raw, header)
        first, second = cells[:2]
        variants = [
            [first + second, *cells[2:]],
            [first[:-1], second, *cells[2:]],
            [
                ",".join(first[:-1].split(",")[:-1]) + ",",
                first[:-1].split(",")[-1] + "," + second,
                *cells[2:],
            ],
        ]
        for records in variants:
            with self.subTest(records=records[:1]), self.assertRaises(ValueError):
                self.verify(replace_block(self.raw, header, records))
        group = block_lines(self.raw, "*NSET,NSET=NALL")
        overflow = group[0] + "," + group[1].split(",")[0]
        with self.assertRaisesRegex(ValueError, "16"):
            self.verify(
                replace_block(self.raw, "*NSET,NSET=NALL", [overflow, *group[1:]])
            )

    def test_material_support_load_and_output_tampering_are_refused(self):
        for header, records in (
            ("*ELASTIC", ["2e8,0.3"]),
            ("*DENSITY", ["7.85"]),
            ("*BOUNDARY", ["FIXED,1,2,0"]),
            ("*BOUNDARY", ["FIXED,1,3,0.001"]),
            ("*CLOAD", block_lines(self.raw, "*CLOAD")[:-1]),
            ("*NODE PRINT,NSET=FIXED,GLOBAL=YES", ["U"]),
            ("*EL PRINT,ELSET=EALL,GLOBAL=YES", ["S"]),
        ):
            with (
                self.subTest(header=header, records=records),
                self.assertRaises(ValueError),
            ):
                self.verify(replace_block(self.raw, header, records))
        for before, after in (
            (b"GLOBAL=YES", b"GLOBAL=NO"),
            (b"NLGEOM=NO", b"NLGEOM=YES"),
            (b"SOLVER=SPOOLES", b"SOLVER=PARDISO"),
        ):
            with self.subTest(after=after), self.assertRaises(ValueError):
                self.verify(self.raw.replace(before, after, 1))

    def test_duplicate_records_unsupported_keywords_and_bad_bytes_are_refused(self):
        for header in ("*NODE", "*CLOAD"):
            records = block_lines(self.raw, header)
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.verify(replace_block(self.raw, header, records + records[:1]))
        for raw in (
            self.raw + b"*STEP,NLGEOM=NO\n",
            self.raw.replace(b"*CLOAD\n", b"*DLOAD\n"),
            self.raw.replace(b"*NODE\n", b"*INCLUDE,INPUT=other.inp\n"),
            self.raw.replace(b"\n", b"\r\n"),
            self.raw.replace(b"*NODE\n", b"*NODE\f"),
            self.raw + b"\xff\n",
            b"x" * (MAX_DECK_BYTES + 1),
            replace_block(self.raw, "*DENSITY", ["NaN"]),
        ):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                self.verify(raw)

    def test_native_twenty_column_width_and_truncated_exponents_are_refused(self):
        # Python sees the expected7850, but native F20.0 would read only
        # '7.850000000000000E+0', changing the exponent and the density.
        token = "7.850000000000000E+03"
        self.assertGreater(len(token), 20)
        self.assertEqual(float(token), self.material.density_kg_m3)
        with self.assertRaisesRegex(ValueError, "20 characters"):
            self.verify(replace_block(self.raw, "*DENSITY", [token]))
        with self.assertRaises(ValueError):
            self.verify(replace_block(self.raw, "*DENSITY", ["7.8500000000000E+"]))
        for line in block_lines(self.raw, "*NODE"):
            for value in line.split(",")[1:]:
                self.assertLessEqual(len(value), 20)

    def test_nondecimal_source_geometry_retains_declared_input_rounding_bound(self):
        beam = RectangularBeam(
            1.234567890123456, 0.02345678901234567, 0.02123456789012345
        )
        mesh = generate_mesh(beam, (3, 1, 1))
        raw = generate_deck(beam, self.material, mesh, -1)
        report = verify_deck(raw, beam, self.material, mesh, -1)
        self.assertGreater(
            report["input_rounding"]["maximum_coordinate_abs_error_m"], 0
        )
        self.assertLess(
            report["input_rounding"]["maximum_coordinate_abs_error_m"], 1e-12
        )


if __name__ == "__main__":
    unittest.main()
