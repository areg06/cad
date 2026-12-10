"""Modern native workspace around FreeCAD's existing 3D view and command service."""

from pathlib import Path

from aeroworkbench.adapters.workspace_presenter import (
    component_branches,
    grouped_components,
    readable_feedback,
)
from aeroworkbench.domain.reference_editor import ReferenceDimensions

from .host import ensure_main_thread
from .workspace_document import (
    components,
    document_kind,
    edit_reference,
    engine_owner,
    isolate_components,
    open_document,
    prepare_part_selection,
    read_dimensions,
    reference_history,
    save_document,
    selection_dimensions,
    set_component_visibility,
)

PANEL_ID = "AeroWorkbenchProjectPanel"
_workspace = None


def _eliding_button_type(q, core):
    class ComponentButton(q.QPushButton):
        def __init__(self, text, parent=None):
            super().__init__(text, parent)
            self.full_text = text

        def resizeEvent(self, event):
            text = self.fontMetrics().elidedText(
                self.full_text, core.Qt.ElideRight, max(20, self.width() - 18)
            )
            self.setText(text.replace("&", "&&"))
            super().resizeEvent(event)

    return ComponentButton


def current_workspace():
    return _workspace if _workspace is not None and _workspace.active else None


def show_workspace(detail=""):
    global _workspace
    ensure_main_thread()
    if _workspace is None:
        _workspace = Workspace()
    _workspace.activate()
    if detail:
        _workspace.feedback(readable_feedback(detail))
    return _workspace.inspector


def hide_workspace():
    if _workspace is not None:
        _workspace.deactivate()


