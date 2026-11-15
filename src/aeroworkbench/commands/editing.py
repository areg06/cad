"""Typed, host-free atomic edit batches and snapshot-based undo/redo requests."""

from dataclasses import dataclass, field

from aeroworkbench.domain.model import WingComponent
from aeroworkbench.domain.primitives import BoxDimensions
from aeroworkbench.domain.recipes import RecipeComponent
from aeroworkbench.domain.references import WingDatum
from aeroworkbench.domain.validation import new_id, stable_id, text

from .inspection import Revision


@dataclass(frozen=True)
class CreateBox:
    dimensions: BoxDimensions
    object_id: str = field(default_factory=new_id)
    label: str = "Box"

    def __post_init__(self):
        stable_id(self.object_id, "object id")
        text(self.label, "object label")
        if not isinstance(self.dimensions, BoxDimensions):
            raise ValueError("Box dimensions must be validated BoxDimensions")


@dataclass(frozen=True)
class EditBox:
    object_id: str
    dimensions: BoxDimensions

    def __post_init__(self):
        stable_id(self.object_id, "object id")
        if not isinstance(self.dimensions, BoxDimensions):
            raise ValueError("Box dimensions must be validated BoxDimensions")


@dataclass(frozen=True)
class DeleteObject:
    object_id: str

    def __post_init__(self):
        stable_id(self.object_id, "object id")


@dataclass(frozen=True)
class CreateWing:
    component: WingComponent = field(default_factory=WingComponent)

    def __post_init__(self):
        if not isinstance(self.component, WingComponent):
            raise ValueError("A validated WingComponent is required")

    @property
    def object_id(self):
        return self.component.id


@dataclass(frozen=True)
class EditWing(CreateWing):
    pass


@dataclass(frozen=True)
class CreateRecipe:
    component: RecipeComponent

    def __post_init__(self):
        if not isinstance(self.component, RecipeComponent):
            raise ValueError("A validated RecipeComponent is required")

    @property
    def object_id(self):
        return self.component.id


@dataclass(frozen=True)
class EditRecipe(CreateRecipe):
    pass


@dataclass(frozen=True)
class CreateWingDatum:
    reference: WingDatum

    def __post_init__(self):
        if not isinstance(self.reference, WingDatum):
            raise ValueError("A validated semantic WingDatum is required")

    @property
    def object_id(self):
        return self.reference.id


@dataclass(frozen=True, kw_only=True)
class HistoryRequest:
    expected_revision: str
    transaction_id: str = field(default_factory=new_id)

    def __post_init__(self):
        stable_id(self.expected_revision, "expected revision")
        stable_id(self.transaction_id, "transaction id")


@dataclass(frozen=True)
class ApplyEdits(HistoryRequest):
    actions: tuple[
        CreateBox
        | EditBox
        | DeleteObject
        | CreateWing
        | EditWing
        | CreateWingDatum
        | CreateRecipe
        | EditRecipe,
        ...,
    ]
    discard_redo: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.discard_redo) is not bool:
            raise ValueError("discard_redo must be boolean")
        if (
            not isinstance(self.actions, tuple)
            or not 1 <= len(self.actions) <= 100
            or any(
                type(a)
                not in (
                    CreateBox,
                    EditBox,
                    DeleteObject,
                    CreateWing,
                    EditWing,
                    CreateWingDatum,
                    CreateRecipe,
                    EditRecipe,
                )
                for a in self.actions
            )
        ):
            raise ValueError("An edit batch requires 1..100 typed actions")


@dataclass(frozen=True)
class Undo(HistoryRequest):
    pass


@dataclass(frozen=True)
class Redo(HistoryRequest):
    pass


@dataclass(frozen=True)
class MutationOutcome:
    project_id: str
    previous_revision: Revision
    revision: Revision
    created: tuple[str, ...] = ()
    edited: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()
    source_transaction_id: str | None = None
