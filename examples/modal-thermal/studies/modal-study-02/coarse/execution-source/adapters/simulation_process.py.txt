"""Monitored solver child in its worker's lease group; no CAD/GUI dependency."""

import ctypes
import errno
import os
import platform
import resource
import selectors
import subprocess
import time
from pathlib import Path

from .job_store import write_json
from .process_metrics import _RUsageInfoV0

_sysctl = None
_usage = None
PRESSURE_FLAGS = {1: "normal", 2: "warning", 4: "critical"}


def memory_pressure_flag():
    """Darwin sysctl exports dispatch flags, NOT the internal0..4 VM enum."""
    global _sysctl
    if platform.system() != "Darwin":
        raise OSError("This runtime has no verified system-pressure monitor")
    if _sysctl is None:
        library = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
        _sysctl = library.sysctlbyname
        _sysctl.argtypes = [
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_size_t),
            ctypes.c_void_p,
            ctypes.c_size_t,
        ]
        _sysctl.restype = ctypes.c_int
    flag = ctypes.c_uint32()
    size = ctypes.c_size_t(ctypes.sizeof(flag))
    if _sysctl(
        b"kern.memorystatus_vm_pressure_level",
        ctypes.byref(flag),
        ctypes.byref(size),
        None,
        0,
    ) != 0 or size.value != ctypes.sizeof(flag):
        raise OSError(ctypes.get_errno(), "System-pressure measurement unavailable")
    if flag.value not in PRESSURE_FLAGS:
        raise OSError("Unknown system memory-pressure flag")
    return flag.value


def child_memory(pid):
    """Read only the live solver child owned by the caller; no process inventory."""
    global _usage
    if platform.system() != "Darwin":
        raise OSError("This runtime has no verified child-memory monitor")
    if _usage is None:
        library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        _usage = library.proc_pid_rusage
        _usage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
        _usage.restype = ctypes.c_int
    value = _RUsageInfoV0()
    if _usage(pid, 0, ctypes.byref(value)) != 0:
        raise OSError(ctypes.get_errno(), "Owned child memory measurement unavailable")
    return {
        "rss_bytes": int(value.resident_size),
        "footprint_bytes": int(value.phys_footprint),
    }


class SimulationStopped(ValueError):
    pass


def run_monitored(
    arguments,
    work,
    timeout_s,
    memory_bytes,
    *,
    pressure=memory_pressure_flag,
    measure=child_memory,
    output_check=None,
):
    """Sample pressure/memory, bound logs, stop on deadline or rejected output.

    Child inherits the supervisor-owned group. Direct-child cleanup is followed
    by the existing supervisor's whole-group cleanup; never create a new session.
    Callbacks are explicit unit-test seams, never supplied by an external JobSpec.
    """
    work = Path(work)
    process = None
    started = time.monotonic()
    metrics = {
        "status": "starting",
        "pid": None,
        "exit_code": None,
        "max_sampled_rss_bytes": 0,
        "max_sampled_footprint_bytes": 0,
        "pressure_flags_seen": [],
        "memory_stop_threshold_bytes": memory_bytes,
        "memory_hard_cap": False,
        "pressure_monitor": "Darwin sysctl dispatch flag",
        "group": "inherits worker supervisor group",
    }
    log_bytes = 0
    line_buffer = bytearray()

    def sample_pressure():
        flag = pressure()
        if flag not in metrics["pressure_flags_seen"]:
            metrics["pressure_flags_seen"].append(flag)
        if flag != 1:
            raise SimulationStopped(
                "memory_pressure_" + PRESSURE_FLAGS.get(flag, "unknown")
            )

    try:
        sample_pressure()
        process = subprocess.Popen(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=work,
            env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"),
        )
        metrics["pid"] = process.pid
        write_json(
            work / "solver-process.json",
            {
                "pid": process.pid,
                "pgid": os.getpgid(process.pid),
                "parent_pid": os.getpid(),
            },
        )
        metrics["status"] = "running"
        with (
            (work / "solver.log").open("wb") as log,
            selectors.DefaultSelector() as selector,
        ):
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if time.monotonic() - started > timeout_s:
                    raise SimulationStopped("solver_timeout")
                sample_pressure()
                if process.poll() is None:
                    try:
                        sample = measure(process.pid)
                    except OSError as exc:
                        if exc.errno == errno.ESRCH and process.poll() is not None:
                            sample = None
                        else:
                            raise
                    if sample:
                        metrics["max_sampled_rss_bytes"] = max(
                            metrics["max_sampled_rss_bytes"], sample["rss_bytes"]
                        )
                        metrics["max_sampled_footprint_bytes"] = max(
                            metrics["max_sampled_footprint_bytes"],
                            sample["footprint_bytes"],
                        )
                        if max(sample.values()) > memory_bytes:
                            raise SimulationStopped("solver_memory_threshold")
                for key, _ in selector.select(0.05):
                    chunk = os.read(key.fd, 8192)
                    if not chunk:
                        selector.unregister(key.fd)
                        continue
                    log_bytes += len(chunk)
                    if log_bytes > 2 * 1024 * 1024:
                        raise SimulationStopped("solver_log_bound")
                    log.write(chunk)
                    line_buffer.extend(chunk)
                    if len(line_buffer) > 65536 and b"\n" not in line_buffer:
                        raise SimulationStopped("solver_line_bound")
                    while b"\n" in line_buffer:
                        line, _, rest = line_buffer.partition(b"\n")
                        line_buffer = bytearray(rest)
                        if output_check is not None:
                            output_check(line.decode("utf-8", errors="replace"))
            if line_buffer and output_check is not None:
                output_check(line_buffer.decode("utf-8", errors="replace"))
        metrics["exit_code"] = process.wait(timeout=1)
        if metrics["exit_code"] != 0:
            raise SimulationStopped("solver_exit_" + str(metrics["exit_code"]))
        metrics["status"] = "executed_not_yet_numerically_validated"
    except BaseException as exc:
        metrics["status"] = "stopped"
        metrics["reason"] = str(exc)[:1000]
        raise
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=1)
            process.stdout.close()
            metrics["exit_code"] = process.returncode
            peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            metrics["process_child_lifetime_max_rss_bytes"] = int(peak) * (
                1024 if platform.system() == "Linux" else 1
            )
            metrics["peak_basis"] = (
                "process-wide child maximum; one solver child per production worker"
            )
        metrics["elapsed_s"] = time.monotonic() - started
        metrics["log_bytes"] = log_bytes
        write_json(work / "simulation-monitor.json", metrics)
    return metrics
