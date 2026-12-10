"""Host-independent definition of an original, hand-turned business-jet trainer.

FJ44-1A stage architecture is a reference, not production part geometry.
All dimensions, blade counts, fittings and the detachable fan are kit choices.
"""

import math
from dataclasses import asdict, dataclass

from .engine_printing import RotorRow
from .validation import number

TERMINAL_ID = "262586b5-cca1-45ac-83e8-d21ad9dbdf25"
DOCUMENT_NAME = "AeroWorkbenchProject1"
PROJECT_ID = "8ed53ab0-9370-495d-9f67-1e78781700b5"
INITIAL_REVISION = "f5edb13a-cb1f-4497-9042-be6406751200"

SOURCES = (
    {
        "title": "EASA IM.E.016 issue 13, section III.2, PDF page 8",
        "url": "https://www.easa.europa.eu/sites/default/files/dfu/"
        "TCDS%20IM%20E%20016%20%20issue%2013_210721.pdf",
        "use": "FJ44-1A: one fan, one axial compressor, one centrifugal compressor, "
        "one HP turbine and two LP turbine stages; two concentric spools.",
    },
    {
        "title": "Smithsonian National Air and Space Museum, Williams FJ44",
        "url": "https://airandspace.si.edu/collection-objects/"
        "williams-fj44-turbofan-engine/nasm_A20070018001",
        "use": "Business-jet context; integrated fan/compressor construction. "
        "The detachable fan/booster in this kit are teaching adaptations.",
    },
    {
        "title": "NASA CR-2003-212466, baseline engine description",
        "url": "https://ntrs.nasa.gov/citations/20030068101",
        "use": "Radial/folded combustor and rotating fuel slinger reference; "
        "no production contour, performance or service procedure reproduced.",
    },
    {
        "title": "Prusa PETG material guidance",
        "url": "https://help.prusa3d.com/article/petg_2059",
        "use": "Starting material guidance only; physical fits remain unmeasured.",
    },
)


@dataclass(frozen=True)
class TrainerSpec:
    width_clearance_mm: float = 0.4
    axial_clearance_mm: float = 0.2
    minimum_wall_mm: float = 1.6
    trailing_edge_mm: float = 0.8
    length_mm: float = 330.0

    def __post_init__(self):
        for name, lo, hi in (
            ("width_clearance_mm", 0.3, 0.5),
            ("axial_clearance_mm", 0.2, 0.4),
            ("minimum_wall_mm", 1.6, 2.4),
            ("trailing_edge_mm", 0.8, 1.2),
            ("length_mm", 330, 330),
        ):
            object.__setattr__(self, name, number(getattr(self, name), name, lo, hi))


def rows(spec=None):
    spec = spec or TrainerSpec()
    return tuple(
        RotorRow(name, role, x / spec.length_mm, hub, tip, count, chord, root)
        for name, role, x, hub, tip, count, chord, root in (
            ("Fan", "fan", 35, 24, 80, 16, 16, 12),
            ("Booster", "lpc", 80, 24, 48, 12, 12, 8),
            ("HPT", "hpt", 213, 25, 40, 12, 9, 8),
            ("LPT1", "lpt", 248, 27, 46, 12, 10, 8),
            ("LPT2", "lpt", 278, 28, 50, 12, 10, 8),
        )
    )


# name, axial start/end; identical upper/lower halves rotate 180 degrees.
CASES = (
    ("Intake-fan-case-half", 0.0, 84.0),
    ("Compressor-case-half", 84.4, 146.0),
    ("Combustor-case-half", 146.4, 230.0),
    ("Turbine-exhaust-case-half", 230.4, 330.0),
)

# name, axial centre, central clearance radius, core vane tip, bearing support.
FRAMES = (
    ("Front-LP-bearing-half", 54, 4.4, 0, True),
    ("Fan-outlet-stator-half", 62, 6.5, 80, False),
    ("Booster-outlet-stator-half", 95, 6.5, 49, False),
    ("Front-HP-bearing-half", 108, 9.4, 0, True),
    ("Radial-diffuser-half", 139, 15.6, 58, False),
    ("HPT-nozzle-guide-half", 198, 9.8, 42, False),
    ("Rear-HP-bearing-half", 229.5, 9.4, 0, True),
    ("LPT1-nozzle-guide-half", 235, 10.6, 48, False),
    ("LPT2-nozzle-guide-half", 264, 10.6, 52, False),
    ("Rear-LP-bearing-half", 304, 4.4, 0, True),
)


@dataclass(frozen=True)
class PartDefinition:
    id: str
    name: str
    quantity: int
    group: str
    note: str = ""
    coupon: bool = False

    @property
    def stem(self):
        return f"{self.id}-{self.name}__QTY-{self.quantity:02d}"


