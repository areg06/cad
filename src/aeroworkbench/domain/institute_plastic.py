"""All-printed, hand-turned axial trainer interfaces; independent of FreeCAD."""

from dataclasses import dataclass

from .engine_printing import (
    EnginePrintSpec,
    rear_frame_stations,
    rotor_rows,
    stator_stations,
)
from .institute_axial import teaching_definition
from .validation import number

REVISION = "axial-all-plastic-v3"
AXIAL_SCALE = 1.8
PIN_CLEARANCE = 0.4
SOURCE_SHA256 = "936ee4809aabbc111c4ee74f3312833852f755cd4626317bf50b5ff0705c1a4d"


class PlasticEngineSpec(EnginePrintSpec):
    @property
    def length_mm(self):
        return super().length_mm * AXIAL_SCALE


@dataclass(frozen=True)
class PinFamily:
    diameter: float
    head_thickness: float
    head_width: float
    head_height: float
    tail: float
    slot_length: float
    slot_width: float
    key_thickness: float
    key_half_length: float


SMALL = PinFamily(4.0, 2.0, 7.2, 3.6, 4.2, 1.6, 1.8, 1.2, 5.0)
LARGE = PinFamily(6.0, 2.4, 10.0, 5.6, 5.2, 2.4, 2.4, 2.0, 6.0)


def pin_grip(value):
    return number(value, "pin grip mm", 3, 60)


def spigot_limits(row, spec):
    base = EnginePrintSpec()
    stators = {r.name: x * spec.length_mm for r, x, _, _ in stator_stations(base)}
    rows = rotor_rows(base)
    hp, tail = (s * spec.length_mm for s in rear_frame_stations(base))
    if row.name == "Fan":
        return row.station * spec.length_mm - 9.8, stators["LPC1"] - 3.2
    lo = stators[row.name] + 1.0
    if row.name == "LPC4":
        hi = 0.315 * spec.length_mm - 0.2
    elif row.name == "HPT1":
        hi = hp - 1.7
    elif row.name == "LPT4":
        hi = tail - 1.7
    else:
        hi = stators[rows[rows.index(row) + 1].name] - 1.0
    return lo, hi


def rotor_pin_clearances():
    base, spec = EnginePrintSpec(), PlasticEngineSpec()
    rows = rotor_rows(base)
    stators = {r.name: x * spec.length_mm for r, x, _, _ in stator_stations(base)}
    hp, tail = (s * spec.length_mm for s in rear_frame_stations(base))
    values = []
    for i, row in enumerate(rows):
        x = row.station * spec.length_mm
        t = 2.4 if row.role == "fan" else 1.6
        half = row.root_length_mm / 2 + spec.axial_clearance_mm
        a, b = x - half - t, x + half + t
        before = stators[row.name] + 0.8 if row.name != "Fan" else a - 20
        after = stators[rows[i + 1].name] - 0.8 if i + 1 < len(rows) else tail - 1.5
        if row.name == "HPT1":
            after = hp - 1.5
        # Pins enter from aft: the head is aft, keeper/tail forward.
        values.append(
            {
                "row": row.name,
                "front_gap_mm": a - before,
                "aft_gap_mm": after - b,
                "tail_clearance_mm": a - before - SMALL.tail - 0.2,
                "head_clearance_mm": after - b - SMALL.head_thickness - 0.2,
                "grip_mm": b - a + 0.4,
            }
        )
    return tuple(values)


def definition():
    value = teaching_definition()
    value["revision"] = REVISION
    value["architecture"] = (
        "Original axial institute trainer with printed pins/keeper keys; "
        "all-plastic prototype"
    )
    value["axial_scale"] = AXIAL_SCALE
    value["core_body_length_mm"] *= AXIAL_SCALE
    value["length_mm"] *= AXIAL_SCALE
    value["sections"] = [
        {**s, "x_mm": s["x_mm"] * AXIAL_SCALE} for s in value["sections"]
    ]
    value["core_nozzle"] = {
        **value["core_nozzle"],
        **{k: value["core_nozzle"][k] * AXIAL_SCALE for k in ("start_mm", "exit_mm")},
    }
    value["operation"] = (
        "Hand turned only; no metal hardware, adhesive, motor or "
        "powered operation specified"
    )
    value["fastening"] = (
        "4mm/6mm headed printed pins and tapered keeper keys; split HP collar; "
        "integrated LP handwheel; closed printed cradles"
    )
    value["physical_fit"] = (
        "PENDING: keeper retention, shaft runout, repeated disassembly "
        "and stability require samples"
    )
    value["source_revision_sha256"] = SOURCE_SHA256
    value["rotor_connector_axial_envelopes"] = rotor_pin_clearances()
    value["sources"] = [
        *value["sources"],
        {
            "url": "https://formlabs.com/blog/how-to-3d-print-interlocking-joints/",
            "use": "General fit/orientation/material principles only. PETG FDM "
            "dimensions are prototype assumptions, requiring coupons.",
        },
    ]
    return value
