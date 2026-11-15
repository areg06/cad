"""Close only process groups in the live terminal shell's own POSIX session."""

import os
import signal
import subprocess


def hangup_terminal_session(pid):
    if type(pid) is not int or pid <= 1:
        return ()
    try:
        if os.getsid(pid) != pid or pid == os.getsid(0):
            return ()
    except ProcessLookupError:
        return ()
    result = subprocess.run(
        ["ps", "-axo", "pid,pgid"],
        capture_output=True,
        text=True,
        check=True,
        timeout=3,
    )
    groups = set()
    for line in result.stdout.splitlines()[1:]:
        process, group = map(int, line.split())
        try:
            if group > 1 and os.getsid(process) == pid:
                groups.add(group)
        except (ProcessLookupError, PermissionError):
            continue
    for group in sorted(groups - {pid}) + ([pid] if pid in groups else []):
        try:
            os.killpg(group, signal.SIGHUP)
        except ProcessLookupError:
            pass
    return tuple(sorted(groups))
