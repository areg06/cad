"""Independent analytic transfer checks; no CAD or structural solver runs."""

import copy
import unittest
from dataclasses import replace

from aeroworkbench.domain.load_transfer import (
    AeroLoadCase,
    PressurePatch,
    ReceiverGrid,
    SectionLine,
    WingGeometry,
    conservation,
    map_loads,
    mirror_moment,
    mirror_vector,
    source_totals,
    to_solver,
)
from aeroworkbench.domain.validation import new_id


def geometry(side="right"):
    return WingGeometry(new_id(), new_id(), 0.2, 1, 0.04, side)


def receiver(g, xs=(0, 0.04, 0.09, 0.2), ys=None):
    ys = ys or (
        (0, 0.11, 0.42, 0.73, 1)
        if g.side == "right"
        else (-1, -0.62, -0.17, 0, 0.2, 0.71, 1)
    )
    return ReceiverGrid(
        g,
        xs,
        ys,
        tuple(
            tuple(1 + i * len(ys) + j for j in range(len(ys))) for i in range(len(xs))
        ),
    )


def pressure(g, **kwargs):
    patches = tuple(
        PressurePatch(
            x0, x1, y0, y1, 101225, 101325, "prescribed mathematical pressure"
        )
        for x0, x1 in ((0.05, 0.092), (0.092, 0.15))
        for y0, y1 in ((0.13, 0.31), (0.31, 0.87))
    )
    return AeroLoadCase(
        new_id(),
        "Constant pressure patch",
        g,
        "analytic pressure source, not CFD",
        pressures=patches,
        **kwargs,
    )


def sectional(g, **kwargs):
    ys = (0, 0.17, 0.58, 1)
    line = SectionLine(
        0.05,
        ys,
        tuple((-(1 + 2 * y), 0, -(2 + 6 * y)) for y in ys),
        "prescribed linear q(y) N/m",
    )
    return AeroLoadCase(
        new_id(),
        "Asymmetric sectional load",
        g,
        "analytic section source, not CFD",
        sections=(line,),
        **kwargs,
    )


