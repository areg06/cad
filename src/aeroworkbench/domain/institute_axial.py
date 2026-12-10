"""Original axial teaching revision using the project's validated modular parts."""

import math
from dataclasses import asdict

from .engine_printing import EnginePrintSpec, rotor_rows

EXCLUDED_PARTS = frozenset(
    {"Motor-pulley-4mm-D", "Motor-clamp-base", "Motor-clamp-cap"}
)
REVISION = "axial-institute-v2"
SOURCES = (
    {
        "url": "https://www.faa.gov/sites/faa.gov/files/03_amtp_ch1.pdf",
        "use": "Axial rotor/stator stages and progressively reduced annulus.",
    },
    {
        "url": "https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/857224/Volume_03_Propulsion.pdf",
        "use": (
            "AP3456 chapter3-6, pp6-9: contracting annulus and density/continuity; "
            "chapters3-8/3-9: turbines and exhaust."
        ),
    },
    {
        "url": "https://www.grc.nasa.gov/www/k-12/airplane/compth.html",
        "use": "Compressor increases total pressure/temperature by shaft work.",
    },
    {
        "url": "https://www.grc.nasa.gov/WWW/K-12/BGP/powtrbth.html",
        "use": "Turbine extracts shaft work while total pressure and temperature fall.",
    },
)


def stage_sections(spec=None):
    """Nominal rotor annuli, excluding blade blockage; not effective flow areas."""
    spec = spec or EnginePrintSpec()
    return tuple(
        {
            "name": row.name,
            "role": row.role,
            "x_mm": row.station * spec.length_mm,
            "hub_mm": row.hub_radius_mm,
            "tip_mm": row.tip_radius_mm,
            "blade_span_mm": row.tip_radius_mm - row.hub_radius_mm,
            "annulus_mm2": math.pi * (row.tip_radius_mm**2 - row.hub_radius_mm**2),
        }
        for row in rotor_rows(spec)
    )


def teaching_definition(spec=None):
    spec = spec or EnginePrintSpec()
    sections = stage_sections(spec)
    compressors = [s for s in sections if s["role"] in ("lpc", "hpc")]
    turbines = [s for s in sections if s["role"] in ("hpt", "lpt")]
    return {
        "schema_version": 1,
        "revision": REVISION,
        "architecture": (
            "Original CFM56-style axial two-spool teaching model; "
            "not production engine geometry"
        ),
        "stages": {"fan": 1, "lpc": 4, "hpc": 9, "hpt": 1, "lpt": 4},
        "spec": asdict(spec),
        "core_body_length_mm": spec.length_mm,
        "length_mm": spec.length_mm * 1.04,
        "fan_diameter_mm": spec.fan_diameter_mm,
        "sections": sections,
        "compressor_outlet_inlet_annulus_ratio": compressors[-1]["annulus_mm2"]
        / compressors[0]["annulus_mm2"],
        "turbine_outlet_inlet_annulus_ratio": turbines[-1]["annulus_mm2"]
        / turbines[0]["annulus_mm2"],
        "operation": (
            "Hand-turned trainer; independent visual LP/HP motion; "
            "no motor/belt specified"
        ),
        "lp_handwheel_source_part": "Driven-pulley-2-to-1",
        "core_nozzle": {
            "start_mm": 0.945 * spec.length_mm + 2.6,
            "exit_mm": 1.04 * spec.length_mm,
            "inlet_radius_mm": 0.61 * spec.radius_mm,
            "exit_radius_mm": 0.45 * spec.radius_mm,
            "wall_mm": 3.0,
            "quarter_parts": 4,
        },
        "physical_fit": "PENDING",
        "flow_analysis": "NOT_SOLVED",
        "teaching_notice": (
            "Annulus dimensions are geometric. Pressure trends and moving air "
            "paths are qualitative teaching cues, not CFD or measured performance."
        ),
        "sources": SOURCES,
    }


def teaching_flow_paths(spec=None):
    """Area-spaced illustrative bundles through the model's nominal annulus."""
    from .engine_airflow import AirPath, _interp, flow_paths
    from .engine_printing import case_modules

    spec = spec or EnginePrintSpec()
    rows = rotor_rows(spec)
    cases = case_modules(spec)
    inner = next(c for c in cases if c.name == "CombustorInner")
    outer = next(c for c in cases if c.name == "CombustorOuter")
    paths = [
        p
        for p in flow_paths(spec)
        if p.category == "bypass"
        or (
            p.category == "inlet"
            and math.hypot(*p.points[-1][1:]) > rows[1].tip_radius_mm
        )
    ]
    length = spec.length_mm
    for lane in (0.10, 0.26, 0.42, 0.58, 0.74, 0.90):
        first = rows[1]
        r0 = math.sqrt(
            first.hub_radius_mm**2
            + lane * (first.tip_radius_mm**2 - first.hub_radius_mm**2)
        )
        knots = [(-0.18, r0 * 1.05), (0.075, r0), (0.145, r0)]
        for row in rows[1:]:
            if row.role == "hpt":
                for x in (0.60, 0.65, 0.70):
                    hub = inner.inner_radius(x) + inner.wall_mm
                    tip = outer.inner_radius(x)
                    knots.append((x, math.sqrt(hub**2 + lane * (tip**2 - hub**2))))
            knots.append(
                (
                    row.station,
                    math.sqrt(
                        row.hub_radius_mm**2
                        + lane * (row.tip_radius_mm**2 - row.hub_radius_mm**2)
                    ),
                )
            )
        nozzle = teaching_definition(spec)["core_nozzle"]
        for x, hub in (
            (0.945, 0.225 * spec.radius_mm),
            (0.97, 0.15 * spec.radius_mm),
            (1.0, 6.4 + 2.0),
            (1.04, 0.0),
            (1.08, 0.0),
        ):
            fraction = min(
                1.0,
                max(
                    0.0,
                    (x * length - nozzle["start_mm"])
                    / (nozzle["exit_mm"] - nozzle["start_mm"]),
                ),
            )
            tip = nozzle["inlet_radius_mm"] + fraction * (
                nozzle["exit_radius_mm"] - nozzle["inlet_radius_mm"]
            )
            knots.append((x, math.sqrt(hub**2 + lane * (tip**2 - hub**2))))
        for i in range(6):
            theta = (i + 0.35) * math.tau / 6
            for category, a, b, count in (
                ("inlet", -0.18, 0.145, 24),
                ("core", 0.145, 1.08, 90),
            ):
                points = []
                for j in range(count):
                    x = a + (b - a) * j / (count - 1)
                    radius = _interp(knots, x)
                    points.append(
                        (x * length, radius * math.cos(theta), radius * math.sin(theta))
                    )
                paths.append(AirPath(category, tuple(points)))
    return tuple(paths)
