"""Qt/FreeCAD-independent workspace grouping and readable command feedback."""

import json
from dataclasses import dataclass

GROUPS = {
    "fan": ("Fan & spinner", "01"),
    "lpc": ("Low-pressure compressor", "02"),
    "hpc": ("High-pressure compressor", "03"),
    "combustor": ("Combustor", "04"),
    "hpt": ("High-pressure turbine", "05"),
    "lpt": ("Low-pressure turbine", "06"),
    "shaft": ("Shafts", "07"),
    "case": ("Casings", "08"),
    "parts": ("Components", "09"),
}


@dataclass(frozen=True)
class ComponentItem:
    name: str
    label: str
    role: str
    visible: bool


def grouped_components(items, query=""):
    needle = query.casefold().strip()
    groups = {}
    for item in items:
        role = item.role if item.role in GROUPS else "parts"
        title, order = GROUPS[role]
        if needle and needle not in f"{item.label} {item.name} {title}".casefold():
            continue
        groups.setdefault((order, title, role), []).append(item)
    return tuple(
        (role, title, tuple(groups[(order, title, role)]))
        for order, title, role in sorted(groups)
    )


def readable_feedback(detail):
    if not detail:
        return "Ready"
    try:
        data = json.loads(detail) if isinstance(detail, str) else detail
    except (ValueError, TypeError):
        return str(detail)[:220]
    if not isinstance(data, dict):
        return str(detail)[:220]
    error = data.get("error")
    if isinstance(error, dict) and error.get("message"):
        return str(error["message"])[:220]
    command = str(data.get("command", "")).replace("_", " ").strip()
    return (command.capitalize() + " completed") if command else "Ready"