class ConservativeTransferTests(unittest.TestCase):
    def assert_vector(self, actual, expected, places=12):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, places=places)

    def test_constant_absolute_pressure_patch_nonmatching_grids_has_hand_totals(self):
        g = geometry()
        case = pressure(g)
        target = receiver(g)
        mapped = map_loads(case, target, g)
        for totals in (source_totals(case), mapped["mapped_totals"]):
            self.assert_vector(totals["force_N"], (0, 0, -7.4))
            self.assert_vector(totals["moment_N_m"], (-3.7, 0.74, 0))
        self.assertEqual(mapped["mapping_checks"]["status"], "PASS")
        self.assertTrue(all(row["force_N"][2] <= 0 for row in mapped["nodal_loads"]))
        self.assertEqual(len(mapped["nodal_loads"]), len(target.positions))

    def test_asymmetric_section_conserves_all_three_nonzero_moments(self):
        g = geometry()
        case = sectional(g)
        mapped = map_loads(case, receiver(g), g)
        for totals in (source_totals(case), mapped["mapped_totals"]):
            self.assert_vector(totals["force_N"], (-2, 0, -5))
            self.assert_vector(totals["moment_N_m"], (-3, 0.29, 7 / 6))

    def test_section_exactly_on_receiver_edge_has_one_owner_not_double_force(self):
        g = geometry()
        case = sectional(g)
        for xs in ((0, 0.05, 0.1, 0.15, 0.2), (0, 0.02, 0.05, 0.13, 0.2), (0, 0.2)):
            mapped = map_loads(case, receiver(g, xs), g)
            self.assert_vector(mapped["mapped_totals"]["force_N"], (-2, 0, -5))
            self.assert_vector(mapped["mapped_totals"]["moment_N_m"], (-3, 0.29, 7 / 6))

    def test_explicit_mirror_has_polar_force_axial_moment_and_no_implicit_doubling(
        self,
    ):
        g = geometry("full")
        for make, force, moment in (
            (pressure, (0, 0, -14.8), (0, 1.48, 0)),
            (sectional, (-4, 0, -10), (0, 0.58, 0)),
        ):
            half = make(g)
            full = replace(half, symmetry="mirror_y")
            actual = map_loads(full, receiver(g), g)["mapped_totals"]
            self.assert_vector(actual["force_N"], force)
            self.assert_vector(actual["moment_N_m"], moment)
            self.assertAlmostEqual(source_totals(half)["force_N"][2] * 2, force[2])
        self.assertEqual(mirror_vector((2, 3, 5)), (2, -3, 5))
        self.assertEqual(mirror_moment((2, 3, 5)), (-2, 3, -5))
        self.assertEqual(full.effective_loads()[1][1].stations_m[0], -1)

    def test_force_moment_rotation_and_nonzero_origin_are_explicit(self):
        g = geometry()
        case = sectional(g)
        actual = map_loads(case, receiver(g), g, origin_m=(0.1, -0.2, 0.03))[
            "mapped_totals"
        ]
        self.assert_vector(actual["moment_N_m"], (-4, -0.15, 47 / 30))
        self.assert_vector(to_solver((-2, 0, -5)), (0, -2, 5))
        self.assert_vector(to_solver((-3, 0.29, 7 / 6)), (0.29, -3, -7 / 6))
        self.assertEqual(to_solver(to_solver((2, 3, 5))), (2, 3, 5))

    def test_gauge_reference_and_known_top_normal_produce_correct_force_sign(self):
        g = geometry()
        a = pressure(g)
        gauge = replace(
            a,
            pressures=tuple(
                replace(p, pressure_Pa=-100, reference_Pa=0, mode="gauge")
                for p in a.pressures
            ),
        )
        self.assertEqual(source_totals(a), source_totals(gauge))
        positive = replace(
            a,
            pressures=tuple(
                replace(p, pressure_Pa=100, reference_Pa=0, mode="gauge")
                for p in a.pressures
            ),
        )
        self.assert_vector(source_totals(positive)["force_N"], (0, 0, 7.4))
        for normal in ((0, 0, 1), (0, 0, -2), (0, 1, 0)):
            with self.assertRaises(ValueError):
                replace(a.pressures[0], normal=normal)
        with self.assertRaises(ValueError):
            replace(a.pressures[0], mode="gauge", reference_Pa=101325)

    def test_source_and_receiver_roundtrip_preserve_provenance_and_units(self):
        g = geometry()
        case = sectional(g)
        target = receiver(g)
        self.assertEqual(AeroLoadCase.from_dict(case.to_dict()), case)
        self.assertEqual(ReceiverGrid.from_dict(target.to_dict()), target)
        original = map_loads(case, target, g)
        self.assertEqual(
            map_loads(
                AeroLoadCase.from_dict(case.to_dict()),
                ReceiverGrid.from_dict(target.to_dict()),
                WingGeometry.from_dict(g.to_dict()),
            ),
            original,
        )

    def test_stale_or_unmatched_geometry_refuses_before_transfer(self):
        g = geometry()
        case = pressure(g)
        target = receiver(g)
        for stale in (
            replace(g, revision_id=new_id()),
            replace(g, component_id=new_id()),
            replace(g, thickness_m=0.03),
        ):
            with self.assertRaisesRegex(ValueError, "stale"):
                map_loads(case, target, stale)
            with self.assertRaisesRegex(ValueError, "stale"):
                map_loads(case, replace(target, geometry=stale), g)

    def test_schema_units_CFD_couples_and_missing_sample_arrays_refuse(self):
        g = geometry()
        raw = sectional(g).to_dict()
        for key, value in (
            ("schema_version", True),
            ("schema_version", 2),
            ("frame", "cfd_aft_right_up"),
            ("kind", "CFD_pressure"),
            ("independent_couples", [[1, 2, 3]]),
            ("sections", None),
        ):
            changed = copy.deepcopy(raw)
            changed[key] = value
            with self.assertRaises(ValueError):
                AeroLoadCase.from_dict(changed)
        changed = copy.deepcopy(raw)
        changed["units"]["length"] = "mm"
        with self.assertRaises(ValueError):
            AeroLoadCase.from_dict(changed)
        changed = copy.deepcopy(raw)
        changed["sections"][0]["stations_m"] = None
        with self.assertRaises(ValueError):
            AeroLoadCase.from_dict(changed)

    def test_invalid_patch_overlap_receiver_coverage_and_duplicate_ids_refuse(self):
        g = geometry()
        case = pressure(g)
        target = receiver(g)
        with self.assertRaises(ValueError):
            replace(case, pressures=(case.pressures[0], case.pressures[0]))
        with self.assertRaises(ValueError):
            replace(target, xs_m=(0, 0.04, 0.09, 0.19))
        with self.assertRaises(ValueError):
            replace(target, node_ids=(target.node_ids[0],) * len(target.xs_m))
        with self.assertRaises(ValueError):
            replace(case, symmetry="mirror_y")

    def test_sign_and_metre_millimetre_resultant_errors_cannot_pass(self):
        source = {"force_N": [-2, 0, -5], "moment_N_m": [-3, 0.29, 7 / 6]}
        for force, moment in (
            ([2, 0, 5], source["moment_N_m"]),
            (source["force_N"], [-3000, 290, 7000 / 6]),
            (source["force_N"], [-3, 0.29, -7 / 6]),
        ):
            self.assertEqual(
                conservation(source, {"force_N": force, "moment_N_m": moment})[
                    "status"
                ],
                "FAIL",
            )


if __name__ == "__main__":
    unittest.main()
