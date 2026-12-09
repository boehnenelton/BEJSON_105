#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_harness.py
Family:          Metrics
Module Purpose:  Equal-Footing Tier 1 Benchmark Harness & Subprocess Memory Worker
Architecture:    Interleaved Fair Benchmark Execution Engine (BEJSON 105a Output)
Version:         2.0.1
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   0a8e4b2c-9d1f-4a3e-c85b-1e2f3a4b5c92
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import gc
import gzip
import json
import logging
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _p in (_METRICS_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import (
    ResilientPIDLock,
    bejson_core_add_record_105,
    bejson_core_atomic_write,
)
from lib_bejson_Metrics_datasets import (
    DEFAULT_RANDOM_SEED,
    CanonicalDataset,
    generate_dataset,
    verify_canonical_roundtrip,
)
from lib_bejson_Metrics_drivers import (
    BaseFormatDriver,
    SQLiteDriver,
    get_available_drivers,
    get_detected_optional_drivers,
)
from lib_bejson_Metrics_errors import (
    E_METRICS_EXECUTION_FAILED,
    E_METRICS_LOCK_TIMEOUT,
    MetricsLibraryError,
)
from lib_bejson_Metrics_schemas import (
    BENCHMARK_RESULT_FIELD_SPECS,
    RUN_METADATA_FIELD_SPECS,
    create_benchmark_results_document,
    create_run_metadata_document,
)
from lib_bejson_Metrics_stats import (
    collect_environment_metadata,
    compute_distribution_stats,
    detect_is_termux,
    read_cpu_freq_mhz,
)
from lib_bejson_Metrics_validator import (
    evaluate_validity_gates,
    validate_metadata_document,
    validate_results_document,
)

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.harness")


def _detect_bejson_core_version() -> str:
    """Dynamically read Version from Lib_PY/Core/lib_bejson_Core_bejson_core.py header."""
    core_file = _CORE_DIR / "lib_bejson_Core_bejson_core.py"
    try:
        head = core_file.read_text(encoding="utf-8", errors="ignore")[:1500]
        match = re.search(r"^\s*Version:\s*([0-9]+\.[0-9]+\.[0-9]+)", head, re.MULTILINE)
        if match:
            return match.group(1)
    except OSError:
        pass
    return "unknown"


def _advise_drop_page_cache(file_path: Path) -> bool:
    """Best-effort non-root page-cache eviction via posix_fadvise(POSIX_FADV_DONTNEED)."""
    if not hasattr(os, "posix_fadvise") or not hasattr(os, "POSIX_FADV_DONTNEED"):
        return False
    try:
        fd = os.open(str(file_path), os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            return True
        finally:
            os.close(fd)
    except OSError:
        return False


def _append_result_row(
    results_doc: Dict[str, Any],
    *,
    run_id: str,
    test_id: str,
    format_name: str,
    track: str,
    impl_tier: str,
    mode: str,
    scale_rows: int,
    dataset_profile: str,
    metric_name: str,
    metric_unit: str,
    stats: Dict[str, float],
    roundtrip_verified: bool,
    validity_status: str,
    notes: str = "",
) -> None:
    """Append one canonical BenchmarkResultRecord to the 105a ledger."""
    row_dict = {
        "run_id": run_id,
        "test_id": test_id,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "format_name": format_name,
        "track": track,
        "impl_tier": impl_tier,
        "mode": mode,
        "scale_rows": int(scale_rows),
        "dataset_profile": dataset_profile,
        "metric_name": metric_name,
        "metric_unit": metric_unit,
        "p50": float(stats["p50"]),
        "iqr": float(stats["iqr"]),
        "p95": float(stats["p95"]),
        "p99": float(stats["p99"]),
        "min_val": float(stats["min_val"]),
        "max_val": float(stats["max_val"]),
        "cv_iqr_ratio": float(stats["cv_iqr_ratio"]),
        "roundtrip_verified": bool(roundtrip_verified),
        "validity_status": validity_status,
        "notes": notes,
    }
    ordered = [row_dict[fname] for fname, _ in BENCHMARK_RESULT_FIELD_SPECS]
    bejson_core_add_record_105(results_doc, ordered)


def _measure_memory_subprocess(
    format_name: str,
    file_path: Path,
    fields: Sequence[Tuple[str, str]],
    mode: str,
) -> Dict[str, float]:
    """
    Execute MEM-01 parse inside an isolated child Python subprocess to prevent
    shared-process VmHWM/allocator contamination (Fairness Gate 5).
    """
    payload = json.dumps(
        {
            "metrics_dir": str(_METRICS_DIR),
            "format_name": format_name,
            "file_path": str(file_path),
            "fields": list(fields),
            "mode": mode,
        }
    )
    worker_code = (
        "import gc, json, sys, tracemalloc\n"
        "from pathlib import Path\n"
        "cfg = json.loads(sys.argv[1])\n"
        "sys.path.insert(0, cfg['metrics_dir'])\n"
        "from lib_bejson_Metrics_drivers import get_available_drivers\n"
        "from lib_bejson_Metrics_stats import read_process_vm_hwm_mb\n"
        "drv = get_available_drivers([cfg['format_name']])[cfg['format_name']]\n"
        "fields = [tuple(f) for f in cfg['fields']]\n"
        "gc.collect()\n"
        "base_rss = read_process_vm_hwm_mb()\n"
        "tracemalloc.start()\n"
        "if cfg['mode'] == 'mode_b_validated':\n"
        "    rows = drv.read_mode_b(Path(cfg['file_path']), fields)\n"
        "else:\n"
        "    rows = drv.read_mode_a(Path(cfg['file_path']), fields)\n"
        "_, peak_heap = tracemalloc.get_traced_memory()\n"
        "tracemalloc.stop()\n"
        "peak_rss = read_process_vm_hwm_mb()\n"
        "rss_delta = max(0.0, peak_rss - base_rss)\n"
        "print(json.dumps({'row_count': len(rows), 'peak_rss_mb': round(peak_rss, 4), "
        "'rss_delta_mb': round(rss_delta, 4), 'peak_heap_mb': round(peak_heap / (1024*1024), 4)}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", worker_code, payload],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    if proc.returncode != 0:
        raise MetricsLibraryError(
            f"MEM-01 subprocess failed for {format_name}: {proc.stderr.strip()}",
            error_code=E_METRICS_EXECUTION_FAILED,
            gate_name="GATE_5_SUBPROCESS_WORKER",
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _interleaved_driver_order(
    driver_names: Sequence[str],
    trial_index: int,
    seed: int,
) -> List[str]:
    """Deterministic seeded permutation per trial to neutralize thermal drift."""
    ordered = list(driver_names)
    rng = random.Random(seed + trial_index * 7919)
    rng.shuffle(ordered)
    return ordered


def run_tier1_baseline_suite(
    output_dir: Path,
    *,
    formats: Optional[Sequence[str]] = None,
    row_scales: Sequence[int] = (100, 1000),
    warmup_runs: int = 3,
    trial_runs: int = 10,
    seed: int = DEFAULT_RANDOM_SEED,
    include_wide_profile: bool = True,
    cache_mode: str = "warm",
) -> Dict[str, Any]:
    """
    Execute the Tier 1 Minimal Viable Fair Baseline Suite:
      STR-01, SER-01, SER-02, SER-05, MEM-01, SHP-01 (wide_50), MUT-01.
    Persists validated BEJSON 105a run_metadata and benchmark_results ledgers.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    drivers = get_available_drivers(formats)
    driver_names = list(drivers.keys())
    run_id = str(uuid.uuid4())
    is_termux_or_arm64 = detect_is_termux() or (
        "arm" in platform.machine().lower() or "aarch64" in platform.machine().lower()
    )

    freq_start = read_cpu_freq_mhz()
    results_doc = create_benchmark_results_document()

    with tempfile.TemporaryDirectory(dir=str(output_dir), prefix=".bench_work_") as tmp_str:
        work_dir = Path(tmp_str)
        work_dev_id = os.stat(work_dir).st_dev

        profiles_to_run: List[Tuple[str, Sequence[int]]] = [("flat", row_scales)]
        if include_wide_profile:
            wide_scales = [s for s in row_scales if s <= 10000] or [row_scales[0]]
            profiles_to_run.append(("wide_50", wide_scales))

        for profile, scales in profiles_to_run:
            for scale in scales:
                dataset: CanonicalDataset = generate_dataset(profile, scale, seed=seed)
                test_prefix = "SHP-01" if profile == "wide_50" else None

                # Pre-build native objects & verify lossless round-trip before timing
                rt_status: Dict[str, Tuple[bool, str]] = {}
                prepared_native: Dict[str, Any] = {}
                prepared_files_a: Dict[str, Path] = {}
                prepared_files_b: Dict[str, Path] = {}
                mount_ids: List[int] = [work_dev_id]

                for fname in driver_names:
                    drv: BaseFormatDriver = drivers[fname]
                    prepared_native[fname] = drv.prepare_native(dataset)
                    fpath_a = work_dir / f"{profile}_{scale}_{fname}_a{drv.capabilities.file_ext}"
                    fpath_b = work_dir / f"{profile}_{scale}_{fname}_b{drv.capabilities.file_ext}"
                    if isinstance(drv, SQLiteDriver):
                        drv.write_for_storage(dataset, fpath_a)
                    else:
                        drv.write_prepared_mode_a(prepared_native[fname], fpath_a)
                    drv.write_prepared_mode_b(prepared_native[fname], dataset, fpath_b)
                    mount_ids.append(os.stat(fpath_a).st_dev)
                    mount_ids.append(os.stat(fpath_b).st_dev)
                    decoded = drv.read_mode_b(fpath_b, dataset.fields)
                    ok, msg = verify_canonical_roundtrip(dataset, decoded)
                    rt_status[fname] = (ok, msg)
                    prepared_files_a[fname] = fpath_a
                    prepared_files_b[fname] = fpath_b

                # 1. STR-01 (or SHP-01 storage): Uncompressed & gzip-6 bytes/row
                for fname in driver_names:
                    drv = drivers[fname]
                    raw_bytes = prepared_files_a[fname].read_bytes()
                    gz_bytes = gzip.compress(raw_bytes, compresslevel=6)
                    bpr_raw = len(raw_bytes) / float(scale)
                    bpr_gz = len(gz_bytes) / float(scale)
                    rt_ok, rt_msg = rt_status[fname]
                    status_str, reasons = evaluate_validity_gates(
                        test_id=test_prefix or "STR-01",
                        roundtrip_verified=rt_ok,
                        lossy_allowed=drv.capabilities.lossy_types,
                        mode="mode_storage",
                        parity_enforced=True,
                        cv_iqr_ratio=0.0,
                        is_termux_or_arm64=is_termux_or_arm64,
                        mount_device_ids=mount_ids,
                    )
                    note = "; ".join(reasons) if reasons else ("" if rt_ok else rt_msg)
                    _append_result_row(
                        results_doc,
                        run_id=run_id,
                        test_id=test_prefix or "STR-01",
                        format_name=fname,
                        track=drv.capabilities.track,
                        impl_tier=drv.capabilities.impl_tier,
                        mode="mode_storage",
                        scale_rows=scale,
                        dataset_profile=profile,
                        metric_name="uncompressed_bytes_per_row",
                        metric_unit="bytes/row",
                        stats=compute_distribution_stats([bpr_raw]),
                        roundtrip_verified=rt_ok,
                        validity_status=status_str,
                        notes=note,
                    )
                    _append_result_row(
                        results_doc,
                        run_id=run_id,
                        test_id=test_prefix or "STR-01",
                        format_name=fname,
                        track=drv.capabilities.track,
                        impl_tier=drv.capabilities.impl_tier,
                        mode="mode_storage",
                        scale_rows=scale,
                        dataset_profile=profile,
                        metric_name="gzip6_bytes_per_row",
                        metric_unit="bytes/row",
                        stats=compute_distribution_stats([bpr_gz]),
                        roundtrip_verified=rt_ok,
                        validity_status=status_str,
                        notes=note,
                    )

                # 2. SER-01 (Serialize) & SER-02 (Deserialize) — decoupled interleaved loops
                for mode_name in ("mode_a_raw", "mode_b_validated"):
                    ser_samples: Dict[str, List[float]] = {f: [] for f in driver_names}
                    deser_samples: Dict[str, List[float]] = {f: [] for f in driver_names}
                    total_iters = warmup_runs + trial_runs

                    # SER-01 block (write-only interleaved)
                    ser_freq_start = read_cpu_freq_mhz()
                    for it in range(total_iters):
                        for fname in _interleaved_driver_order(driver_names, it, seed):
                            drv = drivers[fname]
                            target = work_dir / f"ser_{profile}_{scale}_{fname}_{mode_name}{drv.capabilities.file_ext}"
                            gc.collect()
                            t0 = time.perf_counter()
                            if mode_name == "mode_a_raw":
                                drv.write_prepared_mode_a(prepared_native[fname], target)
                            else:
                                drv.write_prepared_mode_b(prepared_native[fname], dataset, target)
                            t1 = time.perf_counter()
                            if it >= warmup_runs:
                                ser_samples[fname].append((t1 - t0) * 1000.0)
                    ser_freq_end = read_cpu_freq_mhz()

                    # SER-02 block (decoupled read-only interleaved, warm or cold cache)
                    deser_freq_start = read_cpu_freq_mhz()
                    fadvise_used = False
                    for it in range(total_iters):
                        for fname in _interleaved_driver_order(driver_names, it + 100, seed):
                            drv = drivers[fname]
                            read_src = prepared_files_a[fname] if mode_name == "mode_a_raw" else prepared_files_b[fname]
                            if cache_mode == "cold":
                                fadvise_used = _advise_drop_page_cache(read_src) or fadvise_used
                            gc.collect()
                            t2 = time.perf_counter()
                            if mode_name == "mode_a_raw":
                                _ = drv.read_mode_a(read_src, dataset.fields)
                            else:
                                _ = drv.read_mode_b(read_src, dataset.fields)
                            t3 = time.perf_counter()
                            if it >= warmup_runs:
                                deser_samples[fname].append((t3 - t2) * 1000.0)
                    deser_freq_end = read_cpu_freq_mhz()

                    for fname in driver_names:
                        drv = drivers[fname]
                        rt_ok, rt_msg = rt_status[fname]
                        for tid, mname, samples, f_s, f_e, extra_tag in (
                            (test_prefix or "SER-01", "serialize_latency_ms", ser_samples[fname], ser_freq_start, ser_freq_end, ""),
                            (
                                test_prefix or "SER-02",
                                "deserialize_latency_ms",
                                deser_samples[fname],
                                deser_freq_start,
                                deser_freq_end,
                                f"cache={cache_mode}" + ("(fadvise)" if (cache_mode == "cold" and fadvise_used) else ""),
                            ),
                        ):
                            st = compute_distribution_stats(samples)
                            status_str, reasons = evaluate_validity_gates(
                                test_id=tid,
                                roundtrip_verified=rt_ok,
                                lossy_allowed=drv.capabilities.lossy_types,
                                mode=mode_name,
                                parity_enforced=True,
                                cv_iqr_ratio=st["cv_iqr_ratio"],
                                is_termux_or_arm64=is_termux_or_arm64,
                                cpu_freq_start_mhz=f_s,
                                cpu_freq_end_mhz=f_e,
                                mount_device_ids=mount_ids,
                            )
                            parts = [p for p in (extra_tag, "; ".join(reasons), "" if rt_ok else rt_msg) if p]
                            _append_result_row(
                                results_doc,
                                run_id=run_id,
                                test_id=tid,
                                format_name=fname,
                                track=drv.capabilities.track,
                                impl_tier=drv.capabilities.impl_tier,
                                mode=mode_name,
                                scale_rows=scale,
                                dataset_profile=profile,
                                metric_name=mname,
                                metric_unit="ms",
                                stats=st,
                                roundtrip_verified=rt_ok,
                                validity_status=status_str,
                                notes="; ".join(parts),
                            )

                # For flat profile only: SER-05, MEM-01, MUT-01
                if profile == "flat":
                    # 3. SER-05: Point-Lookup Latency (warm in-memory & SQLite warm-connection indexed)
                    rng_ids = random.Random(seed + 505)
                    probe_ids = [
                        dataset.rows[rng_ids.randrange(scale)][0]
                        for _ in range(min(50, scale))
                    ]
                    pk_col = dataset.fields[0][0]
                    for fname in driver_names:
                        drv = drivers[fname]
                        rt_ok, rt_msg = rt_status[fname]
                        lookup_us_samples: List[float] = []
                        lk_freq_start = read_cpu_freq_mhz()
                        if isinstance(drv, SQLiteDriver):
                            conn = drv.open_connection(prepared_files_a[fname])
                            try:
                                for it in range(warmup_runs + trial_runs):
                                    gc.collect()
                                    t0 = time.perf_counter()
                                    for pid in probe_ids:
                                        _ = drv.lookup_by_id_on_conn(conn, pk_col, pid)
                                    t1 = time.perf_counter()
                                    if it >= warmup_runs:
                                        lookup_us_samples.append(((t1 - t0) * 1_000_000.0) / len(probe_ids))
                            finally:
                                conn.close()
                        else:
                            loaded = drv.read_mode_a(prepared_files_a[fname], dataset.fields)
                            for it in range(warmup_runs + trial_runs):
                                gc.collect()
                                t0 = time.perf_counter()
                                for pid in probe_ids:
                                    _ = drv.lookup_by_id_warm(loaded, pid)
                                t1 = time.perf_counter()
                                if it >= warmup_runs:
                                    lookup_us_samples.append(((t1 - t0) * 1_000_000.0) / len(probe_ids))
                        lk_freq_end = read_cpu_freq_mhz()
                        st = compute_distribution_stats(lookup_us_samples)
                        status_str, reasons = evaluate_validity_gates(
                            test_id="SER-05",
                            roundtrip_verified=rt_ok,
                            lossy_allowed=drv.capabilities.lossy_types,
                            mode="mode_a_raw",
                            parity_enforced=True,
                            cv_iqr_ratio=st["cv_iqr_ratio"],
                            is_termux_or_arm64=is_termux_or_arm64,
                            cpu_freq_start_mhz=lk_freq_start,
                            cpu_freq_end_mhz=lk_freq_end,
                            mount_device_ids=mount_ids,
                        )
                        note_tag = "indexed_btree_warm_conn" if isinstance(drv, SQLiteDriver) else "warm_linear_scan"
                        full_note = f"{note_tag}; {'; '.join(reasons)}" if reasons else note_tag
                        _append_result_row(
                            results_doc,
                            run_id=run_id,
                            test_id="SER-05",
                            format_name=fname,
                            track=drv.capabilities.track,
                            impl_tier=drv.capabilities.impl_tier,
                            mode="mode_a_raw",
                            scale_rows=scale,
                            dataset_profile=profile,
                            metric_name="point_lookup_latency_us",
                            metric_unit="us/lookup",
                            stats=st,
                            roundtrip_verified=rt_ok,
                            validity_status=status_str,
                            notes=full_note,
                        )

                    # 4. MEM-01: Isolated Subprocess Peak RSS Delta (primary) + Heap Peak (secondary)
                    mem_trials = max(3, min(trial_runs, 5))
                    for fname in driver_names:
                        drv = drivers[fname]
                        rt_ok, rt_msg = rt_status[fname]
                        rss_samples: List[float] = []
                        heap_samples: List[float] = []
                        mem_freq_start = read_cpu_freq_mhz()
                        for _ in range(mem_trials):
                            mem_res = _measure_memory_subprocess(
                                fname,
                                prepared_files_a[fname],
                                dataset.fields,
                                "mode_a_raw",
                            )
                            rss_samples.append(mem_res["rss_delta_mb"])
                            heap_samples.append(mem_res["peak_heap_mb"])
                        mem_freq_end = read_cpu_freq_mhz()

                        for mname, samples in (
                            ("parse_rss_delta_mb", rss_samples),
                            ("parse_peak_heap_mb", heap_samples),
                        ):
                            st = compute_distribution_stats(samples)
                            status_str, reasons = evaluate_validity_gates(
                                test_id="MEM-01",
                                roundtrip_verified=rt_ok,
                                lossy_allowed=drv.capabilities.lossy_types,
                                mode="mode_memory",
                                parity_enforced=True,
                                cv_iqr_ratio=st["cv_iqr_ratio"],
                                is_termux_or_arm64=is_termux_or_arm64,
                                cpu_freq_start_mhz=mem_freq_start,
                                cpu_freq_end_mhz=mem_freq_end,
                                mount_device_ids=mount_ids,
                                ran_in_isolated_subprocess=True,
                            )
                            note = f"subprocess_isolated(n={mem_trials})"
                            if reasons:
                                note = f"{note}; {'; '.join(reasons)}"
                            _append_result_row(
                                results_doc,
                                run_id=run_id,
                                test_id="MEM-01",
                                format_name=fname,
                                track=drv.capabilities.track,
                                impl_tier=drv.capabilities.impl_tier,
                                mode="mode_memory",
                                scale_rows=scale,
                                dataset_profile=profile,
                                metric_name=mname,
                                metric_unit="MB",
                                stats=st,
                                roundtrip_verified=rt_ok,
                                validity_status=status_str,
                                notes=note,
                            )

                    # 5. MUT-01: Single-Record Append Latency (Mode B Durable)
                    extra_row = (
                        "rec-append-01",
                        "node_append",
                        "compute",
                        "active",
                        88.5,
                        42,
                        True,
                        "2026-12-06T22:00:00Z",
                    )
                    for fname in driver_names:
                        drv = drivers[fname]
                        rt_ok, rt_msg = rt_status[fname]
                        append_samples: List[float] = []
                        mut_freq_start = read_cpu_freq_mhz()
                        for it in range(warmup_runs + trial_runs):
                            target = work_dir / f"mut_{scale}_{fname}_{it}{drv.capabilities.file_ext}"
                            shutil.copy2(prepared_files_b[fname], target)
                            gc.collect()
                            t0 = time.perf_counter()
                            drv.append_one(target, dataset.fields, extra_row, durable_mode_b=True)
                            t1 = time.perf_counter()
                            if it >= warmup_runs:
                                append_samples.append((t1 - t0) * 1000.0)
                        mut_freq_end = read_cpu_freq_mhz()
                        st = compute_distribution_stats(append_samples)
                        status_str, reasons = evaluate_validity_gates(
                            test_id="MUT-01",
                            roundtrip_verified=rt_ok,
                            lossy_allowed=drv.capabilities.lossy_types,
                            mode="mode_b_validated",
                            parity_enforced=True,
                            cv_iqr_ratio=st["cv_iqr_ratio"],
                            is_termux_or_arm64=is_termux_or_arm64,
                            cpu_freq_start_mhz=mut_freq_start,
                            cpu_freq_end_mhz=mut_freq_end,
                            mount_device_ids=mount_ids,
                        )
                        strat = "O(1)_append" if drv.capabilities.is_append_o1 else "O(N)_rewrite"
                        full_note = f"{strat}; {'; '.join(reasons)}" if reasons else strat
                        _append_result_row(
                            results_doc,
                            run_id=run_id,
                            test_id="MUT-01",
                            format_name=fname,
                            track=drv.capabilities.track,
                            impl_tier=drv.capabilities.impl_tier,
                            mode="mode_b_validated",
                            scale_rows=scale,
                            dataset_profile=profile,
                            metric_name="append_durable_latency_ms",
                            metric_unit="ms",
                            stats=st,
                            roundtrip_verified=rt_ok,
                            validity_status=status_str,
                            notes=full_note,
                        )

    freq_end = read_cpu_freq_mhz()
    meta_dict = collect_environment_metadata(
        run_id=run_id,
        work_dir=output_dir,
        bejson_core_version=_detect_bejson_core_version(),
        optional_drivers=get_detected_optional_drivers(),
        random_seed=seed,
        warmup_runs=warmup_runs,
        trial_runs=trial_runs,
        row_scales=row_scales,
        cache_mode=cache_mode,
        cpu_freq_start_mhz=freq_start,
        cpu_freq_end_mhz=freq_end,
    )
    meta_doc = create_run_metadata_document()
    ordered_meta = [meta_dict[fname] for fname, _ in RUN_METADATA_FIELD_SPECS]
    bejson_core_add_record_105(meta_doc, ordered_meta)

    meta_val = validate_metadata_document(meta_doc)
    res_val = validate_results_document(results_doc)

    meta_path = output_dir / "run_metadata.105a.bejson"
    res_path = output_dir / "benchmark_results.105a.bejson"

    for target_path, payload_doc in ((meta_path, meta_doc), (res_path, results_doc)):
        lock = ResilientPIDLock(str(target_path), timeout_seconds=10)
        if not lock.acquire():
            raise MetricsLibraryError(
                f"Timed out acquiring ResilientPIDLock for {target_path}",
                error_code=E_METRICS_LOCK_TIMEOUT,
            )
        try:
            bejson_core_atomic_write(str(target_path), payload_doc)
        finally:
            lock.release()

    return {
        "run_id": run_id,
        "metadata_file": str(meta_path),
        "results_file": str(res_path),
        "metadata_validation": meta_val,
        "results_validation": res_val,
    }
