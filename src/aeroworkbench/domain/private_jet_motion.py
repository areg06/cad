"""Visual two-spool connections for the original hand-turned private-jet kit."""

from dataclasses import dataclass

from .engine_motion import FIXED, HP, LP
from .private_jet_kit import catalogue
from .validation import number, text

_LP = {
    *(
        row + suffix
        for row in ("Fan", "Booster", "LPT1", "LPT2")
        for suffix in ("-blade", "-disc", "-retainer")
    ),
    "LP-shaft-front",
    "LP-shaft-rear",
    "LP-locking-collar",
    "Spinner",
}
_HP = {
    "HPT-blade",
    "HPT-disc",
    "HPT-retainer",
    "Centrifugal-impeller",
    "HP-hollow-shaft",
    "HP-locking-collar",
    "Fuel-slinger-demonstrator",
}
_GROUPS = {
    part.stem: LP if part.name in _LP else HP if part.name in _HP else FIXED
    for part in catalogue()
}


def spool_group(print_part):
    """Use exact registered part IDs, keeping bearings, stators and cases fixed."""
    name = text(print_part, "private-jet print part")
    if name not in _GROUPS:
        raise ValueError("Unknown part in the private-jet motion definition")
    return _GROUPS[name]


@dataclass(frozen=True)
class PrivateJetMotionState:
    """Independent angular phases, with no motor, belt ratio or dynamics model."""

    lp: float = 0.0
    hp: float = 0.0

    def __post_init__(self):
        for key in (LP, HP):
            object.__setattr__(self, key, number(getattr(self, key), key) % 360)

    def angle(self, group):
        if group not in (LP, HP):
            raise ValueError("Select an LP or HP moving part")
        return getattr(self, group)

    def turn(self, driver, degrees):
        delta = number(degrees, "turn angle", -3600, 3600)
        if driver == LP:
            return PrivateJetMotionState(self.lp + delta, self.hp)
        if driver == HP:
            return PrivateJetMotionState(self.lp, self.hp + delta)
        raise ValueError("Select an LP or HP moving part")