def catalogue(spec=None):
    spec = spec or TrainerSpec()
    parts = []

    def add(name, qty, group, note="", coupon=False):
        parts.append(
            PartDefinition(f"P{len(parts) + 1:02d}", name, qty, group, note, coupon)
        )

    for row in rows(spec):
        add(
            row.name + "-blade",
            row.blade_count,
            row.role,
            "Individual slide-in dovetail blade; no glue or print-in-place joint.",
        )
        add(row.name + "-disc", 1, row.role, "Separate keyed rotor disc.")
        add(
            row.name + "-retainer",
            2,
            row.role,
            "One each side of the blade roots; three M3 through screws per disc.",
        )
    add(
        "Centrifugal-impeller",
        1,
        "hpc",
        "Single integrated impeller with radial vanes; deliberately one part.",
    )
    add("LP-shaft-front", 1, "shaft", "8 mm D shaft with 4.8 mm D coupling spigot.")
    add("LP-shaft-rear", 1, "shaft", "8 mm D shaft with 5.2 mm mating socket.")
    add("HP-hollow-shaft", 1, "shaft", "18 mm D outer; 8.8 mm through bore.")
    add(
        "LP-locking-collar",
        7,
        "shaft",
        "Fan rear plus two per booster/LPT rotor; M3 x 6 grub screw and nut. "
        "Spinner retains fan front.",
    )
    add(
        "HP-locking-collar",
        4,
        "shaft",
        "Two per impeller/HPT; M3 x 6 grub screw and nut.",
    )
    add("Spinner", 1, "fan", "Separate D socket; one radial M3 screw and nut.")
    for name, _, _ in CASES:
        add(
            name,
            2,
            "case",
            "Two identical halves, rotated 180 degrees; screw together.",
        )
    for name, _, _, _, bearing in FRAMES:
        add(
            name,
            2,
            "stator",
            "Half-ring seats in case groove; "
            + (
                "printed plain bearing, no metal rolling bearing."
                if bearing
                else "vanes integral with this removable stationary half-ring."
            ),
        )
    add(
        "Folded-annular-combustor-half",
        2,
        "combustor",
        "Removable split double wall with perforations; no fuel or ignition hardware.",
    )
    add(
        "Fuel-slinger-demonstrator",
        1,
        "hpc",
        "Separate unported teaching ring, locked on HP shaft; "
        "no functional fuel system.",
    )
    add("Display-cradle", 2, "stand", "Separate feet; case rests in saddle.")
    add("Dovetail-test-male", 1, "coupon", "Test only; not in assembled engine.", True)
    for gap in (0.3, 0.4, 0.5):
        add(
            f"Dovetail-test-socket-{gap:.1f}",
            1,
            "coupon",
            f"Total nominal width clearance {gap:.1f} mm.",
            True,
        )
    add(
        "Shaft-fit-gauge",
        1,
        "coupon",
        "8.4 mm D, 8.8 mm round and 18.4 mm D holes; use actual shaft samples.",
        True,
    )
    return tuple(parts)


def hardware():
    """Purchased hardware quantities for one complete nominal prototype."""
    return (
        {
            "name": "M3 x 25 mm pan-head screw",
            "quantity": 3,
            "use": "Fan disc and its two retainer rings",
        },
        {
            "name": "M3 x 16 mm pan-head screw",
            "quantity": 12,
            "use": "Booster and three turbine discs, 3 per disc",
        },
        {
            "name": "M3 x 12 mm pan-head screw",
            "quantity": 29,
            "use": "16 longitudinal case joints + 12 axial flange joints "
            "+ 1 LP shaft coupling",
        },
        {
            "name": "M3 x 6 mm headless grub screw",
            "quantity": 11,
            "use": "7 LP collars + 4 HP collars; point bears on shaft flat",
        },
        {
            "name": "M3 x 10 mm pan-head screw",
            "quantity": 2,
            "use": "Spinner and fuel slinger, one each",
        },
        {
            "name": "M3 regular hex nut",
            "quantity": 57,
            "use": "One per M3 screw; captured nuts in collars/spinner/slinger",
        },
    )


def plan(spec=None):
    spec = spec or TrainerSpec()
    definitions = catalogue(spec)
    return {
        "schema_version": 1,
        "revision": "educational-private-jet-v1-candidate",
        "status": "DESIGN_CANDIDATE_NATIVE_UNVERIFIED",
        "units": {"length": "mm", "angle": "deg"},
        "spec": asdict(spec),
        "fan_diameter_mm": 160,
        "case_envelope_diameter_mm": 208,
        "architecture": "FJ44-1A-inspired two-spool business-jet turbofan",
        "operation": "Hand turn only; no motor, compressed air, fuel or combustion.",
        "manufacturing_release": False,
        "physical_fit": "PENDING",
        "sources": SOURCES,
        "parts": [dict(asdict(p), filename_stem=p.stem) for p in definitions],
        "unique_print_designs": len(definitions),
        "assembled_printed_pieces": sum(
            p.quantity for p in definitions if not p.coupon
        ),
        "test_pieces": sum(p.quantity for p in definitions if p.coupon),
        "hardware": hardware(),
        "nominal_lp_hp_radial_clearance_mm": (8.8 - 8) / 2,
        "nominal_minimum_fan_root_web_mm": 2
        * (24 - 3 - spec.axial_clearance_mm)
        * math.sin(math.pi / 16)
        - (3.6 + spec.width_clearance_mm),
        "teaching_adaptations": [
            "Fan and booster split into blades/discs for student assembly; production "
            "FJ44 integrated fan/compressor construction is not reproduced.",
            "Blade counts, sections, attachment dimensions, case splits, clearances, "
            "plain bearings, shaft joint and cradle are original kit choices.",
            "Impeller vanes and stator half-ring vanes remain integral, like separate "
            "subassemblies, rather than a single fused engine.",
            "Accessories, seals, lubrication, fuel metering, cooling "
            "and controls omitted.",
        ],
    }
