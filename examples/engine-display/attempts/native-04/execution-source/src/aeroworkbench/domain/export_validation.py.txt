"""Independent bounded export parsing and oriented closed-mesh checks; no CAD."""

import io
import math
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from dataclasses import dataclass

from .validation import integer, number

MAX_BYTES = 16 * 1024 * 1024
MAX_FACETS = 100000
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def step_length_unit(raw):
    """Verify length-unit references in this native writer's supported STEP subset."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("STEP exceeds its file bound")
    source = raw.decode("ascii")
    entities = dict(re.findall(r"#(\d+)\s*=\s*(.*?);", source, re.S))
    contexts = re.findall(r"GLOBAL_UNIT_ASSIGNED_CONTEXT\s*\(\s*\(([^)]+)\)", source)
    units = set()
    for context in contexts:
        for reference in re.findall(r"#(\d+)", context):
            value = entities.get(reference, "")
            if "LENGTH_UNIT" not in value:
                continue
            compact = re.sub(r"\s+", "", value)
            if "SI_UNIT(.MILLI.,.METRE.)" in compact:
                units.add("mm")
            elif "CONVERSION_BASED_UNIT('INCH'," in compact:
                units.add("inch")
            else:
                raise ValueError("Unrecognized STEP context length unit")
    if len(units) != 1:
        raise ValueError("STEP must declare one consistent context length unit")
    return units.pop()


def parse_mesh(raw, format):
    try:
        if format == "stl":
            return parse_stl(raw)
        if format == "3mf":
            return parse_3mf(raw)
    except (KeyError, ET.ParseError, zipfile.BadZipFile, UnicodeError, OverflowError):
        raise ValueError("Malformed or unsupported mesh file") from None
    raise ValueError("Unsupported mesh format")


def _point(values):
    values = tuple(values)
    if len(values) != 3:
        raise ValueError("Mesh point must have three coordinates")
    return tuple(number(float(v), "mesh coordinate mm", -1e7, 1e7) for v in values)


def parse_stl(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("STL exceeds its file bound")
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if 84 + count * 50 == len(raw):
            integer(count, "STL facets", 1, MAX_FACETS)
            triangles = []
            for values in struct.iter_unpack("<12fH", raw[84:]):
                if not all(math.isfinite(v) for v in values[:3]):
                    raise ValueError("STL facet normal must be finite")
                triangles.append(
                    tuple(_point(values[start : start + 3]) for start in (3, 6, 9))
                )
            return tuple(triangles)
    lines = iter(raw.decode("ascii").splitlines())
    if not next(lines, "").strip().startswith("solid"):
        raise ValueError("Unsupported or malformed STL")
    triangles = []
    ended = False
    for line in lines:
        words = line.split()
        if not words:
            continue
        if words[0] == "endsolid":
            ended = True
            break
        if len(words) != 5 or words[:2] != ["facet", "normal"]:
            raise ValueError("Malformed ASCII STL facet")
        _point(words[2:])
        if next(lines, "").strip() != "outer loop":
            raise ValueError("Malformed ASCII STL loop")
        vertices = []
        for _ in range(3):
            words = next(lines, "").split()
            if len(words) != 4 or words[0] != "vertex":
                raise ValueError("Malformed ASCII STL vertex")
            vertices.append(_point(words[1:]))
        if (
            next(lines, "").strip() != "endloop"
            or next(lines, "").strip() != "endfacet"
        ):
            raise ValueError("Unterminated ASCII STL facet")
        triangles.append(tuple(vertices))
        if len(triangles) > MAX_FACETS:
            raise ValueError("STL facet limit exceeded")
    if not ended or not triangles or any(line.strip() for line in lines):
        raise ValueError("Unterminated or trailing ASCII STL content")
    return tuple(triangles)


def parse_3mf(raw):
    """Strict supported export subset: one mesh, one identity build item, mm."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("3MF exceeds its file bound")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if (
            len(set(names)) != len(names)
            or len(entries) > 16
            or any(entry.flag_bits & 1 for entry in entries)
            or sum(entry.file_size for entry in entries) > 32 * 1024 * 1024
            or not {"3D/3dmodel.model", "_rels/.rels", "[Content_Types].xml"}
            <= set(names)
        ):
            raise ValueError("Unsupported or oversized 3MF package")
        xml = archive.read("3D/3dmodel.model")
        relationships = archive.read("_rels/.rels")
        types = archive.read("[Content_Types].xml")
        if any(
            b"<!DOCTYPE" in part.upper() or b"<!ENTITY" in part.upper()
            for part in (relationships, types)
        ):
            raise ValueError("3MF XML declarations are unsupported")
        relationships = ET.fromstring(relationships)
        types = ET.fromstring(types)
        rel_ns = "{http://schemas.openxmlformats.org/package/2006/relationships}"
        type_ns = "{http://schemas.openxmlformats.org/package/2006/content-types}"
        if not any(
            r.get("Target") in ("/3D/3dmodel.model", "3D/3dmodel.model")
            and r.get("TargetMode", "Internal") == "Internal"
            and r.get("Type")
            == "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
            for r in relationships.findall(rel_ns + "Relationship")
        ):
            raise ValueError("3MF root model relationship is missing")
        if not any(
            t.get("Extension") == "model"
            and t.get("ContentType")
            == "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"
            for t in types.findall(type_ns + "Default")
        ):
            raise ValueError("3MF model content type is missing")
    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
        raise ValueError("3MF XML declarations are unsupported")
    model = ET.fromstring(xml)
    if model.tag != NS + "model" or model.get("unit") != "millimeter":
        raise ValueError("Supported 3MF requires explicit millimeter units")
    objects = model.findall(NS + "resources/" + NS + "object")
    items = model.findall(NS + "build/" + NS + "item")
    if (
        len(objects) != 1
        or len(items) != 1
        or items[0].get("objectid") != objects[0].get("id")
    ):
        raise ValueError("Supported 3MF requires one mesh/build item")
    transform = tuple(
        float(v) for v in items[0].get("transform", "1 0 0 0 1 0 0 0 1 0 0 0").split()
    )
    if transform != (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0):
        raise ValueError("Supported 3MF requires an identity build transform")
    obj = objects[0]
    if obj.find(NS + "components") is not None:
        raise ValueError("3MF component assemblies are unsupported")
    vertices = obj.findall(NS + "mesh/" + NS + "vertices/" + NS + "vertex")
    triangles = obj.findall(NS + "mesh/" + NS + "triangles/" + NS + "triangle")
    if (
        not 3 <= len(vertices) <= MAX_FACETS * 3
        or not 1 <= len(triangles) <= MAX_FACETS
    ):
        raise ValueError("3MF mesh limits exceeded")
    points = tuple(_point(v.attrib[key] for key in ("x", "y", "z")) for v in vertices)
    result = []
    for triangle in triangles:
        indices = tuple(int(triangle.attrib[key]) for key in ("v1", "v2", "v3"))
        if any(i < 0 or i >= len(points) for i in indices):
            raise ValueError("3MF triangle index is outside its vertex array")
        result.append(tuple(points[i] for i in indices))
    return tuple(result)


