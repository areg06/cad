"""Human-readable assembly/measurement artifacts; physical results stay empty."""

import html
import json
from pathlib import Path
from string import Template


def write_guides(directory, manifest):
    directory = Path(directory)
    section, summary = manifest["section"], manifest["geometry_summary"]
    rows = []
    for part in manifest["parts"]:
        for axis, value in zip("XYZ", part["print_bounds"]["dimensions_mm"]):
            rows.append(
                {
                    "subject": part["label"],
                    "measurement": f"overall print {axis}",
                    "target_mm": value,
                    "actual_mm": None,
                    "notes": None,
                }
            )
    for name, value in (
        ("pin diameter", summary["pin_diameter_mm"]),
        ("socket diameter", summary["socket_diameter_mm"]),
        ("diametral clearance (not radial)", summary["diametral_clearance_mm"]),
        ("axial clearance", summary["axial_clearance_mm"]),
        ("assembled section span", section["end_mm"] - section["start_mm"]),
    ):
        rows.append(
            {
                "subject": "fit coupon / section",
                "measurement": name,
                "target_mm": value,
                "actual_mm": None,
                "notes": None,
            }
        )
    measurements = {
        "schema_version": 1,
        "preparation_id": manifest["preparation_id"],
        "parent_revision_id": manifest["parent_revision_id"],
        "physical_status": "PENDING",
        "origin": "user-entry-required",
        "actual_printer_and_process": None,
        "printed_on": None,
        "fit_observation": None,
        "measurements": rows,
    }
    (directory / "measurements.json").write_text(
        json.dumps(measurements, indent=2) + "\n"
    )

    def e(value):
        return html.escape(str(value), quote=True)

    cells = "".join(
        f"<tr><td>{e(row['subject'])}</td><td>{e(row['measurement'])}</td>"
        f'<td>{row["target_mm"]:.4f}</td><td class="blank"></td>'
        '<td class="blank"></td></tr>'
        for row in rows
    )
    ordered = "".join(
        f"<li><b>{e(part['label'])}</b> — {e(part['kind'])}; "
        + " × ".join(f"{v:.3f}" for v in part["print_bounds"]["dimensions_mm"])
        + f" mm; file <code>{e(part['filename'])}</code>.</li>"
        for part in manifest["parts"]
    )
    n = section["pieces"]
    boxes = "".join(
        f'<rect x="{20 + i * 105}" y="30" width="95" height="46" '
        'rx="3" fill="#dce8f7" stroke="#345"/>'
        f'<text x="{67 + i * 105}" y="58" text-anchor="middle">{i + 1:02d}</text>'
        + (
            f'<path d="M{115 + i * 105} 53h10" stroke="#a43" marker-end="url(#arrow)"/>'
            if i < n - 1
            else ""
        )
        for i in range(n)
    )
    demonstration = manifest["profile"]["demonstration"]
    banner = (
        "DEMONSTRATION PROFILE — not your printer; physical fit is pending."
        if demonstration
        else "USER-SUPPLIED PROFILE — physical print/fit is pending."
    )
    template = Template(
        (Path(__file__).with_name("resources") / "print-sheet.html").read_text()
    )
    page = template.substitute(
        banner=e(banner),
        preparation_id=e(manifest["preparation_id"]),
        parent_revision_id=e(manifest["parent_revision_id"]),
        profile_name=e(manifest["profile"]["name"]),
        process=e(manifest["profile"]["process"]),
        material=e(manifest["profile"]["material"]),
        digital_status=e(manifest["digital_status"]),
        svg_width=40 + n * 105,
        boxes=boxes,
        ordered=ordered,
        cells=cells,
    )
    (directory / "measurement-sheet.html").write_text(page)
