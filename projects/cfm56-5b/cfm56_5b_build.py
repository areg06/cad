"""Standalone entry using the same managed command as the in-app assistant."""


def build(parameters=None):
    from aeroworkbench.adapters.freecad.host import create_project_document
    from aeroworkbench.adapters.freecad.service import create_dispatcher
    from aeroworkbench.commands.editing import ApplyEdits, CreateRecipe
    from aeroworkbench.domain.cfm56 import CFM56Recipe
    from aeroworkbench.domain.model import Project
    from aeroworkbench.domain.recipes import RecipeComponent

    doc = create_project_document("A320_CFM56_5B")
    component = RecipeComponent(
        name="A320ceo CFM56-5B · schematic", recipe=parameters or CFM56Recipe()
    )
    request = ApplyEdits(
        (CreateRecipe(component),),
        expected_revision=Project.from_json(doc.AeroProject.ProjectJSON).geometry.id,
    )
    result = create_dispatcher().execute(request)
    if result.status != "ok":
        import FreeCAD as App

        App.closeDocument(doc.Name)
        raise ValueError(result.error.message)
    return doc


def validate(doc):
    from aeroworkbench.adapters.freecad.engine_schematic import validate_engine
    from aeroworkbench.domain.model import Project

    component = Project.from_json(doc.AeroProject.ProjectJSON).geometry.components[0]
    obj = next(o for o in doc.Objects if getattr(o, "StableId", None) == component.id)
    return validate_engine(obj, component)
