"""Named assembly controls; all mutations use the shared command service."""

import json
from dataclasses import replace
from pathlib import Path

from aeroworkbench.commands.assembly import (
    CheckAssemblyClearance,
    CreateAircraftDemo,
    GetAssemblyState,
    MakeInstanceIndependent,
    OpenAssembly,
    SaveAssembly,
    TessellateAssemblyPart,
    UpdateAssembly,
)
from aeroworkbench.domain.assembly import AircraftAssembly, MassInput, PrimitiveSubmodel
from aeroworkbench.domain.frames import Transform

from .host import ensure_main_thread

_panel = None


class AssemblyPanel:
    def __init__(self, parent):
        ensure_main_thread()
        from PySide import QtWidgets

        from .service import create_dispatcher

        self.service = create_dispatcher()
        self.model = None
        self.dialog = QtWidgets.QDialog(parent)
        self.dialog.setWindowTitle("Aircraft assembly, mass and balance")
        self.dialog.setObjectName("AeroAircraftAssembly")
        self.dialog.resize(920, 780)
        layout = QtWidgets.QVBoxLayout(self.dialog)
        notice = QtWidgets.QLabel(
            "ILLUSTRATIVE dimensions and mass assumptions. Not a flight-ready design. "
            "Aircraft FRD: X forward, Y right, Z down; positions/dimensions in mm. "
            "Mass distribution is uniform within each supported primitive."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        row = QtWidgets.QHBoxLayout()

        def button(label, callback, target=row):
            b = QtWidgets.QPushButton(label)
            b.setAccessibleName(label)
            b.clicked.connect(callback)
            target.addWidget(b)
            return b

        button(
            "Create illustrative aircraft", lambda: self.execute(CreateAircraftDemo())
        )
        button("Refresh assembly", self.refresh)
        button("Open assembly…", self.open)
        button("Save assembly as…", self.save)
        button("Fit assembly view", self.fit)
        layout.addLayout(row)
        self.status = QtWidgets.QLabel(
            "Choose an assembly or create the illustrative model"
        )
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Assembly mass availability")
        layout.addWidget(self.status)
        form = QtWidgets.QFormLayout()
        layout.addLayout(form)
        self.instance = QtWidgets.QComboBox()
        self.instance.setAccessibleName("Assembly component")
        form.addRow("Physical component", self.instance)
        self.part_notice = QtWidgets.QLabel()
        self.part_notice.setWordWrap(True)
        form.addRow("Definition and sharing", self.part_notice)
        self.pose = []
        for name, limit in (
            ("X position mm", 1e6),
            ("Y position mm", 1e6),
            ("Z position mm", 1e6),
            ("Roll degrees", 360),
            ("Pitch degrees", 360),
            ("Yaw degrees", 360),
        ):
            spin = QtWidgets.QDoubleSpinBox()
            spin.setRange(-limit, limit)
            spin.setDecimals(6)
            spin.setAccessibleName(name)
            form.addRow(name, spin)
            self.pose.append(spin)
        self.dimensions = []
        dimrow = QtWidgets.QHBoxLayout()
        for name in ("Part length mm", "Part width or radius mm", "Part height mm"):
            spin = QtWidgets.QDoubleSpinBox()
            spin.setRange(0.001, 100000)
            spin.setDecimals(6)
            spin.setAccessibleName(name)
            dimrow.addWidget(spin)
            self.dimensions.append(spin)
        form.addRow("Shared submodel dimensions", dimrow)
        self.scope = QtWidgets.QComboBox()
        self.scope.setAccessibleName("Mass input scope")
        self.scope.addItems(
            ["Part definition (all linked instances)", "Selected instance override"]
        )
        form.addRow("Mass source scope", self.scope)
        self.mode = QtWidgets.QComboBox()
        self.mode.setAccessibleName("Mass input method")
        for label, mode in (
            ("Missing input", "missing"),
            ("Explicit mass (kg)", "explicit_mass"),
            ("Density (kg/m³)", "density"),
        ):
            self.mode.addItem(label, mode)
        form.addRow("Method", self.mode)
        self.value = QtWidgets.QDoubleSpinBox()
        self.value.setRange(0, 1e9)
        self.value.setDecimals(9)
        self.value.setAccessibleName("Mass or density value")
        form.addRow("Value in selected SI unit", self.value)
        self.source = QtWidgets.QLineEdit()
        self.source.setAccessibleName("Mass or density source")
        form.addRow("Source or missing-input reason", self.source)
        actions = QtWidgets.QHBoxLayout()
        layout.addLayout(actions)
        button("Apply component changes", self.apply, actions)
        button("Make instance independent", self.independent, actions)
        button("Inherit part mass", self.inherit, actions)
        button("Tessellate prototype on request", self.tessellate, actions)
        clearance = QtWidgets.QHBoxLayout()
        layout.addLayout(clearance)
        self.second = QtWidgets.QComboBox()
        self.second.setAccessibleName("Other clearance component")
        clearance.addWidget(self.second)
        button("Check pair clearance", self.clearance, clearance)
        self.report = QtWidgets.QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Aircraft mass CG inertia and diagnostics")
        layout.addWidget(self.report, 1)
        self.instance.currentIndexChanged.connect(self.select)
        self.scope.currentIndexChanged.connect(self.load_mass)
        self.mode.currentIndexChanged.connect(self.mass_method_changed)
        self.refresh()

    def execute(self, request):
        try:
            result = self.service.execute(request)
            if result.status != "ok":
                raise ValueError(result.error.message)
            self.show(result.data)
            return result.data
        except Exception as exc:
            self.model = None
            self.status.setText("UNAVAILABLE — " + str(exc))
            self.report.clear()
            return None

    def show(self, outcome):
        previous = self.instance.currentData()
        self.model = AircraftAssembly.from_dict(outcome.assembly)
        for combo in (self.instance, self.second):
            combo.blockSignals(True)
            combo.clear()
            for i in self.model.instances:
                combo.addItem(i.name + " (" + i.role + ")", i.id)
            combo.blockSignals(False)
        index = self.instance.findData(previous)
        if index >= 0:
            self.instance.setCurrentIndex(index)
        if self.second.count() > 1:
            self.second.setCurrentIndex(1)
        self.select()
        mass = outcome.mass_balance
        if mass["total_mass_kg"] is None:
            self.status.setText(
                "UNAVAILABLE total mass / CG / inertia. Known subtotal: "
                + str(mass["known_mass_kg"])
                + " kg. Missing: "
                + ", ".join(i["name"] for i in mass["missing"])
            )
        else:
            cg = [round(v * 1000, 6) for v in mass["center_of_gravity_m"]]
            self.status.setText(
                f"Assumed total mass: {mass['total_mass_kg']:.9g} kg. "
                f"CG FRD (mm): {cg}. Physical validation unavailable."
            )
        self.report.setPlainText(
            json.dumps(
                {
                    "mass_balance": mass,
                    "revision": self.model.revision_number,
                    "details": outcome.details,
                },
                indent=2,
            )
        )

    def refresh(self):
        self.execute(GetAssemblyState())

    def selected(self):
        if self.model is None:
            raise ValueError("Refresh a valid assembly first")
        instance = next(
            i for i in self.model.instances if i.id == self.instance.currentData()
        )
        return instance, next(p for p in self.model.parts if p.id == instance.part_id)

    def select(self):
        if self.model is None or self.instance.currentIndex() < 0:
            return
        instance, part = self.selected()
        for spin, v in zip(
            self.pose,
            (
                *instance.transform.translation_mm,
                instance.transform.roll_deg,
                instance.transform.pitch_deg,
                instance.transform.yaw_deg,
            ),
        ):
            spin.setValue(v)
        for n, spin in enumerate(self.dimensions):
            spin.setEnabled(n < len(part.submodel.dimensions_mm))
            spin.setValue(
                part.submodel.dimensions_mm[n]
                if n < len(part.submodel.dimensions_mm)
                else 1
            )
        count = sum(i.part_id == part.id for i in self.model.instances)
        self.part_notice.setText(
            f"{part.name}; {part.submodel.kind}; shared by {count} instances. "
            + (
                "Dimensions: length / outer radius / inner radius (mm). "
                if part.submodel.kind == "sleeve"
                else ""
            )
            + "Geometry edits affect every linked instance. "
            "Mass overrides take precedence."
        )
        self.scope.blockSignals(True)
        self.scope.setCurrentIndex(1 if instance.mass_override is not None else 0)
        self.scope.blockSignals(False)
        self.load_mass()

    def load_mass(self):
        if self.model is None or self.instance.currentIndex() < 0:
            return
        instance, part = self.selected()
        m = (
            part.mass
            if self.scope.currentIndex() == 0
            else instance.mass_override or part.mass
        )
        self.mode.setCurrentIndex(self.mode.findData(m.mode))
        self.value.setValue(m.value or 0)
        self.source.setText(m.source)
        self.value.setEnabled(m.mode != "missing")

    def mass_method_changed(self):
        supplied = self.mode.currentData() != "missing"
        self.value.setEnabled(supplied)
        if supplied and self.source.text().strip().casefold() == "not supplied":
            self.source.clear()

    def apply(self):
        try:
            instance, part = self.selected()
            mode = self.mode.currentData()
            mass = MassInput(
                mode,
                None if mode == "missing" else self.value.value(),
                self.source.text(),
            )
            t = [spin.value() for spin in self.pose]
            updated = replace(instance, transform=Transform(tuple(t[:3]), *t[3:]))
            shape = PrimitiveSubmodel(
                part.submodel.kind,
                tuple(
                    spin.value()
                    for spin in self.dimensions[: len(part.submodel.dimensions_mm)]
                ),
            )
            part = replace(
                part,
                submodel=shape,
                mass=mass if self.scope.currentIndex() == 0 else part.mass,
            )
            if self.scope.currentIndex() == 1:
                updated = replace(updated, mass_override=mass)
            model = self.model.revise(
                parts=tuple(part if p.id == part.id else p for p in self.model.parts),
                instances=tuple(
                    updated if i.id == instance.id else i for i in self.model.instances
                ),
            )
            if model == self.model:
                return
            self.execute(UpdateAssembly(model, self.model.revision_id))
        except Exception as exc:
            self.status.setText("Input rejected: " + str(exc))

    def independent(self):
        try:
            instance, _ = self.selected()
            self.execute(MakeInstanceIndependent(instance.id, self.model.revision_id))
        except Exception as exc:
            self.status.setText(str(exc))

    def inherit(self):
        try:
            instance, _ = self.selected()
            model = self.model.revise(
                instances=tuple(
                    replace(i, mass_override=None) if i.id == instance.id else i
                    for i in self.model.instances
                )
            )
            if model != self.model:
                self.execute(UpdateAssembly(model, self.model.revision_id))
        except Exception as exc:
            self.status.setText(str(exc))

    def tessellate(self):
        try:
            instance, _ = self.selected()
            self.execute(
                TessellateAssemblyPart(
                    instance.id, expected_revision=self.model.revision_id
                )
            )
        except Exception as exc:
            self.status.setText(str(exc))

    def clearance(self):
        try:
            instance, _ = self.selected()
            self.execute(
                CheckAssemblyClearance(
                    instance.id,
                    self.second.currentData(),
                    expected_revision=self.model.revision_id,
                )
            )
        except Exception as exc:
            self.status.setText(str(exc))

    def save(self):
        from PySide import QtWidgets

        if self.model is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self.dialog,
            "Save aircraft assembly as",
            "illustrative-aircraft.FCStd",
            "FreeCAD assembly (*.FCStd)",
        )
        if path:
            self.execute(
                SaveAssembly(
                    path if Path(path).suffix.lower() == ".fcstd" else path + ".FCStd",
                    self.model.revision_id,
                )
            )

    def open(self):
        from PySide import QtWidgets

        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self.dialog,
            "Open matched aircraft assembly",
            "",
            "FreeCAD assembly (*.FCStd)",
        )
        if path:
            self.execute(OpenAssembly(path))

    def fit(self):
        import FreeCADGui as Gui

        if self.model is not None:
            Gui.activeDocument().activeView().viewAxonometric()
            Gui.activeDocument().activeView().fitAll()


def show_assembly():
    global _panel
    ensure_main_thread()
    import FreeCADGui as Gui

    if _panel is None:
        _panel = AssemblyPanel(Gui.getMainWindow())
    else:
        _panel.refresh()
    _panel.dialog.show()
    _panel.dialog.raise_()
    _panel.dialog.activateWindow()
    return _panel
