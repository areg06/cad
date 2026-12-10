"""Docked async assistant; native state is captured only on the GUI thread."""

import json
import queue
import shutil
import tempfile
import time
from collections import deque
from pathlib import Path

from aeroworkbench.adapters.codex.approvals import approval_response
from aeroworkbench.adapters.codex.assistant import AssistantWorker
from aeroworkbench.adapters.codex.protocol import redact
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.domain.validation import new_id

from .host import ensure_main_thread
from .service import create_dispatcher

PANEL_ID = "AeroWorkbenchAssistantPanel"
ROOT = Path(__file__).resolve().parents[4]
_panel = None


def native_result(value):
    if isinstance(value, dict):
        if {"command", "status", "data", "error"} <= set(value):
            return value
        for key in ("structuredContent", "structured_content", "content", "text"):
            if key in value:
                found = native_result(value[key])
                if found is not None:
                    return found
    elif isinstance(value, list):
        for part in value:
            found = native_result(part)
            if found is not None:
                return found
    elif isinstance(value, str) and value.lstrip().startswith("{"):
        try:
            return native_result(json.loads(value))
        except ValueError:
            pass
    return None


class AssistantPanel:
    def __init__(self, window, *, approve_fixture=False):
        from PySide import QtCore, QtGui, QtWidgets

        self.QtCore, self.QtGui, self.QtWidgets = QtCore, QtGui, QtWidgets
        owner = self

        class AssistantDock(QtWidgets.QDockWidget):
            def closeEvent(self, event):
                owner.shutdown()
                super().closeEvent(event)

        self.dock = AssistantDock("Codex assistant", window)
        self.dock.setObjectName(PANEL_ID)
        self.dock.setAccessibleName("Codex assistant")
        body = QtWidgets.QWidget(self.dock)
        layout = QtWidgets.QVBoxLayout(body)
        self.context = QtWidgets.QLabel("Active document: none", body)
        self.context.setObjectName("AeroAssistantContext")
        self.context.setAccessibleName("Active assistant document and revision")
        self.context.setTextFormat(QtCore.Qt.PlainText)
        self.context.setWordWrap(True)
        layout.addWidget(self.context)
        row = QtWidgets.QHBoxLayout()
        self.model = QtWidgets.QComboBox(body)
        self.model.setObjectName("AeroAssistantModel")
        self.model.setAccessibleName("Assistant model")
        self.model.setMinimumContentsLength(12)
        row.addWidget(self.model, 1)
        self.connect_button = QtWidgets.QPushButton("Connect", body)
        self.connect_button.setObjectName("AeroAssistantConnect")
        self.connect_button.setAccessibleName("Connect Codex assistant")
        row.addWidget(self.connect_button)
        layout.addLayout(row)
        self.status = QtWidgets.QLabel("Disconnected", body)
        self.status.setObjectName("AeroAssistantStatus")
        self.status.setAccessibleName("Assistant status")
        self.status.setTextFormat(QtCore.Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.transcript = QtWidgets.QPlainTextEdit(body)
        self.transcript.setObjectName("AeroAssistantTranscript")
        self.transcript.setAccessibleName("Assistant conversation and tool results")
        self.transcript.setReadOnly(True)
        self.transcript.document().setMaximumBlockCount(1000)
        layout.addWidget(self.transcript, 1)
        self.approval = QtWidgets.QGroupBox("Permission requested", body)
        approval_layout = QtWidgets.QVBoxLayout(self.approval)
        self.approval_text = QtWidgets.QLabel(self.approval)
        self.approval_text.setTextFormat(QtCore.Qt.PlainText)
        self.approval_text.setWordWrap(True)
        self.approval_text.setAccessibleName("Requested operation and permissions")
        approval_layout.addWidget(self.approval_text)
        self.answer_widget = QtWidgets.QWidget(self.approval)
        self.answer_form = QtWidgets.QFormLayout(self.answer_widget)
        approval_layout.addWidget(self.answer_widget)
        self.answer_fields = {}
        self.elicitation_specs = ()
        approvals = QtWidgets.QHBoxLayout()
        self.allow = QtWidgets.QPushButton("Allow once", self.approval)
        self.allow.setAccessibleName("Allow requested operation once")
        self.deny = QtWidgets.QPushButton("Decline", self.approval)
        self.deny.setAccessibleName("Decline requested operation")
        approvals.addWidget(self.allow)
        approvals.addWidget(self.deny)
        approval_layout.addLayout(approvals)
        layout.addWidget(self.approval)
        self.approval.hide()
        self.prompt = QtWidgets.QPlainTextEdit(body)
        self.prompt.setObjectName("AeroAssistantPrompt")
        self.prompt.setAccessibleName("Message to Codex")
        self.prompt.setPlaceholderText("Ask about this project…  Ctrl+Enter to send")
        self.prompt.setMaximumHeight(110)
        layout.addWidget(self.prompt)
        buttons = QtWidgets.QHBoxLayout()
        self.send_button = QtWidgets.QPushButton("Send", body)
        self.send_button.setObjectName("AeroAssistantSend")
        self.send_button.setAccessibleName("Send message to Codex")
        self.stop_button = QtWidgets.QPushButton("Stop", body)
        self.stop_button.setObjectName("AeroAssistantStop")
        self.stop_button.setAccessibleName("Stop current Codex turn")
        buttons.addWidget(self.send_button)
        buttons.addWidget(self.stop_button)
        layout.addLayout(buttons)
        self.dock.setWidget(body)
        window.addDockWidget(QtCore.Qt.RightDockWidgetArea, self.dock)
        # Two tall vertical docks can force the window below the Mac's screen.
        # Share the existing right-hand area using the host's native dock tabs.
        from .panel import PANEL_ID as PROJECT_PANEL_ID

        project_dock = window.findChild(QtWidgets.QDockWidget, PROJECT_PANEL_ID)
        if project_dock is not None:
            window.tabifyDockWidget(project_dock, self.dock)
        self.worker = None
        self.approve_fixture = approve_fixture
        self.workspace = None
        self.connected = False
        self.running = False
        self.turn_id = self.thread_id = None
        self.active_client_id = None
        self.active_model = ""
        self.last_sequence = 0
        self.stop_requested = False
        self.interrupt_pending = False
        self.interrupt_at = 0
        self.pending_approvals = deque(maxlen=4)
        self.live_tools = deque(maxlen=32)
        self.last_outcome = None
        self.reconnect_requested = False
        self.item_previews = {}
        self.events_seen = 0
        self.ui_ticks = 0
        self.timer = QtCore.QTimer(self.dock)
        self.timer.setObjectName("AeroWorkbenchAssistantTimer")
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.connect_button.clicked.connect(self.connect)
        self.send_button.clicked.connect(self.send)
        self.stop_button.clicked.connect(self.stop)
        self.model.currentTextChanged.connect(self.model_changed)
        self.allow.clicked.connect(lambda: self.respond(True))
        self.deny.clicked.connect(lambda: self.respond(False))
        self.shortcuts = []
        for key, callback in (("Ctrl+Return", self.send), ("Escape", self.stop)):
            shortcut = QtGui.QShortcut(QtGui.QKeySequence(key), body)
            shortcut.setContext(QtCore.Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(callback)
            self.shortcuts.append(shortcut)
        order = [
            self.model,
            self.connect_button,
            self.transcript,
            self.allow,
            self.deny,
            self.prompt,
            self.send_button,
            self.stop_button,
        ]
        for first, second in zip(order, order[1:]):
            QtWidgets.QWidget.setTabOrder(first, second)
        self._controls()
        self.refresh_context()

    def append(self, text):
        cursor = self.transcript.textCursor()
        cursor.movePosition(self.QtGui.QTextCursor.End)
        cursor.insertText(str(redact(text)))
        # A single streamed paragraph must also be bounded; block count alone
        # does not cap a long unbroken assistant response.
        excess = self.transcript.document().characterCount() - 65536
        if excess > 0:
            trim = self.QtGui.QTextCursor(self.transcript.document())
            trim.setPosition(0)
            trim.setPosition(excess, self.QtGui.QTextCursor.KeepAnchor)
            trim.removeSelectedText()
        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    def _controls(self):
        import FreeCAD as App

        doc = App.ActiveDocument
        supported = doc is not None and doc.getObject("AeroProject") is not None
        closing = self.worker is not None and self.worker.closing.is_set()
        self.send_button.setEnabled(
            supported and self.connected and not self.running and not closing
        )
        self.prompt.setPlaceholderText(
            "Ask about this project…  Ctrl+Enter to send"
            if supported
            else "Assistant tools are available for AeroWorkbench projects."
        )
        self.stop_button.setEnabled(self.running)
        self.model.setEnabled(self.connected and not self.running)
        self.connect_button.setEnabled(not self.running and not closing)
        self.connect_button.setText("Reconnect" if self.worker else "Connect")

    def controller(self):
        from . import bridge

        return bridge._controller

    def snapshot(self):
        import FreeCADGui as Gui

        import FreeCAD as App

        controller = self.controller()
        if controller is None:
            raise ValueError("Connect the assistant first")
        controller.context.sync()
        result = create_dispatcher().execute(GetProjectState())
        if result.status != "ok":
            raise ValueError(result.error.message)
        doc = App.ActiveDocument
        selected = [
            str(obj.StableId)
            for obj in Gui.Selection.getSelection()
            if obj.Document is doc and getattr(obj, "StableId", None)
        ]
        return {
            "document_label": doc.Label,
            "document_name": doc.Name,
            "document_session_id": controller.context.session_id,
            "project_id": result.data.project_id,
            "revision": {
                "id": result.data.revision.id,
                "number": result.data.revision.number,
            },
            "selected_object_ids": selected,
            "units": {"length": "mm", "angle": "deg"},
        }

    def refresh_context(self):
        import FreeCAD as App

        from .host import document_summary

        doc = App.ActiveDocument
        info = document_summary(doc)
        self.context.setText(
            f"Active document: {doc.Label if doc else 'none'}\n"
            f"Revision: {info['revision']} · {info['status']}"
        )
        if doc is not None and doc.getObject("AeroProject") is None:
            self.context.setText(
                f"{doc.Label}\nUse the inspector to edit this native model. "
                "Assistant tools currently support AeroWorkbench projects."
            )
        self._controls()
        controller = self.controller()
        if controller is not None and controller.pumping:
            self.context.setText(
                f"Active document: {doc.Label if doc else 'none'}\nCAD command running…"
            )
            return
        if self.running and controller is not None:
            controller.context.sync()
            reason = controller.context.turn_context_error()
            if reason and not self.stop_requested:
                self.append(f"\nContext changed: {reason}\n")
                self.stop()

    def connect(self):
        if self.running:
            return
        try:
            from .bridge import start_bridge

            if self.worker is not None:
                self.reconnect_requested = True
                self.worker.close()
                self.status.setText("Reconnecting…")
                self.connected = False
                self._controls()
                return
            endpoint = start_bridge()
            executable = shutil.which("codex")
            if executable is None:
                candidate = Path.home() / ".local/bin/codex"
                if candidate.is_file():
                    executable = str(candidate)
            if executable is None:
                raise ValueError("Install supported Codex CLI0.169.0 and sign in first")
            self.workspace = Path(tempfile.mkdtemp(prefix="awb-assistant-", dir="/tmp"))
            self.worker = AssistantWorker(
                ROOT,
                endpoint,
                executable,
                self.workspace,
                approve_fixture=self.approve_fixture,
            )
            self.worker.submit("connect")
            self.connect_button.setEnabled(False)
            self.status.setText("Connecting to Codex…")
        except Exception as exc:
            self.error(str(exc))

    def send(self):
        if not self.connected or self.running:
            return
        try:
            text = self.prompt.toPlainText().strip()
            if not text or len(text.encode()) > 16000:
                raise ValueError("Enter1–16000 bytes of message text")
            context = self.snapshot()
            self.context.setToolTip(json.dumps(context, indent=2))
            self.active_model = self.model.currentText()
            self.active_client_id = new_id()
            self.controller().context.bind_turn(
                context["document_session_id"],
                context["revision"]["id"],
                client_id=self.active_client_id,
            )
            self.running = True
            self.turn_id = self.thread_id = None
            self.stop_requested = self.interrupt_pending = False
            self.last_outcome = None
            self.append(f"\nYou: {text}\nCodex: ")
            self.worker.submit(
                "turn",
                model=self.active_model,
                session_id=context["document_session_id"],
                client_id=self.active_client_id,
                text="Explicit active-document context (IDs, mm/deg):\n"
                + json.dumps(context)
                + "\nUser request:\n"
                + text,
            )
            self.prompt.clear()
            self.status.setText("Running…")
            self._controls()
        except Exception as exc:
            self.error(str(exc))

    def model_changed(self, text):
        if self.running and text != self.active_model:
            self.model.blockSignals(True)
            self.model.setCurrentText(self.active_model)
            self.model.blockSignals(False)
            self.append("\nModel change rejected while a turn is running.\n")

    def stop(self):
        if not self.running:
            return
        self.stop_requested = True
        self.status.setText("Stopping… native edits cancel at safe checkpoints")
        controller = self.controller()
        if controller is not None and controller.context.turn_scope is not None:
            controller.context.turn_scope.invalidate("Turn stopped; start a new turn")
        while self.pending_approvals:
            self.respond(False)
        self.try_interrupt()

    def try_interrupt(self):
        if (
            self.running
            and self.worker is not None
            and not self.worker.closing.is_set()
            and self.stop_requested
            and self.turn_id
            and not self.interrupt_pending
            and time.monotonic() >= self.interrupt_at
        ):
            self.worker.submit(
                "interrupt", thread_id=self.thread_id, turn_id=self.turn_id
            )
            self.interrupt_pending = True

    def error(self, message):
        self.status.setText("Error: " + str(redact(message))[:1000])
        self.append("\n" + self.status.text() + "\n")
        self.running = False
        self.connected = False
        self.last_outcome = "error"
        self.reconnect_requested = False
        controller = self.controller()
        if controller is not None and controller.context.turn_scope is not None:
            controller.context.turn_scope.invalidate("Assistant error; reconnect")
        if self.worker is not None:
            self.worker.close()
        self.pending_approvals.clear()
        self.approval.hide()
        self._controls()

    def handle_result(self, value):
        if self.worker is not None and self.worker.closing.is_set():
            return
        action = value["action"]
        if "error" in value:
            if action == "interrupt" and value.get("code") == -32600 and self.running:
                self.interrupt_pending = False
                self.interrupt_at = time.monotonic() + 0.3
                return
            self.error(value["error"])
            return
        result = value["result"]
        if action == "connect":
            if not result["data"]:
                raise ValueError("No available models; check supported Codex login")
            self.connected = True
            self.last_sequence = 0
            self.model.clear()
            for model in result["data"]:
                self.model.addItem(model["model"])
            if self.model.findText("gpt-6.1-sol") >= 0:
                self.model.setCurrentText("gpt-6.1-sol")
            self.status.setText("Idle · configured permissions retained")
        elif action == "turn":
            self.turn_id, self.thread_id = result["turn_id"], result["thread_id"]
        elif action == "interrupt":
            # Keep the Stop state until the completion notification arrives.
            self.interrupt_pending = True
        self._controls()

    def handle_event(self, event):
        if not isinstance(event, dict) or not isinstance(event.get("method"), str):
            raise ValueError("Malformed assistant event")
        self.events_seen += 1
        method, params = event["method"], event.get("params") or {}
        if not isinstance(params, dict):
            raise ValueError("Malformed assistant event parameters")
        expected_thread = self.thread_id or (
            self.worker.thread_id if self.worker is not None else None
        )
        if params.get("threadId") and params["threadId"] != expected_thread:
            if "id" in event and self.worker is not None:
                self.worker.submit(
                    "respond",
                    identifier=event["id"],
                    error={"code": -32600, "message": "Stale conversation request"},
                )
            return
        if method == "turn/started" and self.running:
            self.thread_id = params["threadId"]
            self.turn_id = params["turn"]["id"]
        if event.get("retention_truncated"):
            raise ValueError("Assistant event truncated; reconnect and refresh state")
        if "id" in event:
            if (
                params.get("threadId") != self.thread_id
                or params.get("turnId", self.turn_id) != self.turn_id
                or not self.running
                or self.stop_requested
            ):
                self.worker.submit(
                    "respond",
                    identifier=event["id"],
                    error={"code": -32600, "message": "Stale UI request"},
                )
                return
            if len(self.pending_approvals) >= 4:
                raise ValueError("Too many pending permission requests")
            supported = True
            if method == "item/tool/requestUserInput":
                questions = params.get("questions", [])
                supported = 1 <= len(questions) <= 8 and not any(
                    q.get("isSecret") for q in questions
                )
            else:
                try:
                    approval_response(method, params, False)
                except ValueError:
                    supported = False
            if not supported:
                self.worker.submit(
                    "respond",
                    identifier=event["id"],
                    error={
                        "code": -32601,
                        "message": "Unsupported interactive request",
                    },
                )
                self.append("\nAn unsupported interactive request was declined.\n")
                return
            self.pending_approvals.append(event)
            self.show_approval()
        elif method == "item/agentMessage/delta":
            self.append(params.get("delta", ""))
        elif method == "item/started":
            item = params.get("item", {})
            if item.get("type") == "mcpToolCall":
                self.append("\nTool: " + item.get("tool", "CAD") + "…\n")
            elif item.get("type") == "fileChange":
                if len(self.item_previews) >= 16:
                    self.item_previews.clear()
                self.item_previews[item["id"]] = str(
                    redact(json.dumps(item.get("changes", []), indent=2))
                )[:4001]
        elif method == "item/completed":
            item = params.get("item", {})
            if item.get("type") == "mcpToolCall":
                frame = native_result(item.get("result"))
                if frame is not None:
                    self.live_tools.append(frame)
                    if frame.get("transaction_id"):
                        self.append(
                            f"\nTransaction: {frame['transaction_id']}\n"
                            f"{frame.get('summary', '')}\n"
                        )
                    elif frame.get("summary") not in (None, "", "completed"):
                        self.append("\n" + frame["summary"] + "\n")
                    if frame["status"] == "ok":
                        data = frame["data"] or {}
                        dimensions = data.get("dimensions")
                        suffix = (
                            (" · " + " × ".join(f"{v:.6g}" for v in dimensions) + " mm")
                            if dimensions
                            else ""
                        )
                        self.append(f"\n{frame['command']}: OK{suffix}\n")
                    else:
                        self.append(f"\n{frame['command']}: {frame['error']['code']}\n")
        elif method == "turn/completed":
            turn = params.get("turn", {})
            if turn.get("id") == self.turn_id:
                self.running = False
                self.stop_requested = self.interrupt_pending = False
                self.last_outcome = turn["status"]
                self.status.setText("Idle · " + turn["status"])
                self.pending_approvals.clear()
                self.item_previews.clear()
                self.approval.hide()
                controller = self.controller()
                if controller and controller.context.turn_scope:
                    controller.context.turn_scope.invalidate("Turn ended")
                self._controls()
        elif method == "serverRequest/resolved":
            identifier = params.get("requestId")
            self.pending_approvals = deque(
                (e for e in self.pending_approvals if e["id"] != identifier), maxlen=4
            )
            self.show_approval()
        elif method in ("transport/disconnected", "error"):
            if (
                method == "transport/disconnected"
                and self.worker is not None
                and self.worker.closing.is_set()
            ):
                return
            message = params.get("message") or params.get("error", {}).get("message")
            if method == "error" and params.get("willRetry"):
                self.append(
                    "\nCodex is retrying: " + str(redact(message))[:1000] + "\n"
                )
            else:
                self.error(message or "Codex disconnected")

    def show_approval(self):
        self.approval.setVisible(bool(self.pending_approvals))
        if not self.pending_approvals:
            return
        event = self.pending_approvals[0]
        params = event["params"]
        while self.answer_form.rowCount():
            self.answer_form.removeRow(0)
        self.answer_fields = {}
        self.elicitation_specs = ()
        self.answer_widget.setVisible(
            event["method"]
            in ("item/tool/requestUserInput", "mcpServer/elicitation/request")
        )
        if event["method"] == "mcpServer/elicitation/request":
            from aeroworkbench.adapters.codex.elicitation import form_fields

            self.approval_text.setText(
                str(
                    redact(
                        str(params.get("serverName", "CAD tool"))
                        + "\n"
                        + str(params.get("message", ""))
                    )
                )[:4000]
            )
            self.allow.setText("Allow once")
            try:
                self.elicitation_specs = form_fields(params)
                for spec in self.elicitation_specs:
                    if spec.choices or spec.kind == "boolean":
                        field = self.QtWidgets.QComboBox(self.answer_widget)
                        field.addItem("Choose…", None)
                        for value, title in spec.choices or (
                            (True, "Yes"),
                            (False, "No"),
                        ):
                            field.addItem(title, value)
                    else:
                        field = self.QtWidgets.QLineEdit(self.answer_widget)
                        field.setMaxLength(
                            spec.max_length if spec.kind == "string" else 64
                        )
                    field.setAccessibleName(spec.title)
                    field.setToolTip(spec.description)
                    label = self.QtWidgets.QLabel(
                        spec.title + (" *" if spec.required else ""), self.answer_widget
                    )
                    label.setWordWrap(True)
                    label.setTextFormat(self.QtCore.Qt.PlainText)
                    self.answer_form.addRow(label, field)
                    self.answer_fields[spec.name] = field
                self.allow.setEnabled(True)
                self.status.setText("Review and allow this request once, or decline")
            except (ValueError, TypeError) as exc:
                self.allow.setEnabled(False)
                self.status.setText(str(exc))
            return
        if event["method"] == "item/tool/requestUserInput":
            for question in params["questions"]:
                field = self.QtWidgets.QLineEdit(self.answer_widget)
                field.setMaxLength(1024)
                field.setAccessibleName(question["question"])
                choices = ", ".join(o["label"] for o in question.get("options") or [])
                label = question["question"] + (
                    "\nChoices: " + choices if choices else ""
                )
                label_widget = self.QtWidgets.QLabel(label, self.answer_widget)
                label_widget.setWordWrap(True)
                label_widget.setTextFormat(self.QtCore.Qt.PlainText)
                self.answer_form.addRow(label_widget, field)
                self.answer_fields[question["id"]] = field
            self.approval_text.setText(
                "Codex needs your answer. No response is automatic."
            )
            self.allow.setText("Submit answers")
            self.allow.setEnabled(True)
            self.status.setText("Waiting for your answer")
            return
        self.allow.setText("Allow once")
        preview = params.get("command") or params.get("reason") or event["method"]
        preview = str(preview)
        if params.get("cwd"):
            preview += "\nDirectory: " + str(params["cwd"])
        if params.get("networkApprovalContext"):
            preview += "\nNetwork: " + json.dumps(params["networkApprovalContext"])
        if event["method"] == "item/permissions/requestApproval":
            preview += "\n" + json.dumps(params["permissions"])
        if event["method"] == "item/fileChange/requestApproval":
            preview += "\n" + self.item_previews.get(params.get("itemId"), "")
        self.approval_text.setText(str(redact(preview))[:4000])
        try:
            approval_response(event["method"], params, True)
            self.allow.setEnabled(
                len(preview) <= 4000
                and (
                    event["method"] != "item/fileChange/requestApproval"
                    or bool(self.item_previews.get(params.get("itemId")))
                )
            )
        except ValueError:
            self.allow.setEnabled(False)
        self.status.setText("Waiting for your permission")

    def respond(self, allow):
        if not self.pending_approvals:
            return
        event = self.pending_approvals[0]
        if allow:
            controller = self.controller()
            if controller is not None:
                controller.context.sync()
            if (
                not self.running
                or self.stop_requested
                or (controller and controller.context.turn_context_error())
            ):
                allow = False
                self.status.setText("Context changed; request declined")
        if event["method"] == "item/tool/requestUserInput":
            if not allow:
                self.worker.submit(
                    "respond",
                    identifier=event["id"],
                    error={"code": -32600, "message": "User cancelled"},
                )
                self.pending_approvals.popleft()
                self.show_approval()
                return
            answers = {
                key: field.text().strip() for key, field in self.answer_fields.items()
            }
            if not all(answers.values()):
                self.status.setText("Answer each question or decline")
                return
            result = {
                "answers": {key: {"answers": [text]} for key, text in answers.items()}
            }
        elif event["method"] == "mcpServer/elicitation/request" and allow:
            answers = {}
            for spec in self.elicitation_specs:
                field = self.answer_fields[spec.name]
                answers[spec.name] = (
                    field.currentData()
                    if spec.choices or spec.kind == "boolean"
                    else field.text()
                )
            try:
                result = approval_response(
                    event["method"], event["params"], True, answers
                )
            except ValueError as exc:
                self.status.setText(str(exc))
                return
        else:
            result = approval_response(event["method"], event["params"], allow)
        self.pending_approvals.popleft()
        self.worker.submit("respond", identifier=event["id"], result=result)
        self.show_approval()
        if not self.pending_approvals and self.running:
            self.status.setText("Running…" if not self.stop_requested else "Stopping…")

    def tick(self):
        ensure_main_thread()
        self.ui_ticks += 1
        try:
            if self.worker is not None:
                if self.worker.overflowed.is_set():
                    raise ValueError("Assistant results overflowed; reconnect")
                for _ in range(16):
                    try:
                        result = self.worker.results.get_nowait()
                    except queue.Empty:
                        break
                    self.handle_result(result)
                connection = self.worker.client.connection
                if connection is not None:
                    events = connection.events.since(self.last_sequence)
                    for sequence, event in events:
                        if sequence != self.last_sequence + 1:
                            raise ValueError("Assistant events were lost; reconnect")
                        self.last_sequence = sequence
                        self.handle_event(event)
                if self.worker.closed.is_set():
                    self.worker = None
                    self.connected = self.running = False
                    if not self.status.text().startswith("Error:"):
                        self.status.setText("Disconnected")
                    if self.workspace is not None:
                        shutil.rmtree(self.workspace)
                        self.workspace = None
                    self._controls()
                    controller = self.controller()
                    if controller is not None:
                        controller.context.turn_scope = None
                    if self.reconnect_requested:
                        self.reconnect_requested = False
                        self.connect()
                self.try_interrupt()
            if self.ui_ticks % 4 == 0:
                self.refresh_context()
        except Exception as exc:
            self.error(str(exc))

    def shutdown(self):
        if self.running:
            self.stop()
        if self.worker is not None:
            self.worker.close()
        self.connected = False
        self._controls()


def show_assistant():
    global _panel
    ensure_main_thread()
    import FreeCADGui as Gui

    if _panel is None:
        _panel = AssistantPanel(Gui.getMainWindow())
        from PySide import QtCore

        QtCore.QCoreApplication.instance().aboutToQuit.connect(_panel.shutdown)
    _panel.dock.show()
    from .workspace import current_workspace

    workspace = current_workspace()
    if workspace is not None:
        Gui.getMainWindow().tabifyDockWidget(workspace.inspector, _panel.dock)
    _panel.timer.start()
    _panel.dock.raise_()
    _panel.prompt.setFocus()
    return _panel.dock


def hide_assistant():
    if _panel is not None:
        _panel.shutdown()
        _panel.dock.hide()