@dataclass(frozen=True)
class MeshCheck:
    facets: int
    vertices: int
    bounds_mm: tuple
    dimensions_mm: tuple
    degenerate_triangles: int
    duplicate_triangles: int
    open_edges: int
    nonmanifold_edges: int
    inconsistent_edges: int
    components: int
    signed_volumes_mm3: tuple
    expected_components: int

    @property
    def passed(self):
        return (
            not any(
                (
                    self.degenerate_triangles,
                    self.duplicate_triangles,
                    self.open_edges,
                    self.nonmanifold_edges,
                    self.inconsistent_edges,
                )
            )
            and self.components == self.expected_components
            and all(value > 1e-9 for value in self.signed_volumes_mm3)
        )


def check_mesh(triangles, expected_components=1):
    integer(expected_components, "expected closed components", 1, 100)
    if not 1 <= len(triangles) <= MAX_FACETS:
        raise ValueError("Mesh facet limit exceeded")
    points, faces, point_index = [], [], {}
    for triangle in triangles:
        if len(triangle) != 3:
            raise ValueError("Mesh requires triangles")
        indices = []
        for value in triangle:
            point = _point(value)
            if point not in point_index:
                point_index[point] = len(points)
                points.append(point)
            indices.append(point_index[point])
        faces.append(tuple(indices))
    lower = tuple(min(p[axis] for p in points) for axis in range(3))
    upper = tuple(max(p[axis] for p in points) for axis in range(3))
    edges, degenerates, duplicates, seen = defaultdict(list), 0, 0, set()
    volumes = []
    for index, (a, b, c) in enumerate(faces):
        p, q, r = (tuple(points[i][k] - lower[k] for k in range(3)) for i in (a, b, c))
        u, v = (
            tuple(q[k] - p[k] for k in range(3)),
            tuple(r[k] - p[k] for k in range(3)),
        )
        cross = (
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        degenerates += sum(value * value for value in cross) <= 1e-24
        key = tuple(sorted((a, b, c)))
        duplicates += key in seen
        seen.add(key)
        volumes.append(
            (
                p[0] * (q[1] * r[2] - q[2] * r[1])
                + p[1] * (q[2] * r[0] - q[0] * r[2])
                + p[2] * (q[0] * r[1] - q[1] * r[0])
            )
            / 6
        )
        for start, end in ((a, b), (b, c), (c, a)):
            edges[min(start, end), max(start, end)].append((index, start < end))
    adjacency = [[] for _ in faces]
    for linked in edges.values():
        if len(linked) <= 2:
            for left, _ in linked:
                adjacency[left].extend(right for right, _ in linked if left != right)
    components, remaining = [], set(range(len(faces)))
    while remaining:
        pending, members = [remaining.pop()], []
        while pending:
            index = pending.pop()
            members.append(index)
            for neighbor in adjacency[index]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    pending.append(neighbor)
        components.append(math.fsum(volumes[i] for i in members))
    return MeshCheck(
        len(faces),
        len(points),
        (lower, upper),
        tuple(upper[i] - lower[i] for i in range(3)),
        degenerates,
        duplicates,
        sum(len(e) == 1 for e in edges.values()),
        sum(len(e) > 2 for e in edges.values()),
        sum(len(e) == 2 and e[0][1] == e[1][1] for e in edges.values()),
        len(components),
        tuple(components),
        expected_components,
    )