class Workspace:
    def __init__(self):
        import FreeCADGui as Gui
        from PySide import QtCore, QtWidgets

        self.QtCore, self.QtWidgets = QtCore, QtWidgets
        self.component_button_type = _eliding_button_type(QtWidgets, QtCore)
        self.window = Gui.getMainWindow()
        from .exploded_view import ExplodedView

        self.exploded_view = ExplodedView()
        self.active = False
        self.original_state = None
        self.native_visibility = []
        self.shortcuts = []
        self.saved_shortcuts = []
        self.expanded = set()
        self.collapsed_components = set()
        self.items = ()
        self.context_doc = None
        self.navigation_key = None
        self.reference_doc = None
        self.reference_values = None
        self.reference_dirty = False
        self.updating = False
        self.palette_dialog = None
        self.popup_menu = None
        self.recovery_dialog = None
        self.runtime_controls = None
        self.mechanism_controls = None
        self.timer = QtCore.QTimer(self.window)
        self.timer.setObjectName("AeroWorkspaceRefreshTimer")
        self.timer.setSingleShot(True)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.refresh)
        self._build_header()
        self._build_navigator()
        self._build_inspector()
        for widget in (self.header, self.navigator, self.inspector):
            widget.hide()
        self.observer = self._observer()
        self._build_shortcuts()
        QtCore.QCoreApplication.instance().aboutToQuit.connect(self.deactivate)

    def _label(self, text, name="", parent=None):
        label = self.QtWidgets.QLabel(text, parent)
        label.setTextFormat(self.QtCore.Qt.PlainText)
        if name:
            label.setObjectName(name)
        return label

    def _button(self, text, callback, name="", parent=None, *, elide=False):
        cls = self.component_button_type if elide else self.QtWidgets.QPushButton
        button = cls(text, parent)
        if name:
            button.setObjectName(name)
        button.setAccessibleName(text)
        button.clicked.connect(lambda checked=False: self.perform(callback))
        return button

    def perform(self, callback):
        try:
            callback()
        except Exception as exc:
            self.feedback(str(exc))
        self.schedule()

    def feedback(self, text):
        self.status.setText(str(text)[:220])
        self.status.setToolTip(str(text))

    def _dock(self, title, name, area):
        dock = self.QtWidgets.QDockWidget(title, self.window)
        dock.setObjectName(name)
        dock.setFeatures(self.QtWidgets.QDockWidget.NoDockWidgetFeatures)
        dock.setTitleBarWidget(self.QtWidgets.QWidget(dock))
        dock.setAllowedAreas(area)
        self.window.addDockWidget(area, dock)
        return dock

    def _build_header(self):
        from PySide import QtGui

        q = self.QtWidgets
        self.header = q.QToolBar("AeroWorkbench workspace", self.window)
        self.header.setObjectName("AeroWorkspaceHeader")
        self.header.setMovable(False)
        self.header.setFloatable(False)
        self.window.addToolBar(self.QtCore.Qt.TopToolBarArea, self.header)
        body = q.QWidget(self.header)
        body.setObjectName("AeroHeaderContent")
        body.setSizePolicy(q.QSizePolicy.Expanding, q.QSizePolicy.Preferred)
        row = q.QHBoxLayout(body)
        row.setContentsMargins(3, 2, 3, 2)
        row.setSpacing(5)
        row.addWidget(self._label("aeroworkbench", "AeroBrand"))
        self.file_button = self._button("File  ▾", self.file_menu)
        row.addWidget(self.file_button)
        self.create_button = self._button("＋  Create", self.create_menu, "AeroOutline")
        row.addWidget(self.create_button)
        self.undo_button = self._button("", lambda: self.history(False))
        self.undo_button.setIcon(
            QtGui.QIcon(str(Path(__file__).with_name("resources") / "undo.svg"))
        )
        self.undo_button.setFixedWidth(32)
        self.undo_button.setAccessibleName("Undo model change")
        self.undo_button.setToolTip("Undo model change")
        row.addWidget(self.undo_button)
        self.redo_button = self._button("", lambda: self.history(True))
        self.redo_button.setIcon(
            QtGui.QIcon(str(Path(__file__).with_name("resources") / "redo.svg"))
        )
        self.redo_button.setFixedWidth(32)
        self.redo_button.setAccessibleName("Redo model change")
        self.redo_button.setToolTip("Redo model change")
        row.addWidget(self.redo_button)
        row.addStretch(1)
        row.addWidget(
            self._button(
                "Search commands    ⌘K", self.command_palette, "AeroSearchButton"
            )
        )
        row.addStretch(1)
        self.section_button = self._button(
            "Section view", self.toggle_section, "AeroOutline"
        )
        row.addWidget(self.section_button)
        self.explode_button = self._button(
            "Exploded view", self.toggle_exploded, "AeroOutline"
        )
        row.addWidget(self.explode_button)
        self.animate_button = self._button(
            "Animate", self.animate_engine, "AeroOutline"
        )
        self.animate_button.setAccessibleName("Animate engine")
        row.addWidget(self.animate_button)
        self.airflow_button = self._button(
            "Airflow", lambda: self.airflow_controls.toggle(), "AeroOutline"
        )
        self.airflow_button.setCheckable(True)
        self.airflow_button.setAccessibleName("Engine airflow and aerodynamics")
        row.addWidget(self.airflow_button)
        self.render_button = self._button(
            "Render", lambda: self.command("Aero_RenderPreview")
        )
        row.addWidget(self.render_button)
        self.export_button = self._button("Export", self.export, "AeroPrimary")
        row.addWidget(self.export_button)
        self.advanced_button = self._button("•••", self.advanced_menu)
        row.addWidget(self.advanced_button)
        self.header.addWidget(body)

    def _build_navigator(self):
        q = self.QtWidgets
        self.navigator = self._dock(
            "Model", "AeroWorkspaceNavigator", self.QtCore.Qt.LeftDockWidgetArea
        )
        self.navigator.setMinimumWidth(235)
        self.navigator.setMaximumWidth(360)
        body = q.QWidget(self.navigator)
        body.setObjectName("AeroNavigator")
        layout = q.QVBoxLayout(body)
        layout.setContentsMargins(16, 16, 14, 12)
        layout.setSpacing(6)
        self.document_button = self._button("Untitled  ▾", self.document_menu)
        self.document_button.setObjectName("AeroDocumentSwitcher")
        layout.addWidget(self.document_button)
        self.model_info = self._label("Start a model", "AeroQuietText")
        layout.addWidget(self.model_info)
        layout.addWidget(self._label("MODEL", "AeroSectionTitle"))
        self.filter = q.QLineEdit(body)
        self.filter.setPlaceholderText("Find a component…")
        self.filter.setAccessibleName("Find a component")
        self.filter.textChanged.connect(self.rebuild_navigation)
        layout.addWidget(self.filter)
        self.component_scroll = q.QScrollArea(body)
        self.component_scroll.setObjectName("AeroComponentScroll")
        self.component_scroll.setWidgetResizable(True)
        layout.addWidget(self.component_scroll, 1)
        view_row = q.QHBoxLayout()
        view_row.addWidget(self._button("Fit", self.fit, "AeroOutline"))
        view_row.addWidget(
            self._button("Isometric", lambda: self.view("viewAxonometric"))
        )
        view_row.addWidget(self._button("Front", lambda: self.view("viewLeft")))
        layout.addLayout(view_row)
        layout.addWidget(self._label("WORKSPACE", "AeroSectionTitle"))
        layout.addWidget(self._button("✦   Assistant", self.assistant))
        layout.addWidget(self._button("›_   Terminal", self.terminal))
        self.status = self._label("Ready", "AeroFeedback")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.navigator.setWidget(body)

    def _build_inspector(self):
        q = self.QtWidgets
        self.inspector = self._dock(
            "Inspector", PANEL_ID, self.QtCore.Qt.RightDockWidgetArea
        )
        self.inspector.setMinimumWidth(300)
        self.inspector.setMaximumWidth(420)
        outer = q.QScrollArea(self.inspector)
        outer.setWidgetResizable(True)
        body = q.QWidget(outer)
        body.setObjectName("AeroInspector")
        layout = q.QVBoxLayout(body)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        layout.addWidget(self._label("INSPECTOR", "AeroSectionTitle"))
        self.selection_title = self._label("Model overview", "AeroInspectorTitle")
        self.selection_title.setWordWrap(True)
        layout.addWidget(self.selection_title)
        self.selection_info = self._label(
            "Select a component in the model or viewport.", "AeroQuietText"
        )
        self.selection_info.setWordWrap(True)
        layout.addWidget(self.selection_info)
        self.mechanism_host = q.QWidget(body)
        self.mechanism_layout = q.QVBoxLayout(self.mechanism_host)
        self.mechanism_layout.setContentsMargins(0, 0, 0, 0)
        self.mechanism_host.hide()
        layout.addWidget(self.mechanism_host)
        self.metrics = q.QFrame(body)
        self.metrics.setObjectName("AeroMetricCard")
        metric_layout = q.QHBoxLayout(self.metrics)
        self.metric_values = []
        for axis in ("X", "Y", "Z"):
            column = q.QVBoxLayout()
            column.addWidget(self._label(axis + " · mm", "AeroQuietText"))
            value = self._label("—")
            self.metric_values.append(value)
            column.addWidget(value)
            metric_layout.addLayout(column)
        layout.addWidget(self.metrics)
        buttons = q.QHBoxLayout()
        self.isolate_button = self._button(
            "Isolate selection", self.isolate, "AeroOutline"
        )
        buttons.addWidget(self.isolate_button)
        buttons.addWidget(self._button("Show all", self.show_all))
        layout.addLayout(buttons)
        from .airflow_panel import AirflowControls
        from .motion_panel import MotionControls

        self.engine_tabs = q.QTabWidget(body)
        self.engine_tabs.setObjectName("AeroEngineInspectionTabs")
        self.motion_controls = MotionControls(self, self.engine_tabs)
        self.airflow_controls = AirflowControls(self, self.engine_tabs)
        self.engine_tabs.addTab(self.motion_controls.widget, "Motion")
        self.engine_tabs.addTab(self.airflow_controls.widget, "Aerodynamics")
        self.engine_tabs.currentChanged.connect(
            lambda index: self.perform(self.airflow_controls.activated)
            if index == 1
            else None
        )
        layout.addWidget(self.engine_tabs)
        self.reference_box = q.QGroupBox("Reference dimensions", body)
        ref = q.QVBoxLayout(self.reference_box)
        form = q.QFormLayout()
        self.reference_fields = {}
        for key, label, low, high, suffix in (
            ("length_mm", "Length", 2000, 3000, " mm"),
            ("fan_diameter_mm", "Fan diameter", 1300, 1800, " mm"),
            ("shell_sweep_deg", "Casing coverage", 180, 360, "°"),
        ):
            field = q.QLineEdit(self.reference_box)
            field.setMinimumWidth(96)
            field.setAlignment(self.QtCore.Qt.AlignRight)
            field.setMaxLength(32)
            field.setPlaceholderText(f"{low:g}–{high:g}")
            field.setToolTip(f"Supported range: {low:g}–{high:g}{suffix}")
            field.setAccessibleName(label)
            field.setObjectName("AeroReference_" + key)
            field.textChanged.connect(self.reference_changed)
            form.addRow(label + " (" + suffix.strip() + ")", field)
            self.reference_fields[key] = field
        ref.addLayout(form)
        self.reference_discard_redo = q.QCheckBox(
            "Replace redo history", self.reference_box
        )
        self.reference_discard_redo.setToolTip(
            "A new dimension edit replaces undone model changes."
        )
        ref.addWidget(self.reference_discard_redo)
        self.reference_apply = self._button(
            "Apply dimensions", self.apply_reference, "AeroPrimary"
        )
        ref.addWidget(self.reference_apply)
        self.reference_note = self._label(
            "Internal geometry is schematic. "
            "Dimensions update together in one Undo step.",
            "AeroQuietText",
        )
        self.reference_note.setWordWrap(True)
        ref.addWidget(self.reference_note)
        layout.addWidget(self.reference_box)
        from .manual_panel import WingParameterForm

        self.wing_form = WingParameterForm(body, compact=True)
        layout.addWidget(self.wing_form.widget)
        self.edit_recipe_button = self._button(
            "Edit component dimensions…",
            lambda: self.command("Aero_EditRecipe"),
            "AeroPrimary",
        )
        layout.addWidget(self.edit_recipe_button)
        self.empty_info = self._label(
            "Open a model or create a wing to begin.", "AeroQuietText"
        )
        self.empty_info.setWordWrap(True)
        layout.addWidget(self.empty_info)
        layout.addStretch(1)
        outer.setWidget(body)
        self.inspector.setWidget(outer)

    def _observer(self):
        owner = self

        class Observer:
            def changed(self, *args):
                owner.schedule()

            slotCreatedDocument = changed
            slotDeletedDocument = changed
            slotActivateDocument = changed
            slotRelabelDocument = changed
            slotRecomputedDocument = changed

            def slotChangedObject(self, obj, prop):
                if prop in ("Shape", "Placement", "PhysicalParts", "ManifestJSON"):
                    owner.motion_controls.model_changed()
                    owner.airflow_controls.model_changed()
                owner.schedule()

            addSelection = changed
            removeSelection = changed
            setSelection = changed
            clearSelection = changed

        return Observer()

    def schedule(self, *args):
        if self.active and not self.timer.isActive():
            self.timer.start()

    def activate(self):
        import FreeCADGui as Gui
        from PySide import QtGui

        import FreeCAD as App

        if self.active:
            self.inspector.show()
            self.navigator.show()
            self.schedule()
            return
        self.original_state = self.window.saveState()
        self.original_css = self.window.styleSheet()
        self.original_palette = self.window.palette()
        from .workspace_appearance import background_preferences

        self.original_background = background_preferences()
        palette = QtGui.QPalette(self.original_palette)
        for role, color in (
            (QtGui.QPalette.Window, "#f8fafc"),
            (QtGui.QPalette.WindowText, "#202b3d"),
            (QtGui.QPalette.Base, "#ffffff"),
            (QtGui.QPalette.Text, "#202b3d"),
            (QtGui.QPalette.Button, "#f3f6fa"),
            (QtGui.QPalette.ButtonText, "#344258"),
            (QtGui.QPalette.Highlight, "#2469ee"),
            (QtGui.QPalette.HighlightedText, "#ffffff"),
        ):
            palette.setColor(role, QtGui.QColor(color))
        self.window.setPalette(palette)
        self.original_title = self.window.windowTitle()
        self.original_status_visible = self.window.statusBar().isVisible()
        self.window.statusBar().hide()
        self.hidden_mdi_tabs = []
        self.hidden_overlays = []
        self.original_menu_visible = self.window.menuBar().isVisible()
        self.original_native_menu = self.window.menuBar().isNativeMenuBar()
        self.native_visibility = []
        for widget in self.window.findChildren(
            self.QtWidgets.QToolBar
        ) + self.window.findChildren(self.QtWidgets.QDockWidget):
            if widget in (self.header, self.navigator, self.inspector):
                continue
            self.native_visibility.append((widget, widget.isVisible()))
            widget.hide()
        self.saved_shortcuts = []
        for action in self.window.findChildren(QtGui.QAction):
            if action.objectName() in (
                "Std_New",
                "Std_Open",
                "Std_Save",
                "Std_SaveAs",
                "Std_Undo",
                "Std_Redo",
            ):
                self.saved_shortcuts.append((action, action.shortcuts()))
                action.setShortcuts([])
        css = (
            Path(__file__).with_name("resources").joinpath("workspace.qss").read_text()
        )
        self.window.setStyleSheet(self.original_css + "\n" + css)
        if not self.original_native_menu:
            self.window.menuBar().hide()
        self.active = True
        self.header.show()
        self.navigator.show()
        self.inspector.show()
        self.window.resizeDocks(
            [self.navigator, self.inspector], [255, 315], self.QtCore.Qt.Horizontal
        )
        for shortcut in self.shortcuts:
            shortcut.setEnabled(True)
        App.addDocumentObserver(self.observer)
        Gui.Selection.addObserver(self.observer)
        self.refresh()
        self.QtCore.QTimer.singleShot(0, self._hide_late_chrome)

    def _hide_late_chrome(self):
        if self.active:
            # This host paints overlay proxies separately from their hidden
            # QDockWidgets. Constrain the registered containers while our own
            # navigator/inspector owns the workspace, restoring them on exit.
            for name in ("OverlayLeft", "OverlayRight", "OverlayTop", "OverlayBottom"):
                for suffix in ("", "Proxy"):
                    widget = self.window.findChild(
                        self.QtWidgets.QWidget, name + suffix
                    )
                    if widget is not None:
                        if not any(w is widget for w, *_ in self.hidden_overlays):
                            self.hidden_overlays.append(
                                (
                                    widget,
                                    widget.minimumSize(),
                                    widget.maximumSize(),
                                    widget.isVisible(),
                                )
                            )
                        widget.setMinimumSize(0, 0)
                        widget.setMaximumSize(0, 0)
                        widget.hide()
            for widget in self.window.findChildren(self.QtWidgets.QToolBar):
                if widget is not self.header:
                    widget.hide()
            for widget in self.window.findChildren(self.QtWidgets.QDockWidget):
                if not widget.objectName().startswith("Aero"):
                    if not any(w is widget for w, _ in self.native_visibility):
                        self.native_visibility.append((widget, widget.isVisible()))
                    widget.hide()
            for tabs in self.window.findChildren(self.QtWidgets.QTabBar):
                if tabs.objectName() in ("mdiAreaTabBar", "qt_mdi_area_tabbar"):
                    if not any(w is tabs for w, _ in self.hidden_mdi_tabs):
                        self.hidden_mdi_tabs.append((tabs, tabs.isVisible()))
                    tabs.hide()

    def deactivate(self):
        import FreeCADGui as Gui

        import FreeCAD as App

        if not self.active:
            return
        self.active = False
        self.timer.stop()
        self.airflow_controls.close()
        self.motion_controls.close()
        self._close_mechanism()
        self.exploded_view.clear()
        if self.popup_menu is not None:
            self.popup_menu.close()
        if self.palette_dialog is not None:
            self.palette_dialog.reject()
        if self.recovery_dialog is not None:
            self.recovery_dialog.reject()
        for widget in self.window.findChildren(self.QtWidgets.QDockWidget):
            if widget.objectName().startswith("Aero"):
                widget.hide()
        App.removeDocumentObserver(self.observer)
        Gui.Selection.removeObserver(self.observer)
        from .workspace_appearance import restore_view

        for name in App.listDocuments():
            gui_doc = Gui.getDocument(name)
            if gui_doc is not None:
                restore_view(gui_doc.activeView(), self.original_background)
        for shortcut in self.shortcuts:
            shortcut.setEnabled(False)
        for action, values in self.saved_shortcuts:
            action.setShortcuts(values)
        for widget in (self.header, self.navigator, self.inspector):
            widget.hide()
        self.window.setStyleSheet(self.original_css)
        self.window.setPalette(self.original_palette)
        self.window.restoreState(self.original_state)
        for widget, visible in self.native_visibility:
            try:
                widget.setVisible(visible)
            except RuntimeError:
                pass
        self.window.menuBar().setVisible(self.original_menu_visible)
        self.window.statusBar().setVisible(self.original_status_visible)
        for tabs, visible in self.hidden_mdi_tabs:
            tabs.setVisible(visible)
        for widget, minimum, maximum, visible in self.hidden_overlays:
            widget.setMaximumSize(maximum)
            widget.setMinimumSize(minimum)
            widget.setVisible(visible)
        self.window.setWindowTitle(self.original_title)

    def _build_shortcuts(self):
        from PySide import QtGui

        for keys, callback in (
            ("Meta+K", self.command_palette),
            ("Ctrl+K", self.command_palette),
            (QtGui.QKeySequence.Save, lambda: self.save(False)),
            (QtGui.QKeySequence.SaveAs, lambda: self.save(True)),
            (QtGui.QKeySequence.Open, self.open),
            (QtGui.QKeySequence.Undo, lambda: self.history(False)),
            (QtGui.QKeySequence.Redo, lambda: self.history(True)),
        ):
            shortcut = QtGui.QShortcut(QtGui.QKeySequence(keys), self.window)
            shortcut.setContext(self.QtCore.Qt.WindowShortcut)
            shortcut.activated.connect(lambda cb=callback: self.perform(cb))
            shortcut.setEnabled(False)
            self.shortcuts.append(shortcut)

    def refresh(self):
        from .execution import _COMMANDS

        if not self.active:
            return
        if _COMMANDS.locked():
            self.schedule()
            return
        self._hide_late_chrome()
        import FreeCADGui as Gui

        import FreeCAD as App

        doc = App.ActiveDocument
        if doc is not None and Gui.activeDocument() is not None:
            from .workspace_appearance import light_view

            light_view(Gui.activeDocument().activeView())
        kind = document_kind(doc)
        if self.context_doc is not doc:
            self.exploded_view.clear()
            self.collapsed_components.clear()
            if kind == "mechanism":
                self.expanded.add("parts")
        self.context_doc = doc
        self.items = components(doc)
        try:
            self.exploded_view.sync(doc)
        except Exception as exc:
            self.exploded_view.clear()
            self.feedback(str(exc))
        self.explode_button.setEnabled(
            self.exploded_view.active
            or any(item.role == "engine" and item.visible for item in self.items)
        )
        explode_label = "Reassemble" if self.exploded_view.active else "Exploded view"
        self.explode_button.setText(explode_label)
        self.explode_button.setAccessibleName(explode_label)
        self.explode_button.setToolTip(
            "Return parts to their CAD positions"
            if self.exploded_view.active
            else "Separate visible engine parts for inspection"
        )
        label = doc.Label if doc else "Untitled workspace"
        modified = bool(doc and Gui.getDocument(doc.Name).Modified)
        self.document_button.setText(
            label[:32]
            + ("…" if len(label) > 32 else "")
            + "  ▾"
            + ("  •" if modified else "")
        )
        self.document_button.setToolTip(label)
        self.window.setWindowTitle("AeroWorkbench — " + label)
        root_count = sum(item.parent_name is None for item in self.items)
        part_count = len(self.items) - root_count
        roots = [item for item in self.items if item.parent_name is None]
        assembly_roots = bool(roots) and all(item.role == "engine" for item in roots)
        root_label = (
            ("assembly" if root_count == 1 else "assemblies")
            if assembly_roots
            else ("component" if root_count == 1 else "components")
        )
        self.model_info.setText(
            f"{root_count} {root_label}"
            + (f"  ·  {part_count} parts" if part_count else "")
            + "  ·  mm"
            if doc
            else "Design your next idea"
        )
        selected = Gui.Selection.getSelection()
        selected = [o for o in selected if doc is not None and o.Document is doc]
        try:
            self.motion_controls.sync(doc, selected)
            self.engine_tabs.setVisible(self.motion_controls.motion.available(doc))
            self.airflow_controls.sync(doc, selected)
            from .electrical_panel import ensure_panel

            ensure_panel(self, doc)
            from .institute_panel import ensure_panel as ensure_institute_panel

            ensure_institute_panel(self, doc)
            self._sync_mechanism(doc)
        except Exception as exc:
            self.motion_controls.close()
            self.airflow_controls.close()
            self.feedback(str(exc))
        key = (
            id(doc) if doc else None,
            self.items,
            tuple(o.Name for o in selected),
            self.filter.text(),
        )
        if key != self.navigation_key:
            self.navigation_key = key
            self.rebuild_navigation()
        self.selection_title.setText(
            selected[0].Label
            if len(selected) == 1
            else (f"{len(selected)} selected" if selected else "Model overview")
        )
        owner = engine_owner(doc, selected[0]) if len(selected) == 1 else None
        self.selection_info.setText(
            "Part of " + owner.Label
            if owner is not None and owner is not selected[0]
            else "Component dimensions"
            if selected
            else "Select a component in the model or viewport."
        )
        dims = selection_dimensions(selected)
        for field, value in zip(self.metric_values, dims or (None, None, None)):
            field.setText("—" if value is None else f"{value:,.1f}")
        self.isolate_button.setEnabled(bool(selected))
        self.reference_box.setVisible(kind == "reference")
        self.section_button.setVisible(kind == "reference")
        self.render_button.setVisible(kind == "project")
        self.export_button.setEnabled(kind in ("project", "reference"))
        self.export_button.setText("Export STEP" if kind == "reference" else "Export")
        self.undo_button.setEnabled(bool(doc and doc.UndoCount))
        self.redo_button.setEnabled(bool(doc and doc.RedoCount))
        self.reference_discard_redo.setVisible(
            kind == "reference" and bool(doc.RedoCount)
        )
        if not doc or not doc.RedoCount:
            self.reference_discard_redo.setChecked(False)
        self.empty_info.setVisible(kind in ("empty", "native"))
        wing = len(selected) == 1 and hasattr(selected[0], "WingParametersJSON")
        # Stable proxy identity is checked by the existing edit-session loader.
        if (
            len(selected) == 1
            and hasattr(selected[0], "TotalSpan")
            and kind == "project"
        ):
            wing = True
        self.wing_form.widget.setVisible(bool(wing))
        self.edit_recipe_button.setVisible(
            kind == "project"
            and len(selected) == 1
            and hasattr(selected[0], "RecipeJSON")
        )
        if wing:
            self.wing_form.refresh_context()
        if kind == "reference" and (
            doc is not self.reference_doc or not self.reference_dirty
        ):
            self.load_reference(doc)
        elif kind != "reference":
            self.reference_doc = None
            self.reference_values = None

    def _close_mechanism(self):
        if self.mechanism_controls is not None:
            controls = self.mechanism_controls
            self.mechanism_controls = None
            controls.close()
            self.mechanism_layout.removeWidget(controls)
            controls.deleteLater()
        self.mechanism_host.hide()

    def _sync_mechanism(self, doc):
        from .gearbox_motion import available as gearbox_available

        gearbox = gearbox_available(doc)
        available = document_kind(doc) == "mechanism" or gearbox
        current = self.mechanism_controls
        if current is not None and (current.view.doc is not doc or current.closed):
            self._close_mechanism()
        if not available:
            self._close_mechanism()
            return
        if self.mechanism_controls is None:
            if gearbox:
                from .gearbox_motion import create_controls
            else:
                from .coursework_motion import create_controls

            self.mechanism_controls = create_controls(doc, self.mechanism_host, self)
            self.mechanism_layout.addWidget(self.mechanism_controls)
        controls = self.mechanism_controls
        self.mechanism_host.show()
        controls.show()
        self.animate_button.setEnabled(True)
        self.animate_button.setText("Pause" if controls.playing else "Animate")
        self.animate_button.setAccessibleName(
            "Pause animation" if controls.playing else "Animate mechanism"
        )
        label = "Reassemble" if controls.view.exploded else "Exploded view"
        self.explode_button.setEnabled(True)
        self.explode_button.setText(label)
        self.explode_button.setAccessibleName(label)
        self.explode_button.setToolTip("Separate mechanism parts for inspection")

    def rebuild_navigation(self, *args):
        import FreeCADGui as Gui

        q = self.QtWidgets
        body = q.QWidget()
        body.setObjectName("AeroComponentList")
        layout = q.QVBoxLayout(body)
        layout.setContentsMargins(0, 9, 0, 0)
        layout.setSpacing(2)
        selected = {o.Name for o in Gui.Selection.getSelection()}
        branches = component_branches(self.items, self.filter.text())
        child_groups = {root.name: groups for root, groups in branches}
        groups = grouped_components(tuple(root for root, _ in branches))
        if not groups:
            label = self._label(
                "No matching components"
                if self.items
                else "Your components will appear here.",
                "AeroQuietText",
            )
            label.setWordWrap(True)
            layout.addWidget(label)
        for role, title, items in groups:
            opened = (
                role in self.expanded or bool(self.filter.text()) or len(items) <= 2
            )
            title_button = self._button(
                ("⌄  " if opened else "›  ")
                + title.replace("&", "&&")
                + f"   {len(items)}",
                lambda r=role: self.expand(r),
                "AeroGroup",
            )
            title_button.setAccessibleName(f"{title}, {len(items)} components")
            layout.addWidget(title_button)
            if opened:
                limit = 100
                for item in items[:limit]:
                    nested = child_groups[item.name]
                    count = sum(p.parent_name == item.name for p in self.items)
                    self._component_row(layout, item, selected, 12, count)
                    if nested and (
                        item.name not in self.collapsed_components or self.filter.text()
                    ):
                        for child_role, child_title, parts in nested:
                            key = item.name + "/" + child_role
                            show_parts = key in self.expanded or bool(
                                self.filter.text()
                            )
                            group_row = q.QHBoxLayout()
                            group_row.setContentsMargins(32, 0, 0, 0)
                            group_row.addWidget(
                                self._button(
                                    ("⌄  " if show_parts else "›  ")
                                    + child_title.replace("&", "&&")
                                    + f"   {len(parts)}",
                                    lambda k=key: self.expand(k),
                                    "AeroGroup",
                                )
                            )
                            layout.addLayout(group_row)
                            if show_parts:
                                for part in parts[:limit]:
                                    self._component_row(layout, part, selected, 48)
                if len(items) > limit:
                    layout.addWidget(
                        self._label(
                            f"{len(items) - limit} more · search to find",
                            "AeroQuietText",
                        )
                    )
        layout.addStretch(1)
        old = self.component_scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.component_scroll.setWidget(body)

    def _component_row(self, layout, item, selected, indent, child_count=0):
        q = self.QtWidgets
        row = q.QHBoxLayout()
        row.setContentsMargins(indent, 0, 0, 0)
        if child_count:
            opened = item.name not in self.collapsed_components or self.filter.text()
            toggle = self._button(
                "⌄" if opened else "›",
                lambda n=item.name: self.toggle_component(n),
                "AeroDisclosure",
            )
            toggle.setFixedWidth(20)
            toggle.setAccessibleName(
                ("Collapse " if opened else "Expand ")
                + item.label
                + f", {child_count} parts"
            )
            row.addWidget(toggle)
        check = q.QCheckBox()
        check.setAccessibleName("Show " + item.label)
        check.setChecked(item.visible)
        check.toggled.connect(
            lambda visible, n=item.name, d=self.context_doc: self.perform(
                lambda: self.visibility(n, visible, expected_doc=d)
            )
        )
        row.addWidget(check)
        button = self._button(
            item.label,
            lambda n=item.name, d=self.context_doc: self.select(n, expected_doc=d),
            "AeroComponent",
            elide=True,
        )
        button.setProperty("chosen", item.name in selected)
        button.setSizePolicy(q.QSizePolicy.Ignored, q.QSizePolicy.Preferred)
        button.setToolTip(item.label)
        row.addWidget(button, 1)
        if child_count:
            row.addWidget(self._label(str(child_count), "AeroQuietText"))
        layout.addLayout(row)

    def toggle_component(self, name):
        if name in self.collapsed_components:
            self.collapsed_components.remove(name)
        else:
            self.collapsed_components.add(name)
        self.rebuild_navigation()

    def expand(self, role):
        if role in self.expanded:
            self.expanded.remove(role)
        else:
            self.expanded.add(role)
        self.rebuild_navigation()

    def toggle_exploded(self):
        import FreeCAD as App

        from .execution import native_command

        doc = App.ActiveDocument
        if doc is None:
            return
        if self.mechanism_controls is not None:
            self.mechanism_controls.toggle_exploded()
            self.refresh()
            return
        self.airflow_controls.hide_overlay()
        self.motion_controls.reset()
        with native_command():
            if self.exploded_view.active:
                self.exploded_view.clear()
                self.feedback("Assembled view")
            else:
                self.exploded_view.enable(doc)
                self.feedback("Exploded view · use Reassemble to return")
        self.refresh()
        self.fit()

        def finish_frame():
            if self.active and App.ActiveDocument is doc:
                self.fit()

        self.QtCore.QTimer.singleShot(100, finish_frame)

    def animate_engine(self):
        if self.mechanism_controls is not None:
            self.mechanism_controls.toggle()
            return
        self.engine_tabs.setCurrentIndex(0)
        self.motion_controls.toggle()

    def select(self, name, *, expected_doc=None):
        import FreeCADGui as Gui

        import FreeCAD as App

        doc = App.ActiveDocument
        if doc is None or (expected_doc is not None and doc is not expected_doc):
            raise ValueError("The active model changed. Select a component again.")
        obj = doc.getObject(name)
        if obj is None:
            return
        from .execution import native_command

        with native_command():
            prepare_part_selection(doc, obj)
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(obj)
        if hasattr(obj, "TotalSpan"):
            self.wing_form.load()
        self.refresh()

    def visibility(self, name, visible, *, expected_doc=None):
        import FreeCAD as App

        from .execution import native_command

        with native_command():
            if expected_doc is not None and App.ActiveDocument is not expected_doc:
                raise ValueError("The active model changed. Select a component again.")
            obj = App.ActiveDocument.getObject(name) if App.ActiveDocument else None
            if obj is not None and obj.ViewObject is not None:
                set_component_visibility(App.ActiveDocument, obj, visible)

    def isolate(self):
        import FreeCADGui as Gui

        import FreeCAD as App

        from .execution import native_command

        with native_command():
            doc = App.ActiveDocument
            selected = {
                o.Name for o in Gui.Selection.getSelection() if o.Document is doc
            }
            if not selected:
                raise ValueError("Select a component to isolate")
            isolate_components(doc, selected)

    def show_all(self):
        import FreeCAD as App

        from .execution import native_command

        with native_command():
            doc = App.ActiveDocument
            for item in components(doc):
                if item.parent_name is None:
                    set_component_visibility(doc, doc.getObject(item.name), True)

    def load_reference(self, doc):
        values = read_dimensions(doc)
        self.reference_doc, self.reference_values = doc, values
        for name, field in self.reference_fields.items():
            field.blockSignals(True)
            field.setText(format(getattr(values, name), ".10g"))
            field.blockSignals(False)
        self.reference_dirty = False
        self.reference_apply.setEnabled(False)

    def reference_changed(self, *args):
        self.reference_dirty = True
        self.reference_apply.setEnabled(True)

    def apply_reference(self):
        labels = {
            "length_mm": "Length",
            "fan_diameter_mm": "Fan diameter",
            "shell_sweep_deg": "Casing coverage",
        }
        values = {}
        for name, field in self.reference_fields.items():
            try:
                values[name] = float(field.text())
            except ValueError:
                raise ValueError(labels[name] + ": enter a number") from None
        try:
            updated = ReferenceDimensions(**values)
        except ValueError as error:
            message = str(error)
            for key, label in labels.items():
                message = message.replace(key, label)
            raise ValueError(message) from None
        edit_reference(
            self.reference_doc,
            self.reference_values,
            updated,
            discard_redo=self.reference_discard_redo.isChecked(),
        )
        self.load_reference(self.reference_doc)
        self.feedback("Dimensions updated · one Undo step")

    def toggle_section(self):
        import FreeCAD as App

        doc = App.ActiveDocument
        before = read_dimensions(doc)
        after = ReferenceDimensions(
            before.length_mm,
            before.fan_diameter_mm,
            360 if before.shell_sweep_deg < 360 else 270,
        )
        edit_reference(
            doc, before, after, discard_redo=self.reference_discard_redo.isChecked()
        )
        self.load_reference(doc)
        self.feedback(
            "Closed casing" if after.shell_sweep_deg == 360 else "Cutaway view"
        )

    def command(self, name):
        import FreeCADGui as Gui

        Gui.runCommand(name)

    def fit(self):
        import FreeCADGui as Gui

        if Gui.activeDocument():
            Gui.activeDocument().activeView().fitAll()

    def view(self, name):
        import FreeCADGui as Gui

        import FreeCAD as App

        if Gui.activeDocument():
            view = Gui.activeDocument().activeView()
            getattr(view, name)()
            if (
                name == "viewAxonometric"
                and document_kind(App.ActiveDocument) == "reference"
            ):
                # Look toward the fan from the inlet end of the engine's X axis.
                rotation = App.Rotation(App.Vector(0, 0, 1), 180)
                view.setCameraOrientation(
                    rotation.multiply(view.getCameraOrientation())
                )
            self.fit()

    def history(self, redo):
        import FreeCAD as App

        focus = self.window.focusWidget()
        if isinstance(
            focus,
            (
                self.QtWidgets.QLineEdit,
                self.QtWidgets.QTextEdit,
                self.QtWidgets.QPlainTextEdit,
            ),
        ):
            (focus.redo if redo else focus.undo)()
            return
        doc = App.ActiveDocument
        if doc is None:
            return
        if document_kind(doc) == "reference":
            reference_history(doc, redo)
            self.reference_dirty = False
        elif document_kind(doc) == "project":
            self.command("Aero_Redo" if redo else "Aero_Undo")
            import FreeCADGui as Gui

            selected = Gui.Selection.getSelection()
            if len(selected) == 1 and hasattr(selected[0], "TotalSpan"):
                self.wing_form.load()
        else:
            self.command("Std_Redo" if redo else "Std_Undo")

    def open(self):
        path, _ = self.QtWidgets.QFileDialog.getOpenFileName(
            self.window, "Open model", "", "FreeCAD model (*.FCStd)"
        )
        if path:
            open_document(path)
            self.view("viewAxonometric")
            self.feedback("Model opened")

    def save(self, save_as=False):
        import FreeCAD as App

        doc = App.ActiveDocument
        if doc is None:
            return
        path = doc.FileName
        if save_as or not path:
            path, _ = self.QtWidgets.QFileDialog.getSaveFileName(
                self.window,
                "Save model",
                path or "model.FCStd",
                "FreeCAD model (*.FCStd)",
            )
        if path:
            if not path.lower().endswith(".fcstd"):
                path += ".FCStd"
            save_document(doc, path)
            self.feedback("Saved " + Path(path).name)

    def create_menu(self):
        self._menu(
            (
                ("Empty project", lambda: self.command("Aero_NewProject")),
                ("Wing", lambda: self.command("Aero_CreateWing")),
                ("A320 engine schematic", lambda: self.command("Aero_CreateCFM56")),
                ("Plate", lambda: self.command("Aero_CreatePlate")),
                ("Fuselage section", lambda: self.command("Aero_CreateFuselage")),
                ("Revolved sleeve", lambda: self.command("Aero_CreateSleeve")),
            ),
            self.create_button,
        )

    def file_menu(self):
        self._menu(
            (
                ("New project", lambda: self.command("Aero_NewProject")),
                ("Open…", self.open),
                ("Save", lambda: self.save(False)),
                ("Save as…", lambda: self.save(True)),
                ("Recovery…", self.recovery),
                ("Advanced tools", self.advanced_menu),
            ),
            self.file_button,
        )

    def _menu(self, items, anchor):
        if self.popup_menu is not None:
            self.popup_menu.close()
        menu = self.QtWidgets.QMenu(self.window)
        self.popup_menu = menu
        for title, callback in items:
            action = menu.addAction(title)
            action.triggered.connect(
                lambda checked=False, cb=callback: self.perform(cb)
            )

        def cleanup():
            if self.popup_menu is menu:
                self.popup_menu = None
            menu.deleteLater()

        menu.aboutToHide.connect(cleanup)
        # AX button activation need not move the mouse. Anchor to the actual
        # control and keep the event loop available for the next UI action.
        menu.popup(anchor.mapToGlobal(self.QtCore.QPoint(0, anchor.height())))

    def document_menu(self):
        import FreeCAD as App

        self._menu(
            tuple(
                (doc.Label, lambda n=name: App.setActiveDocument(n))
                for name, doc in App.listDocuments().items()
            )
            + (("Open model…", self.open),),
            self.document_button,
        )

    def advanced_menu(self):
        self._menu(
            (
                ("Print preparation…", lambda: self.command("Aero_PreparePrint")),
                ("Aircraft assemblies…", lambda: self.command("Aero_ShowAssembly")),
                (
                    "Static engine prototype…",
                    lambda: self.command("Aero_ShowEngineDisplay"),
                ),
                ("Aerodynamic results…", lambda: self.command("Aero_ShowResults")),
                ("CFD quality…", lambda: self.command("Aero_ShowCFDQuality")),
                ("Recovery and diagnostics…", self.recovery),
                ("Standard FreeCAD workspace", self.standard_workspace),
            ),
            self.advanced_button,
        )

    def standard_workspace(self):
        import FreeCADGui as Gui

        Gui.activateWorkbench("PartWorkbench")

    def assistant(self):
        from .assistant_panel import show_assistant

        dock = show_assistant()
        self.window.tabifyDockWidget(self.inspector, dock)
        dock.raise_()

    def terminal(self):
        from .terminal_panel import show_terminal

        dock = show_terminal()
        dock.show()

    def recovery(self):
        from .runtime_panel import RuntimeControls

        if self.recovery_dialog is None:
            dialog = self.QtWidgets.QDialog(self.window)
            dialog.setWindowTitle("Recovery & diagnostics")
            layout = self.QtWidgets.QVBoxLayout(dialog)
            self.runtime_controls = RuntimeControls(dialog)
            layout.addWidget(self.runtime_controls.widget)
            dialog.finished.connect(lambda: self.runtime_controls.deactivate())
            self.recovery_dialog = dialog
        self.runtime_controls.activate()
        self.recovery_dialog.show()
        self.recovery_dialog.raise_()

    def export(self):
        import FreeCAD as App

        if document_kind(App.ActiveDocument) == "reference":
            from .workspace_export import export_reference_dialog

            export_reference_dialog(self.window, self.feedback)
        else:
            self.command("Aero_ExportPart")

    def command_palette(self):
        if self.palette_dialog is not None:
            self.palette_dialog.raise_()
            return
        q = self.QtWidgets
        dialog = q.QDialog(self.window)
        dialog.setWindowTitle("Search commands")
        dialog.resize(550, 440)
        layout = q.QVBoxLayout(dialog)
        search = q.QLineEdit(dialog)
        search.setPlaceholderText("Search commands…")
        search.setAccessibleName("Search workspace commands")
        layout.addWidget(search)
        area = q.QScrollArea(dialog)
        area.setWidgetResizable(True)
        body = q.QWidget(area)
        rows = q.QVBoxLayout(body)
        actions = (
            ("Open model", self.open),
            ("Save model", lambda: self.save(False)),
            ("Save model as", lambda: self.save(True)),
            ("Create wing", lambda: self.command("Aero_CreateWing")),
            ("Create plate", lambda: self.command("Aero_CreatePlate")),
            ("Create fuselage", lambda: self.command("Aero_CreateFuselage")),
            ("Create sleeve", lambda: self.command("Aero_CreateSleeve")),
            ("Fit model", self.fit),
            ("Isometric view", lambda: self.view("viewAxonometric")),
            ("Section / close reference casing", self.toggle_section),
            ("Export model", self.export),
            ("Assistant", self.assistant),
            ("Terminal", self.terminal),
            ("Recovery", self.recovery),
            ("Advanced tools", self.advanced_menu),
            ("Standard FreeCAD workspace", self.standard_workspace),
        )
        buttons = []

        def run(callback):
            dialog.accept()
            self.perform(callback)

        for title, callback in actions:
            button = q.QPushButton(title, body)
            button.setObjectName("AeroComponent")
            button.clicked.connect(lambda checked=False, cb=callback: run(cb))
            rows.addWidget(button)
            buttons.append((title.casefold(), button, callback))
        rows.addStretch(1)
        area.setWidget(body)
        layout.addWidget(area)

        def filter_actions(text):
            for title, button, _ in buttons:
                button.setVisible(text.casefold().strip() in title)

        def first():
            for _, button, callback in buttons:
                if button.isVisible():
                    run(callback)
                    return

        search.textChanged.connect(filter_actions)
        search.returnPressed.connect(first)
        dialog.finished.connect(lambda result: setattr(self, "palette_dialog", None))
        dialog.finished.connect(dialog.deleteLater)
        self.palette_dialog = dialog
        dialog.show()
        search.setFocus()
