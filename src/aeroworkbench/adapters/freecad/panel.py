"""Compatibility entry point for the native AeroWorkbench workspace."""

PANEL_ID = "AeroWorkbenchProjectPanel"
SUMMARY_ID = "AeroWorkbenchProjectSummary"  # Historical automation identifier.
_form = None
_runtime_controls = None


def show_panel(detail=""):
    global _form, _runtime_controls
    from .workspace import current_workspace, show_workspace

    dock = show_workspace(detail)
    workspace = current_workspace()
    _form = workspace.wing_form
    _runtime_controls = workspace.runtime_controls
    return dock


def hide_panel():
    from .workspace import hide_workspace

    hide_workspace()
