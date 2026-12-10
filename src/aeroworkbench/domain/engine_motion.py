"""Explicit display-kit kinematics, independent of the CAD host and physics."""

from dataclasses import dataclass

from .validation import number, text

LP, HP, MOTOR, FIXED = "lp", "hp", "motor", "fixed"


def motion_group(print_part):
    """Classify actual kit identifiers; stationary vanes never follow rotors."""
    name = text(print_part, "print part")
    row, _, item = name.partition("-")
    if item in ("blade", "disk", "retainer"):
        if row == "Fan" or row in {f"LPC{i}" for i in range(1, 5)} | {
            f"LPT{i}" for i in range(1, 5)
        }:
            return LP
        if row in {f"HPC{i}" for i in range(1, 10)} | {"HPT1"}:
            return HP
    if name in (
        "Spinner-removable",
        "LP-shaft-front",
        "LP-shaft-rear",
        "LP-tail-drive-sleeve",
        "Driven-pulley-2-to-1",
    ):
        return LP
    if name in ("HP-hollow-shaft", "HP-rear-locking-collar"):
        return HP
    if name == "Motor-pulley-4mm-D":
        return MOTOR
    return FIXED


@dataclass(frozen=True)
class MotionState:
    """Separate angular phases preserve belt position through wraparound."""

    lp: float = 0.0
    hp: float = 0.0
    motor: float = 0.0
    reduction: float = 2.0

    def __post_init__(self):
        for key in (LP, HP, MOTOR):
            object.__setattr__(self, key, number(getattr(self, key), key) % 360)
        object.__setattr__(
            self, "reduction", number(self.reduction, "belt reduction", 2, 4)
        )

    def angle(self, group):
        if group not in (LP, HP, MOTOR):
            raise ValueError("This part is fixed to the casing")
        return getattr(self, group)

    def turn(self, driver, degrees):
        delta = number(degrees, "turn angle", -3600, 3600)
        lp, hp, motor = self.lp, self.hp, self.motor
        if driver == LP:
            lp += delta
            motor += delta * self.reduction
        elif driver == MOTOR:
            motor += delta
            lp += delta / self.reduction
        elif driver == HP:
            hp += delta
        else:
            raise ValueError("This part is fixed to the casing")
        return MotionState(lp, hp, motor, self.reduction)


def rotation_step(rpm, elapsed_s):
    """Degrees for one GUI frame; cap long stalls to avoid catch-up jumps."""
    speed = number(rpm, "preview RPM", 0.5, 60)
    elapsed = number(elapsed_s, "frame duration", 0)
    return speed * 6 * min(elapsed, 0.1)
