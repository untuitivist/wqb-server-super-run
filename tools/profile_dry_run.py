#!/usr/bin/env python3
"""Profile repeated batch generation without authenticating or using the network."""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import os
import platform
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

import super_run  # noqa: E402


def _mib(value: int) -> float:
    return round(value / 1024 / 1024, 3)


def _windows_memory() -> tuple[int, int]:
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(ProcessMemoryCounters),
        wintypes.DWORD,
    )
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    process = kernel32.GetCurrentProcess()
    succeeded = psapi.GetProcessMemoryInfo(
        process,
        ctypes.byref(counters),
        counters.cb,
    )
    if not succeeded:
        raise OSError("GetProcessMemoryInfo failed")
    return counters.WorkingSetSize, counters.PeakWorkingSetSize


def _unix_memory() -> tuple[int, int]:
    import resource

    statm = Path("/proc/self/statm")
    if statm.is_file():
        resident_pages = int(statm.read_text(encoding="ascii").split()[1])
        current = resident_pages * os.sysconf("SC_PAGE_SIZE")
    else:
        current = 0
    maximum = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        maximum *= 1024
    return current or maximum, maximum


def _memory() -> tuple[int, int]:
    return _windows_memory() if os.name == "nt" else _unix_memory()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batches", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20260724)
    args = parser.parse_args()
    if args.batches < 1 or args.batch_size < 1:
        parser.error("batches and batch-size must be at least 1")

    random.seed(args.seed)
    catalog = super_run.load_settings()
    config = super_run.BuildConfig(batch_size=args.batch_size)
    config.validate(catalog)

    # Measure the dependency footprint used by live mode without authenticating.
    import dotenv  # noqa: F401, PLC0415
    import wqb  # noqa: F401, PLC0415

    positive_count_before = len(catalog.selections.get("POSITIVE", ()))
    rss_before, rss_peak = _memory()
    cpu_before = time.process_time()
    durations: list[float] = []

    tracemalloc.start()
    for _ in range(args.batches):
        started = time.perf_counter()
        payloads = super_run.build_batch(catalog, config)
        durations.append(time.perf_counter() - started)
        rss_current, system_peak = _memory()
        rss_peak = max(rss_peak, rss_current, system_peak)
        del payloads
        gc.collect()

    traced_current, traced_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_after, system_peak = _memory()
    rss_peak = max(rss_peak, system_peak)
    result = {
        "event": "dry_run_profile",
        "platform": platform.platform(),
        "python": platform.python_version(),
        "batches": args.batches,
        "batch_size": args.batch_size,
        "seed": args.seed,
        "mean_generation_seconds": round(statistics.mean(durations), 6),
        "max_generation_seconds": round(max(durations), 6),
        "cpu_seconds": round(time.process_time() - cpu_before, 6),
        "rss_before_mib": _mib(rss_before),
        "rss_after_mib": _mib(rss_after),
        "rss_observed_peak_mib": _mib(rss_peak),
        "traced_current_mib": _mib(traced_current),
        "traced_peak_mib": _mib(traced_peak),
        "global_positive_growth": len(catalog.selections.get("POSITIVE", ()))
        - positive_count_before,
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
