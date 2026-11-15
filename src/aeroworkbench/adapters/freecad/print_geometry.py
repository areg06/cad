"""Modest derived baseline-wing solids; never modifies authoritative geometry."""

import hashlib
import math

from aeroworkbench.domain.printing import build_fit, chord_at, validate_section
from aeroworkbench.domain.validation import new_id


def bounds(shape):
    box = shape.optimalBoundingBox(False, False)
    return {
        "minimum_mm": (box.XMin, box.YMin, box.ZMin),
        "maximum_mm": (box.XMax, box.YMax, box.ZMax),
        "dimensions_mm": (box.XLength, box.YLength, box.ZLength),
    }


def valid_solid(shape):
    if (
        shape.isNull()
        or not shape.isValid()
        or len(shape.Solids) != 1
        or not shape.isClosed()
        or shape.Volume <= 0
    ):
        raise ValueError(
            "Derived print part is not one valid positive-volume closed solid"
        )
    return shape


def _slice(shape, lower, upper):
    import Part

    import FreeCAD as App

    box = shape.optimalBoundingBox(False, False)
    cutter = Part.makeBox(
        box.XLength + 20,
        upper - lower,
        box.ZLength + 20,
        App.Vector(box.XMin - 10, lower, box.ZMin - 10),
    )
    return valid_solid(shape.copy(True, False).common(cutter).removeSplitter())


def _trim(shape, component, lower, upper, fraction):
    import Part

    import FreeCAD as App

    box = shape.optimalBoundingBox(False, False)
    a = -chord_at(component.parameters, abs(lower)) * fraction
    b = -chord_at(component.parameters, abs(upper)) * fraction
    points = [
        App.Vector(a, lower, box.ZMin - 10),
        App.Vector(box.XMax + 10, lower, box.ZMin - 10),
        App.Vector(box.XMax + 10, upper, box.ZMin - 10),
        App.Vector(b, upper, box.ZMin - 10),
    ]
    cutter = Part.Face(Part.makePolygon(points + points[:1])).extrude(
        App.Vector(0, 0, box.ZLength + 20)
    )
    return valid_solid(shape.common(cutter).removeSplitter())


def _wall_samples(shape, component, distances, sign, fraction):
    import Part

    import FreeCAD as App

    box = shape.optimalBoundingBox(False, False)
    samples = []
    for distance in distances:
        chord = chord_at(component.parameters, distance)
        for u in (0.05, 0.15, 0.3, 0.5, 0.65, 0.85, fraction if fraction < 1 else 0.98):
            x, y = -chord * u, sign * distance
            ray = Part.makeLine(
                App.Vector(x, y, box.ZMin - 5), App.Vector(x, y, box.ZMax + 5)
            )
            segments = shape.common(ray).Edges
            lengths = [edge.Length for edge in segments if edge.Length > 1e-6]
            samples.append(
                {
                    "distance_mm": distance,
                    "chord_fraction": u,
                    "material_segments_mm": lengths,
                    "minimum_mm": min(lengths) if lengths else 0.0,
                }
            )
    return {
        "method": "CAD-Z material-ray sampling; not a general normal-wall proof",
        "approximate": True,
        "samples": samples,
        "minimum_mm": min(sample["minimum_mm"] for sample in samples),
    }


def _print_pose(shape, sign):
    import FreeCAD as App

    result = shape.copy(True, False)
    result.transformShape(App.Rotation(App.Vector(0, 1, sign), 180).toMatrix())
    box = result.optimalBoundingBox(False, False)
    translation = (-box.XMin, -box.YMin, -box.ZMin)
    result.translate(App.Vector(*translation))
    valid_solid(result)
    return result, {
        "rotation_rows": ((-1, 0, 0), (0, 0, sign), (0, sign, 0)),
        "translation_mm": translation,
        "determinant": 1,
        "mapping": "CAD-FLU to upright bed coordinates; no reflection or scaling",
    }


