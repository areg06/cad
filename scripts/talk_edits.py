#!/usr/bin/env python3
"""Continue project-edit discussion in the app's existing real terminal."""

import argparse
import os
import shlex
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "projects/coursework-variant1/TERMINAL_HANDOFF.md"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-command", action="store_true")
    args = parser.parse_args()
    executable = shutil.which("codex")
    if executable is None:
        candidate = Path.home() / ".local/bin/codex"
        if candidate.is_file():
            executable = str(candidate)
    if executable is None:
        raise SystemExit("Codex CLI is not installed on this Mac")
    if not HANDOFF.is_file():
        raise SystemExit("The project handoff file is missing")
    command = [
        executable,
        "--cd",
        str(ROOT),
        "--no-daemon",
        "--no-alt-screen",
        "Read AGENTS.md and projects/coursework-variant1/TERMINAL_HANDOFF.md. "
        "This session is inside AeroWorkbench's terminal. Continue discussing "
        "model edits here. Briefly acknowledge that you are ready for the user's "
        "next edit, then wait. Do not change files or geometry in this initial turn.",
    ]
    if args.print_command:
        print(shlex.join(command))
    else:
        # Use the existing login/config/approval policy. No trust, sandbox or
        # approval bypass and no HOME/auth-store override are introduced.
        os.execv(executable, command)


if __name__ == "__main__":
    main()
