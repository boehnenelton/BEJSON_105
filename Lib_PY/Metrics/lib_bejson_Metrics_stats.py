#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_stats.py
Family:          Metrics
Module Purpose:  Distribution Statistics & Hardware/OS Environment Telemetry Collector
Architecture:    Equal-Footing Benchmark Statistical Engine
Version:         2.0.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   8e6c0f4a-1b3d-4e5c-a07f-3c4d5e6f7a82
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import logging
import math
import os
import platform
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import (
    Any,
    Dict,
    Optional,
    Sequence,
)

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
if str(_METRICS_DIR) not in sys.path:
    sys.path.insert(0, str(_METRICS_DIR))

from lib_bejson_Metrics_errors import E_METRICS_EXECUTION_FAILED, MetricsLibraryError

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.stats")


def _percentile_linear(sorted_vals: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0.0 .. 100.0) on a non-empty sorted sequence."""
    n = len(sorted_vals)
    if n == 1:
        return float(sorted_vals[0])
    pos = (pct / 100.0) * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo]))


def compute_distribution_stats(samples: Sequence[float]) -> Dict[str, float]:
    """
    Compute robust distribution metrics from measured trial samples.
    Returns p50, p25, p75, iqr, p95, p99, min_val, max_val, and cv_iqr_ratio (iqr / p50).
    """
    if not samples:
        raise MetricsLibraryError(
            "Cannot compute distribution statistics on an empty sample sequence.",
            error_code=E_METRICS_EXECUTION_FAILED,
        )
    cleaned = sorted(float(x) for x in samples)
    p25 = _percentile_linear(cleaned, 25.0)
    p50 = _percentile_linear(cleaned, 50.0)
    p75 = _percentile_linear(cleaned, 75.0)
    iqr = p75 - p25
    p95 = _percentile_linear(cleaned, 95.0)
    p99 = _percentile_linear(cleaned, 99.0)
    cv_iqr_ratio = (iqr / p50) if p50 > 0.0 else 0.0
    return {
        "p50": round(p50, 6),
        "p25": round(p25, 6),
        "p75": round(p75, 6),
        "iqr": round(iqr, 6),
        "p95": round(p95, 6),
        "p99": round(p99, 6),
        "min_val": round(cleaned[0], 6),
        "max_val": round(cleaned[-1], 6),
        "cv_iqr_ratio": round(cv_iqr_ratio, 6),
    }


def read_cpu_freq_mhz() -> float:
    """Best-effort read of current CPU0 frequency in MHz from Linux sysfs or /proc/cpuinfo."""
    sysfs_paths = (
        Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"),
        Path("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_cur_freq"),
    )
    for p in sysfs_paths:
        try:
            if p.is_file():
                raw = p.read_text(encoding="utf-8").strip()
                if raw.isdigit():
                    return round(int(raw) / 1000.0, 2)
        except OSError:
            continue
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore")
        for line in cpuinfo.splitlines():
            if line.lower().startswith("cpu mhz"):
                _, val = line.split(":", 1)
                return round(float(val.strip()), 2)
    except (OSError, ValueError):
        pass
    return 0.0


def _read_cpu_model() -> str:
    """Best-effort CPU model string from /proc/cpuinfo or platform.processor()."""
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore")
        for key in ("model name", "hardware", "model"):
            for line in cpuinfo.splitlines():
                if line.lower().startswith(key):
                    _, val = line.split(":", 1)
                    if val.strip():
                        return val.strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or "unknown"


def _read_ram_total_mb() -> float:
    """Best-effort total physical RAM in MB from /proc/meminfo."""
    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore")
        for line in meminfo.splitlines():
            if line.startswith("MemTotal:"):
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    return round(int(parts[1]) / 1024.0, 2)
    except OSError:
        pass
    return 0.0


def detect_filesystem_type(target_path: Path) -> str:
    """Resolve the mounted filesystem type (ext4, f2fs, tmpfs, etc.) for target_path."""
    resolved = str(target_path.resolve())
    best_mount = ""
    best_fstype = "unknown"
    try:
        mounts = Path("/proc/mounts").read_text(encoding="utf-8", errors="ignore")
        for line in mounts.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                mount_pt, fstype = parts[1], parts[2]
                if resolved == mount_pt or resolved.startswith(mount_pt.rstrip("/") + "/"):
                    if len(mount_pt) > len(best_mount):
                        best_mount = mount_pt
                        best_fstype = fstype
    except OSError:
        pass
    return best_fstype


def detect_is_termux() -> bool:
    """Detect whether the runtime is executing inside Android Termux."""
    if os.environ.get("TERMUX_VERSION"):
        return True
    prefix = os.environ.get("PREFIX", "")
    return "com.termux" in prefix


def read_process_vm_hwm_mb() -> float:
    """Read Linux /proc/self/status VmHWM (peak RSS high-water mark) in MB."""
    try:
        status = Path("/proc/self/status").read_text(encoding="utf-8", errors="ignore")
        for line in status.splitlines():
            if line.startswith("VmHWM:"):
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    return round(int(parts[1]) / 1024.0, 4)
    except OSError:
        pass
    return 0.0


def collect_environment_metadata(
    run_id: str,
    work_dir: Path,
    *,
    bejson_core_version: str,
    optional_drivers: Sequence[str],
    random_seed: int,
    warmup_runs: int,
    trial_runs: int,
    row_scales: Sequence[int],
    execution_order_strategy: str = "round_robin_interleaved",
    cache_mode: str = "warm",
    gc_mode: str = "collect_between_trials",
    cpu_freq_start_mhz: Optional[float] = None,
    cpu_freq_end_mhz: Optional[float] = None,
) -> Dict[str, Any]:
    """Capture complete reproducibility metadata for a benchmark run."""
    work_dir.mkdir(parents=True, exist_ok=True)
    stat_info = os.stat(work_dir)
    freq_now = read_cpu_freq_mhz()
    return {
        "run_id": run_id,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "os_name": platform.system(),
        "kernel_version": platform.release(),
        "arch": platform.machine(),
        "cpu_model": _read_cpu_model(),
        "cpu_cores_logical": int(os.cpu_count() or 1),
        "cpu_freq_start_mhz": float(cpu_freq_start_mhz if cpu_freq_start_mhz is not None else freq_now),
        "cpu_freq_end_mhz": float(cpu_freq_end_mhz if cpu_freq_end_mhz is not None else freq_now),
        "ram_total_mb": _read_ram_total_mb(),
        "is_termux": detect_is_termux(),
        "filesystem_type": detect_filesystem_type(work_dir),
        "mount_device_id": int(stat_info.st_dev),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "libraries_105_release": 310,
        "bejson_core_version": bejson_core_version,
        "sqlite3_version": sqlite3.sqlite_version,
        "optional_drivers_csv": ",".join(sorted(optional_drivers)),
        "random_seed": int(random_seed),
        "warmup_runs": int(warmup_runs),
        "trial_runs": int(trial_runs),
        "row_scales_csv": ",".join(str(int(s)) for s in row_scales),
        "execution_order_strategy": execution_order_strategy,
        "cache_mode": cache_mode,
        "gc_mode": gc_mode,
    }