def derive_parts(source, component, section, profile, cancel=lambda: None):
    import Part

    import FreeCAD as App

    fraction = validate_section(component, section, profile)
    reference = source.copy(True, False)
    sign = section.sign
    stations = section.stations_mm
    body = _slice(reference, *sorted((sign * stations[0], sign * stations[-1])))
    untrimmed_volume = body.Volume
    if fraction < 1:
        body = _trim(
            body,
            component,
            *sorted((sign * stations[0], sign * stations[-1])),
            fraction,
        )
    sections = []
    for index, (start, end) in enumerate(zip(stations, stations[1:])):
        cancel()
        shape = _slice(body, *sorted((sign * start, sign * end)))
        sections.append(
            {
                "shape": shape,
                "label": f"{index + 1:02d}-wing-{section.side}-{index + 1}",
                "kind": "wing_section",
                "start_mm": start,
                "end_mm": end,
                "socket_ring_checks": [],
            }
        )
    radius = section.pin_diameter_mm / 2
    socket_radius = (section.pin_diameter_mm + section.diametral_clearance_mm) / 2
    if section.alignment:
        for index, joint in enumerate(stations[1:-1]):
            cancel()
            chord = chord_at(component.parameters, joint)
            for u in (0.3, 0.65):
                x = -chord * u
                male = Part.makeCylinder(
                    radius,
                    section.pin_length_mm + 0.1,
                    App.Vector(x, sign * (joint - 0.1), 0),
                    App.Vector(0, sign, 0),
                )
                female = Part.makeCylinder(
                    socket_radius,
                    section.pin_length_mm + section.axial_clearance_mm + 0.01,
                    App.Vector(x, sign * (joint - 0.01), 0),
                    App.Vector(0, sign, 0),
                )
                sections[index]["shape"] = valid_solid(
                    sections[index]["shape"].fuse(male).removeSplitter()
                )
                sections[index + 1]["shape"] = valid_solid(
                    sections[index + 1]["shape"].cut(female).removeSplitter()
                )
                # Sample the actual remaining material around the blind socket.
                y = sign * (joint + section.pin_length_mm / 2)
                sample_chord = chord_at(component.parameters, abs(y))
                cx = -chord * u  # Cylinder centre is fixed at the joint station.
                ring = [
                    sections[index + 1]["shape"].isInside(
                        App.Vector(
                            cx
                            + (socket_radius + profile.minimum_wall_mm)
                            * math.cos(k * math.tau / 24),
                            y,
                            (socket_radius + profile.minimum_wall_mm)
                            * math.sin(k * math.tau / 24),
                        ),
                        1e-7,
                        True,
                    )
                    for k in range(24)
                ]
                sections[index + 1]["socket_ring_checks"].append(
                    {
                        "centre_x_mm": cx,
                        "span_mm": y,
                        "samples": len(ring),
                        "all_material": all(ring),
                        "approximate": True,
                        "tested_radial_margin_mm": profile.minimum_wall_mm,
                        "local_chord_mm": sample_chord,
                    }
                )
            if (
                sections[index]["shape"].common(sections[index + 1]["shape"]).Volume
                > 1e-5
            ):
                raise ValueError(
                    "Alignment pieces overlap instead of retaining assembly clearance"
                )
    parts = []
    for data in sections:
        cancel()
        distances = [
            data["start_mm"] + 0.01,
            (data["start_mm"] + data["end_mm"]) / 2,
            data["end_mm"] - 0.01,
        ]
        if section.alignment and data is not sections[0]:
            distances.append(data["start_mm"] + section.pin_length_mm / 2)
        sampled = _wall_samples(data["shape"], component, distances, sign, fraction)
        feature_min = (
            min(
                s["minimum_mm"]
                for s in sampled["samples"]
                if s["chord_fraction"] == fraction
            )
            if section.finite_trailing_edge_mm is not None
            else 0.0
        )
        if section.alignment:
            feature_min = min(feature_min, section.pin_diameter_mm)
        checks = {
            "minimum_feature_supported_checks": "trailing-edge target and pin diameter",
            "minimum_feature_pass": feature_min >= profile.minimum_feature_mm,
            "measured_supported_minimum_feature_mm": feature_min,
            "wall_sampling": sampled,
            "wall_sampling_pass": sampled["minimum_mm"] + 1e-4
            >= profile.minimum_wall_mm
            and all(c["all_material"] for c in data["socket_ring_checks"]),
            "socket_ring_checks": data["socket_ring_checks"],
            "unsampled_features_unverified": True,
        }
        parts.append(
            _part(data["shape"], data["label"], data["kind"], sign, profile, checks)
        )
    if section.include_coupon:
        cancel()
        height = max(5, 2 * socket_radius + 2 * profile.minimum_wall_mm)
        width = max(10, 2 * socket_radius + 2 * profile.minimum_wall_mm)
        length = max(
            10,
            section.pin_length_mm
            + section.axial_clearance_mm
            + profile.minimum_wall_mm
            + 1,
        )
        male = Part.makeBox(width, length, height)
        male = valid_solid(
            male.fuse(
                Part.makeCylinder(
                    radius,
                    section.pin_length_mm + 0.1,
                    App.Vector(width / 2, length - 0.1, height / 2),
                    App.Vector(0, 1, 0),
                )
            ).removeSplitter()
        )
        female = Part.makeBox(width, length, height, App.Vector(0, length, 0))
        female = valid_solid(
            female.cut(
                Part.makeCylinder(
                    socket_radius,
                    section.pin_length_mm + section.axial_clearance_mm + 0.01,
                    App.Vector(width / 2, length - 0.01, height / 2),
                    App.Vector(0, 1, 0),
                )
            ).removeSplitter()
        )
        for shape, suffix in ((male, "male"), (female, "female")):
            # Keep the coupon beside the assembly in the preview only.
            shape.translate(App.Vector(-component.parameters.root_chord_mm - 25, 0, 0))
            checks = {
                "minimum_feature_pass": section.pin_diameter_mm
                >= profile.minimum_feature_mm,
                "wall_sampling_pass": height / 2 - socket_radius + 1e-4
                >= profile.minimum_wall_mm,
                "coupon_ligament_mm": height / 2 - socket_radius,
                "approximate": False,
            }
            parts.append(
                _part(
                    shape,
                    f"{len(parts) + 1:02d}-fit-coupon-{suffix}",
                    "fit_coupon",
                    1,
                    profile,
                    checks,
                )
            )
    return parts, {
        "crop_chord_fraction": fraction,
        "finite_trailing_edge_mm": section.finite_trailing_edge_mm,
        "untrimmed_section_volume_mm3": untrimmed_volume,
        "trimmed_section_volume_mm3": body.Volume,
        "removed_trailing_volume_mm3": untrimmed_volume - body.Volume,
        "pin_diameter_mm": section.pin_diameter_mm,
        "socket_diameter_mm": section.pin_diameter_mm + section.diametral_clearance_mm,
        "diametral_clearance_mm": section.diametral_clearance_mm,
        "axial_clearance_mm": section.axial_clearance_mm,
    }


def _part(shape, label, kind, sign, profile, checks):
    printable, transform = _print_pose(shape, sign)
    measured = bounds(printable)
    return {
        "id": new_id(),
        "label": label,
        "kind": kind,
        "assembly_shape": shape,
        "print_shape": printable,
        "parent_to_print": transform,
        "assembly_bounds": bounds(shape),
        "print_bounds": measured,
        "volume_mm3": shape.Volume,
        "build_volume_fit": build_fit(measured["dimensions_mm"], profile),
        "checks": checks,
        "assembly_brep_sha256": hashlib.sha256(
            shape.exportBrepToString().encode()
        ).hexdigest(),
        "native_circle_radii_mm": sorted(
            {
                float(edge.Curve.Radius)
                for edge in shape.Edges
                if hasattr(edge.Curve, "Radius")
            }
        ),
    }
