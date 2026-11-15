"""Revision-bound derived scene preparation; CPU rendering is an external worker."""

from dataclasses import dataclass, field

from aeroworkbench.domain.rendering import RenderSettings, SavedCamera
from aeroworkbench.domain.validation import stable_id


@dataclass(frozen=True)
class PrepareRender:
    object_ids: tuple
    expected_revision: str
    camera: SavedCamera = field(default_factory=SavedCamera)
    settings: RenderSettings = field(default_factory=RenderSettings)

    def __post_init__(self):
        stable_id(self.expected_revision, "render source revision")
        if (
            not isinstance(self.object_ids, tuple)
            or not 1 <= len(self.object_ids) <= 16
        ):
            raise ValueError("Select1–16 render components")
        if len(set(self.object_ids)) != len(self.object_ids):
            raise ValueError("Render components must be unique")
        for identifier in self.object_ids:
            stable_id(identifier, "render component")
        if not isinstance(self.camera, SavedCamera) or not isinstance(
            self.settings, RenderSettings
        ):
            raise ValueError("Validated saved camera and CPU settings required")


@dataclass(frozen=True)
class RenderSceneOutcome:
    project_id: str
    geometry_revision_id: str
    job_id: str
    directory: str
    scene_path: str
    glb_sha256: str
    parts: tuple
    source_unchanged: bool
