"""Create a fresh identified copy of the explicitly illustrative aircraft."""

from dataclasses import replace
from pathlib import Path

from aeroworkbench.domain.assembly import AircraftAssembly
from aeroworkbench.domain.validation import new_id


def illustrative_aircraft():
    original = AircraftAssembly.from_json(
        Path(__file__).with_name("resources").joinpath("aircraft_demo.json").read_text()
    )
    ids = {part.id: new_id() for part in original.parts}
    return replace(
        original,
        id=new_id(),
        revision_id=new_id(),
        revision_number=0,
        parts=tuple(replace(p, id=ids[p.id]) for p in original.parts),
        instances=tuple(
            replace(i, id=new_id(), part_id=ids[i.part_id]) for i in original.instances
        ),
    )
