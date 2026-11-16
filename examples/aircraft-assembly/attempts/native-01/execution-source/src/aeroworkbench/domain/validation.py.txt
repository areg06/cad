"""Small, strict validators shared by the public serialization boundary."""

import math
from uuid import UUID, uuid4


class ValidationError(ValueError):
    """Input violates the domain contract."""


class UnsupportedSchema(ValidationError):
    """A newer schema needs a compatible reader, never a guessed migration."""


def number(value, name, lower=None, upper=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} must be a finite number")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValidationError(f"{name} is out of numeric range") from exc
    if not math.isfinite(value):
        raise ValidationError(f"{name} must be finite")
    if lower is not None and value < lower:
        raise ValidationError(f"{name} must be >= {lower}")
    if upper is not None and value > upper:
        raise ValidationError(f"{name} must be <= {upper}")
    return value


def integer(value, name, lower=0, upper=2**63 - 1):
    if type(value) is not int or not lower <= value <= upper:
        raise ValidationError(f"{name} must be an integer in [{lower}, {upper}]")
    return value


def text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise ValidationError(
            f"{name} must be nonempty text of at most 1000 characters"
        )
    return value


def new_id():
    return str(uuid4())


def stable_id(value, name="id"):
    try:
        valid = isinstance(value, str) and str(UUID(value)) == value
    except (ValueError, AttributeError):
        valid = False
    if not valid:
        raise ValidationError(f"{name} must be a canonical UUID string")
    return value


def vector3(value, name="vector"):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValidationError(f"{name} must have three finite coordinates")
    return tuple(number(x, f"{name}[{i}]") for i, x in enumerate(value))


def fields(value, required, name):
    if not isinstance(value, dict) or set(value) != set(required):
        raise ValidationError(
            f"{name} requires exactly these fields: {sorted(required)}"
        )
    return value


def records(value, cls, name):
    if not isinstance(value, tuple) or any(not isinstance(v, cls) for v in value):
        label = (
            " or ".join(c.__name__ for c in cls)
            if isinstance(cls, tuple)
            else cls.__name__
        )
        raise ValidationError(f"{name} must be a tuple of {label}")
    ids = [v.id for v in value]
    if len(ids) != len(set(ids)):
        raise ValidationError(f"{name} contains duplicate IDs")


def array(value, name):
    if not isinstance(value, list):
        raise ValidationError(f"{name} must be an array")
    return value
