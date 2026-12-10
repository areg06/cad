"""Qt/FreeCAD-independent workspace grouping and readable command feedback."""

import json
from dataclasses import dataclass

GROUPS = {
    "engine": ("Engines", "00"),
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
    parent_name: str | None = None


def component_branches(items, query=""):
    """Keep engine ownership visible when a search matches a nested part."""
    roots = [item for item in items if item.parent_name is None]
    children = {}
    for item in items:
        if item.parent_name is not None:
            children.setdefault(item.parent_name, []).append(item)
    result = []
    for root in roots:
        root_matches = bool(grouped_components((root,), query))
        groups = grouped_components(
            children.get(root.name, ()), "" if root_matches else query
        )
        if root_matches or groups:
            result.append((root, groups))
    return tuple(result)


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
