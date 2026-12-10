"""Bounded flat MCP forms from the pinned0.169 protocol; no automatic consent."""

import json
from dataclasses import dataclass

from aeroworkbench.domain.validation import number


@dataclass(frozen=True)
class FormField:
    name: str
    title: str
    kind: str
    required: bool
    description: str = ""
    choices: tuple = ()
    minimum: float | None = None
    maximum: float | None = None
    min_length: int = 0
    max_length: int = 1024


def _label(value, limit=512):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Form text exceeds the supported bound")
    return value


def form_fields(params):
    """Validate before building widgets; reject nested/URL/unknown form semantics."""
    if not isinstance(params, dict) or params.get("mode", "form") not in (
        "form",
        "openai/form",
        "openaiForm",
    ):
        raise ValueError("Only in-app flat forms are supported")
    if len(json.dumps(params, allow_nan=False).encode()) > 8192:
        raise ValueError("Form exceeds8192bytes")
    _label(params.get("message", ""), 3500)
    _label(params.get("serverName", ""), 128)
    schema = params.get("requestedSchema")
    if (
        not isinstance(schema, dict)
        or schema.get("type") != "object"
        or set(schema)
        - {"$schema", "type", "properties", "required", "additionalProperties"}
        or schema.get("additionalProperties", False) is not False
    ):
        raise ValueError("Unsupported form schema; no input was submitted")
    properties = schema.get("properties")
    required = schema.get("required")
    if required is None:
        required = []
    if (
        not isinstance(properties, dict)
        or len(properties) > 8
        or not isinstance(required, list)
        or any(not isinstance(n, str) for n in required)
        or len(set(required)) != len(required)
        or not set(required) <= set(properties)
    ):
        raise ValueError("Use at most eight declared form fields")
    result = []
    for name, entry in properties.items():
        _label(name, 64)
        if (
            not name
            or not isinstance(entry, dict)
            or set(entry)
            - {
                "type",
                "title",
                "description",
                "default",
                "enum",
                "enumNames",
                "oneOf",
                "minimum",
                "maximum",
                "minLength",
                "maxLength",
                "format",
            }
            or entry.get("format") is not None
        ):
            raise ValueError("Unsupported field schema")
        kind = entry.get("type")
        if kind not in ("string", "number", "integer", "boolean"):
            raise ValueError("Nested objects and arrays are not supported")
        allowed = {"type", "title", "description", "default"}
        allowed |= (
            {"minimum", "maximum"}
            if kind in ("number", "integer")
            else {"enum", "enumNames", "oneOf", "minLength", "maxLength", "format"}
            if kind == "string"
            else set()
        )
        if set(entry) - allowed or ("enum" in entry and "oneOf" in entry):
            raise ValueError("Unsupported constraints for this field type")
        choices = ()
        if "oneOf" in entry:
            items = entry["oneOf"]
            if not isinstance(items, list) or any(
                not isinstance(v, dict) or set(v) != {"const", "title"} for v in items
            ):
                raise ValueError("Unsupported choice schema")
            choices = tuple((_label(v["const"]), _label(v["title"])) for v in items)
        elif "enum" in entry:
            items = entry["enum"]
            titles = entry.get("enumNames") or items
            if (
                not isinstance(items, list)
                or not isinstance(titles, list)
                or len(items) != len(titles)
            ):
                raise ValueError("Choice titles must match the declared values")
            choices = tuple((_label(v), _label(t)) for v, t in zip(items, titles))
        if choices:
            if (
                kind != "string"
                or not 1 <= len(choices) <= 16
                or len({v for v, _ in choices}) != len(choices)
            ):
                raise ValueError("Invalid form choices")
            # Existing application policy offers one-time consent, not new
            # session/rule grants disguised as a form choice.
            persistent = {
                "acceptforsession",
                "approveforsession",
                "allowsession",
                "allowforsession",
                "alwaysallow",
                "acceptforrule",
                "allowalways",
                "always",
                "approvealways",
                "approvesession",
            }
            choices = tuple(
                (v, t)
                for v, t in choices
                if v.replace("_", "").replace("-", "").lower() not in persistent
            )
            if not choices:
                raise ValueError("No one-time form choices are available")
        elif "enum" in entry or "oneOf" in entry:
            raise ValueError("Empty choices are unsupported")
        minimum = entry.get("minimum")
        maximum = entry.get("maximum")
        if minimum is not None:
            minimum = number(minimum, "form minimum")
        if maximum is not None:
            maximum = number(maximum, "form maximum")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Invalid form number bounds")
        lo, hi = entry.get("minLength", 0), entry.get("maxLength", 1024)
        if type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= 1024:
            raise ValueError("Invalid form text bounds")
        result.append(
            FormField(
                name,
                _label(entry.get("title") or name),
                kind,
                name in required,
                _label(entry.get("description") or ""),
                choices,
                minimum,
                maximum,
                lo,
                hi,
            )
        )
    return tuple(result)


def form_content(params, answers):
    specs = form_fields(params)
    if not isinstance(answers, dict) or set(answers) - {f.name for f in specs}:
        raise ValueError("Answer only the declared form fields")
    result = {}
    for f in specs:
        value = answers.get(f.name)
        if value is None or (value == "" and not f.required):
            if f.required:
                raise ValueError("Answer: " + f.title)
            continue
        if f.kind == "boolean":
            if type(value) is not bool:
                raise ValueError("Choose Yes or No: " + f.title)
        elif f.kind in ("number", "integer"):
            if isinstance(value, str):
                try:
                    value = int(value) if f.kind == "integer" else float(value)
                except ValueError:
                    raise ValueError("Enter a valid number: " + f.title) from None
            if f.kind == "integer" and type(value) is not int:
                raise ValueError("Enter an integer: " + f.title)
            number(value, f.title, f.minimum, f.maximum)
        elif (
            not isinstance(value, str) or not f.min_length <= len(value) <= f.max_length
        ):
            raise ValueError("Enter valid text: " + f.title)
        if f.choices and value not in {v for v, _ in f.choices}:
            raise ValueError("Choose a declared option: " + f.title)
        result[f.name] = value
    return result
