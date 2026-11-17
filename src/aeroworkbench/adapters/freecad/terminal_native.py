"""Maintained QTermWidget2.5 via a narrow local C ABI, not another PySide runtime."""

import ctypes
import hashlib
import json
import os
import platform
from pathlib import Path

from .host import ensure_main_thread

ROOT = Path(__file__).resolve().parents[4]
INSTALL = Path(
    os.environ.get("AWB_TERMINAL_DIRECTORY", str(ROOT / ".deps/terminal-native"))
).expanduser()
_library = None


def load_library():
    global _library
    ensure_main_thread()
    from PySide import QtCore

    if _library is not None:
        return _library
    if not INSTALL.is_absolute() or not INSTALL.is_dir():
        raise ValueError(
            "Set AWB_TERMINAL_DIRECTORY to the absolute native terminal directory"
        )
    manifest = json.loads((INSTALL / "manifest.json").read_text())
    if (
        platform.system() != "Darwin"
        or platform.machine() != "arm64"
        or QtCore.qVersion() != "6.11.3"
        or manifest["qt"] != "6.11.3"
    ):
        raise ValueError(
            "Rebuild/retest the native terminal for this host Qt/architecture"
        )
    binary = INSTALL / "libawb_terminal.dylib"
    if hashlib.sha256(binary.read_bytes()).hexdigest() != manifest["library_sha256"]:
        raise ValueError("Native terminal binary hash differs; rebuild it")
    shim = ROOT / "integrations/terminal_native/shim.cpp"
    if hashlib.sha256(shim.read_bytes()).hexdigest() != manifest["shim_sha256"]:
        raise ValueError("Native terminal adapter changed; rebuild it")
    library = ctypes.CDLL(str(binary))
    library.awb_terminal_create.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    library.awb_terminal_create.restype = ctypes.c_void_p
    library.awb_terminal_start.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_char_p),
        ctypes.c_int,
    ]
    library.awb_terminal_start.restype = ctypes.c_int
    library.awb_terminal_environment.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_char_p),
        ctypes.c_int,
    ]
    library.awb_terminal_environment.restype = None
    library.awb_terminal_send.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    library.awb_terminal_send.restype = None
    library.awb_terminal_destroy.argtypes = [ctypes.c_void_p]
    library.awb_terminal_destroy.restype = None
    library.awb_terminal_history.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
    ]
    library.awb_terminal_history.restype = ctypes.c_int
    for name in ("pid", "foreground", "columns", "rows", "history_lines"):
        function = getattr(library, "awb_terminal_" + name)
        function.argtypes = [ctypes.c_void_p]
        function.restype = ctypes.c_int
    _library = library  # Keep the code loaded until all host widgets are gone.
    return library


def checked_directory(value):
    if not isinstance(value, (str, Path)) or "\0" in str(value):
        raise ValueError("Choose an existing local directory")
    directory = Path(value).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError("Terminal directory does not exist")
    return directory


class NativeTerminal:
    def __init__(self, parent):
        ensure_main_thread()
        import shiboken6
        from PySide import QtWidgets

        self.library = load_library()
        self.pointer = self.library.awb_terminal_create(
            shiboken6.getCppPointer(parent)[0], str(INSTALL).encode()
        )
        if not self.pointer:
            raise RuntimeError("Native terminal widget could not be created")
        self.widget = shiboken6.wrapInstance(self.pointer, QtWidgets.QWidget)
        self.widget.setObjectName("AeroTerminalEmulator")
        self.widget.setAccessibleName("Interactive terminal")
        self.directory = None
        self.shell_pid = None

    def start(self, directory, *, clean=False):
        ensure_main_thread()
        directory = checked_directory(directory)
        if self.shell_pid is not None:
            raise ValueError("End the current terminal session first")
        # Keep the user's HOME/auth store; clear only host-injected runtime paths
        # for this child. No environment values or terminal streams are logged.
        path = os.pathsep.join(
            (
                str(Path.home() / ".local/bin"),
                "/opt/homebrew/bin",
                "/usr/local/bin",
                "/usr/bin",
                "/bin",
                "/usr/sbin",
                "/sbin",
            )
        )
        entries = ["TERM=xterm-256color", "TERM_PROGRAM=AeroWorkbench", "PATH=" + path]
        entries += [
            name + "="
            for name in (
                "PYTHONHOME",
                "PYTHONPATH",
                "QT_PLUGIN_PATH",
                "QT_QPA_PLATFORM_PLUGIN_PATH",
                "DYLD_LIBRARY_PATH",
                "DYLD_FRAMEWORK_PATH",
            )
        ]
        encoded = [value.encode() for value in entries]
        environment = (ctypes.c_char_p * len(encoded))(*encoded)
        self.library.awb_terminal_environment(self.pointer, environment, len(encoded))
        encoded = [b"-f", b"-i"] if clean else [b"-l", b"-i"]
        arguments = (ctypes.c_char_p * len(encoded))(*encoded)
        pid = self.library.awb_terminal_start(
            self.pointer, str(directory).encode(), b"/bin/zsh", arguments, len(encoded)
        )
        if pid <= 0:
            raise RuntimeError("Terminal shell did not start")
        self.directory, self.shell_pid = directory, pid
        return pid

    def send(self, text):
        ensure_main_thread()
        if not self.alive() or not isinstance(text, str) or len(text.encode()) > 65536:
            raise ValueError("Terminal input is closed or exceeds64KiB")
        raw = text.encode()
        self.library.awb_terminal_send(self.pointer, raw, len(raw))

    def value(self, name):
        ensure_main_thread()
        if name not in ("pid", "foreground", "columns", "rows", "history_lines"):
            raise ValueError("Unknown native terminal property")
        return (
            getattr(self.library, "awb_terminal_" + name)(self.pointer)
            if self.alive()
            else 0
        )

    def history(self, capacity=65536):
        """Explicit test/diagnostic read, never written automatically to a log."""
        ensure_main_thread()
        if not self.alive() or not 256 <= capacity <= 262144:
            raise ValueError("Use a live terminal and a bounded history buffer")
        buffer = ctypes.create_string_buffer(capacity)
        count = self.library.awb_terminal_history(self.pointer, buffer, capacity)
        if count < 0:
            raise RuntimeError("Terminal history is unavailable")
        return buffer.raw[:count].decode("utf-8", errors="replace")

    def close(self):
        ensure_main_thread()
        if self.alive():
            from aeroworkbench.adapters.terminal_processes import (
                hangup_terminal_session,
            )

            pid = self.value("pid")
            try:
                if pid == self.shell_pid:
                    hangup_terminal_session(pid)
            finally:
                self.library.awb_terminal_destroy(self.pointer)
        self.pointer = None

    def alive(self):
        import shiboken6

        return bool(self.pointer and shiboken6.isValid(self.widget))
