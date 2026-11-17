"""Opt-in measurements of this process only; no system-pressure inventory."""

import ctypes
import os
import platform
import resource
import subprocess

_proc_usage = None


class _RUsageInfoV0(ctypes.Structure):
    # Apple SDK sys/resource.h RUSAGE_INFO_V0; UUID/time fields are never emitted.
    _fields_ = [("uuid", ctypes.c_uint8 * 16)] + [
        (name, ctypes.c_uint64)
        for name in (
            "user_time",
            "system_time",
            "pkg_idle_wkups",
            "interrupt_wkups",
            "pageins",
            "wired_size",
            "resident_size",
            "phys_footprint",
            "proc_start_abstime",
            "proc_exit_abstime",
        )
    ]


def own_process_memory():
    """Call only for explicit diagnostics/admission, not at package import."""
    global _proc_usage
    system = platform.system()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if system == "Darwin":
        if _proc_usage is None:
            library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
            _proc_usage = library.proc_pid_rusage
            _proc_usage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
            _proc_usage.restype = ctypes.c_int
        usage = _RUsageInfoV0()
        if _proc_usage(os.getpid(), 0, ctypes.byref(usage)) != 0:
            raise OSError(ctypes.get_errno(), "Own-process memory measurement failed")
        return {
            "rss_bytes": int(usage.resident_size),
            "physical_footprint_bytes": int(usage.phys_footprint),
            "lifetime_peak_rss_bytes": int(peak),
            "source": "macOS proc_pid_rusage RUSAGE_INFO_V0; getrusage peak bytes",
            "system_pressure_measured": False,
        }
    result = subprocess.run(
        ["ps", "-o", "rss=", "-p", str(os.getpid())],
        check=True,
        capture_output=True,
        text=True,
    )
    return {
        "rss_bytes": int(result.stdout.strip()) * 1024,
        "physical_footprint_bytes": None,
        "lifetime_peak_rss_bytes": int(peak) * (1024 if system == "Linux" else 1),
        "source": "own-process ps RSS KiB; getrusage lifetime peak",
        "system_pressure_measured": False,
    }


def admission_bytes(sample):
    return sample["physical_footprint_bytes"] or sample["rss_bytes"]
