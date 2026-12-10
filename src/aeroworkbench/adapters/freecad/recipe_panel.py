"""Bounded recipe edit dialog; reuses the validated native command path."""

from dataclasses import fields, replace

from aeroworkbench.commands.editing import ApplyEdits, EditRecipe
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.domain.recipes import (
    CircularStation,
    FuselageRecipe,
    RecipeComponent,
)

from .service import create_dispatcher


def edit_selected_recipe():
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    import FreeCAD as App

    from .panel import show_panel

    doc = App.ActiveDocument
    selected = Gui.Selection.getSelection()
    dispatcher = create_dispatcher()
    result = dispatcher.execute(GetProjectState())
    if result.status != "ok" or len(selected) != 1 or selected[0].Document != doc:
        show_panel("Select one managed recipe part in the active document.")
        return
    state = result.data
    object_id = getattr(selected[0], "StableId", None)
    component = next((c for c in state.components if c.id == object_id), None)
    if not isinstance(component, RecipeComponent):
        show_panel("Select a plate, fuselage section or revolved sleeve.")
        return
    dialog = QtWidgets.QDialog(Gui.getMainWindow())
    dialog.setWindowTitle("Edit recipe: " + component.name)
    dialog.setMinimumWidth(440)
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.addWidget(
        QtWidgets.QLabel(
            "Lengths in mm; angles in degrees. Apply creates one Undo step."
        )
    )
    form = QtWidgets.QFormLayout()
    inputs = {}
    stations = None
    for item in fields(component.recipe):
        if item.name == "stations":
            stations = QtWidgets.QPlainTextEdit(dialog)
            stations.setAccessibleName("Stations: X mm, radius mm")
            stations.setPlainText(
                "\n".join(
                    f"{s.x_mm:g}, {s.radius_mm:g}" for s in component.recipe.stations
                )
            )
            stations.setMaximumHeight(130)
            form.addRow("Stations: X, radius (one per line)", stations)
        else:
            unit = "deg" if item.name.endswith("_deg") else "mm"
            label = (
                item.name.removesuffix("_mm")
                .removesuffix("_deg")
                .replace("_", " ")
                .capitalize()
                + f" ({unit})"
            )
            field = QtWidgets.QLineEdit(
                f"{getattr(component.recipe, item.name):g}", dialog
            )
            field.setMaxLength(64)
            field.setAccessibleName(label)
            inputs[item.name] = field
            form.addRow(label, field)
    layout.addLayout(form)
    if stations is not None:
        hint = QtWidgets.QLabel(
            "Circular ruled stations; radial wall differs from normal wall on taper. "
            "Station count stays fixed for this part."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
    discard = QtWidgets.QCheckBox("Discard redo to start a new branch", dialog)
    discard.setEnabled(bool(state.redo_count))
    layout.addWidget(discard)
    status = QtWidgets.QLabel("")
    status.setTextFormat(QtCore.Qt.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)
    buttons = QtWidgets.QDialogButtonBox(
        QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
    )
    buttons.button(QtWidgets.QDialogButtonBox.Ok).setText("Apply recipe")
    layout.addWidget(buttons)

    def apply():
        try:
            if (
                App.ActiveDocument is not doc
                or doc.getObject(selected[0].Name) is not selected[0]
                or Gui.Selection.getSelection() != selected
            ):
                raise ValueError(
                    "Document or selection changed. Reopen the recipe editor."
                )
            values = {name: float(field.text()) for name, field in inputs.items()}
            if isinstance(component.recipe, FuselageRecipe):
                lines = stations.toPlainText().strip().splitlines()
                if len(lines) > 8:
                    raise ValueError("Use at most eight stations.")
                parsed = []
                for line in lines:
                    cells = line.split(",")
                    if len(cells) != 2:
                        raise ValueError("Each station needs X, radius in mm.")
                    parsed.append(CircularStation(*(float(v) for v in cells)))
                values["stations"] = tuple(parsed)
            recipe = type(component.recipe)(**values)
            request = ApplyEdits(
                (EditRecipe(replace(component, recipe=recipe)),),
                expected_revision=state.revision.id,
                discard_redo=discard.isChecked(),
            )
            outcome = dispatcher.execute(request)
            if outcome.status != "ok":
                raise ValueError(outcome.error.message)
            dialog.accept()
            show_panel(
                "Recipe updated in one Undo step; dimensions and net volume checked."
            )
        except (ValueError, ReferenceError, RuntimeError) as exc:
            status.setText(str(exc))

    buttons.accepted.connect(apply)
    buttons.rejected.connect(dialog.reject)
    dialog.exec()
