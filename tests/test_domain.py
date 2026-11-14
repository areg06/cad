"""Independent numeric oracles and adversarial serialization boundary checks."""

import json
import math
import random
import unittest
from dataclasses import replace

from aeroworkbench.domain.frames import Frame, Transform, convert_frame
from aeroworkbench.domain.model import (
    AnalysisReference,
    GeometryRevision,
    Project,
    ViewSettings,
    WingComponent,
    WingParameters,
)
from aeroworkbench.domain.units import UnitSystem, convert
from aeroworkbench.domain.validation import ValidationError, new_id


class UnitsAndFramesTests(unittest.TestCase):
    def assertVectorClose(self, actual, expected, tolerance=1e-9):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, delta=tolerance)

    def test_known_unit_conversions_and_round_trips(self):
        self.assertAlmostEqual(convert(1000, "mm", "m"), 1.0, delta=1e-12)
        self.assertAlmostEqual(convert(180, "deg", "rad"), math.pi, delta=1e-12)
        for value in (-100000.0, -1.25, 0, 37.123, 100000.0):
            self.assertAlmostEqual(
                convert(convert(value, "mm", "m"), "m", "mm"), value, delta=1e-9
            )
            self.assertAlmostEqual(
                convert(convert(value, "deg", "rad"), "rad", "deg"), value, delta=1e-9
            )

    def test_invalid_units_and_nonfinite_numbers(self):
        for source, target in [(None, "mm"), ("", "m"), ("mm", "deg"), ("inch", "mm")]:
            with (
                self.subTest(source=source, target=target),
                self.assertRaises(ValidationError),
            ):
                convert(1, source, target)
        for bad in (float("nan"), float("inf"), -float("inf"), True, "1", 10**1000):
            with self.subTest(value=str(bad)[:20]), self.assertRaises(ValidationError):
                convert(bad, "mm", "m")

    def test_frame_axes_and_handedness(self):
        self.assertEqual(
            convert_frame((1, 2, 3), Frame.AIRCRAFT, Frame.CAD), (1, -2, -3)
        )
        # Mapped X cross mapped Y equals mapped Z: a rotation, not a reflection.
        self.assertEqual(
            convert_frame((0, 0, 1), Frame.AIRCRAFT, Frame.CAD), (0, 0, -1)
        )
        self.assertVectorClose(Transform(roll_deg=90).apply((0, 1, 0)), (0, 0, 1))
        self.assertVectorClose(Transform(pitch_deg=90).apply((1, 0, 0)), (0, 0, -1))
        self.assertVectorClose(Transform(yaw_deg=90).apply((1, 0, 0)), (0, 1, 0))

    def test_coordinate_and_component_transform_round_trips(self):
        rng = random.Random(42)
        for _ in range(100):
            point = tuple(rng.uniform(-100000, 100000) for _ in range(3))
            cad = convert_frame(point, Frame.AIRCRAFT, Frame.CAD)
            self.assertVectorClose(convert_frame(cad, Frame.CAD, Frame.AIRCRAFT), point)
            transform = Transform(
                (125, -450, 12), *[rng.uniform(-180, 180) for _ in range(3)]
            )
            self.assertVectorClose(transform.unapply(transform.apply(point)), point)

    def test_composed_rotation_has_independent_known_answer(self):
        transform = Transform((10, 20, 30), 90, 0, 90)
        # Local Y first rotates into Z; yaw leaves Z unchanged, then translation.
        self.assertVectorClose(transform.apply((0, 2, 0)), (10, 20, 32))
        with self.assertRaises(ValidationError):
            convert_frame((1, 2, 3), "unknown", Frame.CAD)


class ProjectSchemaTests(unittest.TestCase):
    def sample(self):
        project = Project(
            name="Domain fixture",
            geometry=GeometryRevision(
                components=(WingComponent(transform=Transform((1, 2, 3), 5, 10, 20)),)
            ),
        )
        ref = AnalysisReference(
            new_id(),
            project.id,
            project.geometry.id,
            "test provenance reference",
            "fixture://uncomputed",
        )
        return replace(project, analyses=(ref,))

    def test_serialization_preserves_ids_parameters_transforms_and_references(self):
        project = self.sample()
        loaded = Project.from_json(project.to_json())
        self.assertEqual(loaded, project)
        self.assertEqual(loaded.to_json(), project.to_json())
        self.assertFalse(loaded.analyses[0].is_stale(loaded.geometry))

    def test_view_changes_do_not_change_geometry_revision(self):
        project = self.sample()
        changed = replace(project, view=ViewSettings("wireframe", 2))
        self.assertEqual(project.geometry, changed.geometry)
        self.assertNotEqual(project.view, changed.view)
        self.assertTrue(project.analyses[0].is_stale(GeometryRevision(number=1)))

    def test_missing_incompatible_or_unknown_external_declarations_fail(self):
        for name in ("units", "frames", "schema_version"):
            data = self.sample().to_dict()
            del data[name]
            with self.subTest(missing=name), self.assertRaises(ValidationError):
                Project.from_dict(data)
        for key, value in [
            ("units", {"length": "m", "angle": "deg"}),
            ("units", {"length": "mm"}),
            ("schema_version", 2),
            ("schema_version", True),
            ("frames", {}),
        ]:
            data = self.sample().to_dict()
            data[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValidationError):
                Project.from_dict(data)
        data = self.sample().to_dict()
        data["unexpected"] = 1
        with self.assertRaises(ValidationError):
            Project.from_dict(data)

    def test_nested_nonfinite_and_malformed_values_fail(self):
        for bad in (float("nan"), float("inf"), -float("inf")):
            for constructor in (
                lambda: WingParameters(root_chord_mm=bad),
                lambda: Transform((bad, 0, 0)),
                lambda: Transform(yaw_deg=bad),
                lambda: ViewSettings(zoom=bad),
            ):
                with self.assertRaises(ValidationError):
                    constructor()
            data = self.sample().to_dict()
            data["geometry"]["components"][0]["parameters"]["twist_deg"] = bad
            with self.assertRaises(ValidationError):
                Project.from_json(json.dumps(data))
        with self.assertRaises(ValidationError):
            Project.from_json('{"name":"first", "name":"second"}')
        with self.assertRaises(ValidationError):
            Project.from_json("not json")

    def test_ranges_ids_revision_and_duplicate_component_rejection(self):
        for kwargs in (
            {"total_span_mm": 0},
            {"tip_chord_mm": -1},
            {"root_chord_mm": 100001},
            {"dihedral_deg": 46},
            {"sweep_deg": 61},
            {"airfoil": "2412"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValidationError):
                WingParameters(**kwargs)
        for bad in (-1, True, 0.5):
            with self.assertRaises(ValidationError):
                GeometryRevision(number=bad)
        with self.assertRaises(ValidationError):
            Project(id="Wing001")
        wing = WingComponent()
        with self.assertRaises(ValidationError):
            GeometryRevision(components=(wing, wing))
        with self.assertRaises(ValidationError):
            UnitSystem("mm", "rad")
        project = self.sample()
        with self.assertRaises(ValidationError):
            replace(
                project, analyses=(replace(project.analyses[0], project_id=new_id()),)
            )


if __name__ == "__main__":
    unittest.main()
