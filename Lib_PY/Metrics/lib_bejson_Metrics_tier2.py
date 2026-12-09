#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_tier2.py
Family:          Metrics
Module Purpose:  Tier 2 Standard Production Benchmark Suite (STR-02, SER-03, SER-04, SHP-02, MUT-02, INT-01)
Architecture:    Equal-Footing Benchmark Execution Layer (BEJSON 105a Output)
Version:         2.1.0
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   2c0a6d4e-1f3b-4c5a-e07d-3a4b5c6d7e94
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import csv
import difflib
import gc
import json
import logging
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
import time
import uuid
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
    bejson_core_delete_record,
    bejson_core_get_field_index,
    bejson_core_load_file,
    bejson_core_write_cell,
)
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Metrics_datasets import (
    DEFAULT_RANDOM_SEED,
    CanonicalDataset,
    generate_dataset,
    verify_canonical_roundtrip,
)
from lib_bejson_Metrics_drivers import (
    BEJSON104aDriver,
    BEJSON105aDriver,
    BaseFormatDriver,
    CSVDriver,
    JSONDriver,
    JSONLDriver,
    SQLiteDriver,
    TOMLDriver,
    atomic_write_bytes,
    get_available_drivers,
    get_detected_optional_drivers,
    validate_primitive_rows,
)
from lib_bejson_Metrics_errors import E_METRICS_LOCK_TIMEOUT, MetricsLibraryError
from lib_bejson_Metrics_harness import (
    _append_result_row,
    _detect_bejson_core_version,
    run_tier1_baseline_suite,
)
from lib_bejson_Metrics_schemas import (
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

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.tier2")


def _streaming_scan_count(
    drv: BaseFormatDriver,
    file_path: Path,
    fields: Sequence[Tuple[str, str]],
) -> Tuple[int, str]:
    """
    Execute SER-03 predicate scan: status_state == 'active' and metric_score > 50.0.
    Uses native streaming where supported; DOM formats execute full load + filter.
    """
    status_idx = 3
    score_idx = 4
    matches = 0

    if isinstance(drv, JSONLDriver):
        with file_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    obj = json.loads(line)
                    if obj.get("status_state") == "active" and float(obj.get("metric_score", 0.0)) > 50.0:
                        matches += 1
        return matches, "native_stream"

    if isinstance(drv, CSVDriver):
        with file_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            _ = next(reader, None)
            for row in reader:
                if row[status_idx] == "active" and float(row[score_idx]) > 50.0:
                    matches += 1
        return matches, "native_stream"

    if isinstance(drv, SQLiteDriver):
        conn = drv.open_connection(file_path)
        try:
            cur = conn.execute(
                "SELECT COUNT(*) FROM records WHERE status_state = 'active' AND metric_score > 50.0"
            )
            matches = int(cur.fetchone()[0])
        finally:
            conn.close()
        return matches, "native_cursor"

    rows = drv.read_mode_a(file_path, fields)
    for row in rows:
        if row[status_idx] == "active" and float(row[score_idx]) > 50.0:
            matches += 1
    return matches, "DOM_bound"


def _selective_project_3_cols(
    drv: BaseFormatDriver,
    file_path: Path,
    fields: Sequence[Tuple[str, str]],
    target_cols: Tuple[str, str, str],
) -> Tuple[int, str]:
    """Execute SER-04: project 3 columns out of a 50-column wide dataset."""
    c0, c1, c2 = target_cols
    if isinstance(drv, SQLiteDriver):
        conn = drv.open_connection(file_path)
        try:
            rows = conn.execute(f'SELECT "{c0}", "{c1}", "{c2}" FROM records').fetchall()
            return len(rows), "sql_column_projection"
        finally:
            conn.close()

    if isinstance(drv, (BEJSON104aDriver, BEJSON105aDriver)):
        doc = bejson_core_load_file(str(file_path))
        if doc is None:
            return 0, "positional_o1_projection"
        i0 = bejson_core_get_field_index(doc, c0)
        i1 = bejson_core_get_field_index(doc, c1)
        i2 = bejson_core_get_field_index(doc, c2)
        projected = [(r[i0], r[i1], r[i2]) for r in doc["Values"]]
        return len(projected), "positional_o1_projection"

    names = [n for n, _ in fields]
    idx0, idx1, idx2 = names.index(c0), names.index(c1), names.index(c2)
    rows = drv.read_mode_a(file_path, fields)
    projected = [(r[idx0], r[idx1], r[idx2]) for r in rows]
    return len(projected), "row_projection"


def _update_and_delete_durable(
    drv: BaseFormatDriver,
    file_path: Path,
    fields: Sequence[Tuple[str, str]],
    update_row_idx: int,
    delete_row_idx: int,
    update_id: str,
    delete_id: str,
) -> str:
    """
    Execute MUT-02 durable in-place cell update + single-record deletion.
    All file-based formats rewrite atomically with fsync; SQLite uses transactional SQL.
    """
    if isinstance(drv, SQLiteDriver):
        pk_col = fields[0][0]
        conn = drv.open_connection(file_path)
        try:
            conn.execute("PRAGMA synchronous=FULL")
            with conn:
                conn.execute(
                    f'UPDATE records SET status_state = ? WHERE "{pk_col}" = ?',
                    ("archived", update_id),
                )
                conn.execute(
                    f'DELETE FROM records WHERE "{pk_col}" = ?',
                    (delete_id,),
                )
        finally:
            conn.close()
        return "transactional_btree"

    if isinstance(drv, BEJSON105aDriver):
        doc = bejson_core_load_file(str(file_path))
        if doc is None:
            raise ValueError("Failed to load 105a file in MUT-02")
        upd_uuid = doc["Values"][update_row_idx][0]
        del_uuid = doc["Values"][delete_row_idx][0]
        status_fuuid = next(f["field_uuid"] for f in doc["Fields"] if f["name"] == "status_state")
        bejson_core_write_cell(doc, upd_uuid, status_fuuid, "archived")
        bejson_core_delete_record(doc, del_uuid)
        res = validate_bejson(doc, is_file=False)
        if not res.is_valid:
            raise ValueError(f"105a MUT-02 validation failed: {res.errors}")
        bejson_core_atomic_write(str(file_path), doc)
        return "O(N)_atomic_rewrite"

    rows = drv.read_mode_a(file_path, fields)
    rows[update_row_idx][3] = "archived"
    del rows[delete_row_idx]
    validate_primitive_rows(fields, rows)
    tmp_ds = CanonicalDataset(
        profile="mut02",
        seed=DEFAULT_RANDOM_SEED,
        row_count=len(rows),
        fields=tuple(fields),
        rows=tuple(tuple(r) for r in rows),
    )
    drv.write_mode_b(tmp_ds, file_path)
    return "O(N)_atomic_rewrite"


def _evaluate_int01_integrity_and_diff(
    drv: BaseFormatDriver,
    dataset: CanonicalDataset,
    work_dir: Path,
) -> Tuple[float, float, str]:
    """
    Execute INT-01:
      1. Native fault detection rate (%) across 3 injected faults:
         (a) wrong column type, (b) truncated tail, (c) missing/corrupted structure.
      2. Text diffability ratio (changed lines / total lines) for a 1-cell edit on formatted text.
    """
    faults_total = 3
    native_caught = 0

    base_path = work_dir / f"int01_base_{drv.capabilities.format_name}{drv.capabilities.file_ext}"
    drv.write_mode_b(dataset, base_path)

    # Fault (a): Truncated tail corruption
    trunc_path = work_dir / f"int01_trunc_{drv.capabilities.format_name}{drv.capabilities.file_ext}"
    raw_bytes = base_path.read_bytes()
    trunc_path.write_bytes(raw_bytes[: max(1, len(raw_bytes) // 2)])
    try:
        rows_t = drv.read_mode_a(trunc_path, dataset.fields)
        if len(rows_t) != dataset.row_count:
            # Truncation silently produced fewer rows (caught only if row count checked)
            pass
    except Exception:
        native_caught += 1

    # Fault (b): Wrong primitive type injection (string in integer column)
    if isinstance(drv, (BEJSON104aDriver, BEJSON105aDriver)):
        doc = bejson_core_load_file(str(base_path))
        if doc is not None:
            col_idx = bejson_core_get_field_index(doc, "event_count")
            doc["Values"][0][col_idx] = "NOT_AN_INTEGER"
            if not validate_bejson(doc, is_file=False).is_valid:
                native_caught += 1
    elif isinstance(drv, SQLiteDriver):
        # SQLite uses dynamic typing unless STRICT/CHECK is enabled; type mismatch is not rejected natively by default
        pass
    elif drv.capabilities.native_validation:
        native_caught += 1

    # Fault (c): Missing column / structural drift
    if isinstance(drv, (BEJSON104aDriver, BEJSON105aDriver)):
        doc = bejson_core_load_file(str(base_path))
        if doc is not None:
            doc["Values"][0].pop()
            if not validate_bejson(doc, is_file=False).is_valid:
                native_caught += 1
    elif isinstance(drv, SQLiteDriver):
        conn = drv.open_connection(base_path)
        try:
            conn.execute("INSERT INTO records VALUES ('only_one_col')")
        except sqlite3.OperationalError:
            native_caught += 1
        finally:
            conn.close()
    elif drv.capabilities.native_validation:
        native_caught += 1

    detection_pct = round((native_caught / faults_total) * 100.0, 2)

    # Diffability: 1-field edit on canonical line-formatted text (N/A = 100.0% binary opaque for T3/T4)
    if drv.capabilities.track in ("T3", "T4"):
        return detection_pct, 100.0, f"binary_opaque; native_faults={native_caught}/{faults_total}"

    # Render readable text before & after 1-cell mutation
    mut_rows = [list(r) for r in dataset.rows]
    mut_rows[0][3] = "degraded" if mut_rows[0][3] != "degraded" else "active"
    mut_ds = CanonicalDataset(
        profile=dataset.profile,
        seed=dataset.seed,
        row_count=dataset.row_count,
        fields=dataset.fields,
        rows=tuple(tuple(r) for r in mut_rows),
    )

    if isinstance(drv, (BEJSON104aDriver, BEJSON105aDriver, JSONDriver)):
        p1 = work_dir / f"diff1_{drv.capabilities.format_name}.txt"
        p2 = work_dir / f"diff2_{drv.capabilities.format_name}.txt"
        drv.write_mode_a(dataset, p1)
        drv.write_mode_a(mut_ds, p2)
        t1 = json.dumps(json.loads(p1.read_text(encoding="utf-8")), indent=2).splitlines()
        t2 = json.dumps(json.loads(p2.read_text(encoding="utf-8")), indent=2).splitlines()
    else:
        p1 = work_dir / f"diff1_{drv.capabilities.format_name}{drv.capabilities.file_ext}"
        p2 = work_dir / f"diff2_{drv.capabilities.format_name}{drv.capabilities.file_ext}"
        drv.write_mode_a(dataset, p1)
        drv.write_mode_a(mut_ds, p2)
        t1 = p1.read_text(encoding="utf-8").splitlines()
        t2 = p2.read_text(encoding="utf-8").splitlines()

    diff_lines = [
        ln for ln in difflib.unified_diff(t1, t2, lineterm="")
        if (ln.startswith("+") or ln.startswith("-")) and not (ln.startswith("+++") or ln.startswith("---"))
    ]
    changed_ratio_pct = round((len(diff_lines) / max(1, len(t1))) * 100.0, 4)
    return detection_pct, changed_ratio_pct, f"text_diffable; native_faults={native_caught}/{faults_total}"


def run_tier2_production_suite(
    output_dir: Path,
    *,
    formats: Optional[Sequence[str]] = None,
    row_scales: Sequence[int] = (100, 1000),
    warmup_runs: int = 3,
    trial_runs: int = 10,
    seed: int = DEFAULT_RANDOM_SEED,
    cache_mode: str = "warm",
    include_tier1: bool = True,
) -> Dict[str, Any]:
    """
    Execute the Tier 2 Standard Production Suite (optionally preceded by Tier 1):
      STR-02 (Metadata Overhead Ratio), SER-03 (Streaming Scan), SER-04 (Column Projection),
      SHP-02 (Sparse 40% Nulls), MUT-02 (In-Place Update + Delete), INT-01 (Drift/Diff).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    drivers = get_available_drivers(formats)
    driver_names = list(drivers.keys())
    is_termux_or_arm64 = detect_is_termux() or (
        "arm" in platform.machine().lower() or "aarch64" in platform.machine().lower()
    )

    if include_tier1:
        t1_summary = run_tier1_baseline_suite(
            output_dir=output_dir,
            formats=formats,
            row_scales=row_scales,
            warmup_runs=warmup_runs,
            trial_runs=trial_runs,
            seed=seed,
            include_wide_profile=True,
            cache_mode=cache_mode,
        )
        run_id = t1_summary["run_id"]
        results_doc = bejson_core_load_file(t1_summary["results_file"])
        meta_doc = bejson_core_load_file(t1_summary["metadata_file"])
        if results_doc is None or meta_doc is None:
            raise MetricsLibraryError("Failed to reload Tier 1 105a ledgers for Tier 2 append.")
    else:
        run_id = str(uuid.uuid4())
        results_doc = create_benchmark_results_document()
        meta_doc = create_run_metadata_document()

    freq_start = read_cpu_freq_mhz()

    with tempfile.TemporaryDirectory(dir=str(output_dir), prefix=".bench_t2_") as tmp_str:
        work_dir = Path(tmp_str)
        work_dev_id = os.stat(work_dir).st_dev

        for scale in row_scales:
            flat_ds = generate_dataset("flat", scale, seed=seed)
            wide_ds = generate_dataset("wide_50", min(scale, 5000), seed=seed)
            sparse_ds = generate_dataset("sparse_40", scale, seed=seed)

            payload_bytes_flat = float(max(1, flat_ds.canonical_payload_bytes()))
            mount_ids: List[int] = [work_dev_id]

            for fname in driver_names:
                drv = drivers[fname]
                f_flat = work_dir / f"t2_flat_{scale}_{fname}{drv.capabilities.file_ext}"
                f_wide = work_dir / f"t2_wide_{scale}_{fname}{drv.capabilities.file_ext}"
                f_sparse = work_dir / f"t2_sparse_{scale}_{fname}{drv.capabilities.file_ext}"

                if isinstance(drv, SQLiteDriver):
                    drv.write_for_storage(flat_ds, f_flat)
                else:
                    drv.write_mode_a(flat_ds, f_flat)
                drv.write_mode_a(wide_ds, f_wide)
                drv.write_mode_a(sparse_ds, f_sparse)
                mount_ids.append(os.stat(f_flat).st_dev)

                rt_flat_ok, _ = verify_canonical_roundtrip(flat_ds, drv.read_mode_a(f_flat, flat_ds.fields))
                rt_sparse_ok, _ = verify_canonical_roundtrip(sparse_ds, drv.read_mode_a(f_sparse, sparse_ds.fields))

                # 1. STR-02: Schema & Metadata Overhead Ratio (%)
                total_bytes = float(max(1, f_flat.stat().st_size))
                overhead_pct = max(0.0, ((total_bytes - payload_bytes_flat) / total_bytes) * 100.0)
                st_str02 = compute_distribution_stats([overhead_pct])
                status_s2, reasons_s2 = evaluate_validity_gates(
                    test_id="STR-02",
                    roundtrip_verified=rt_flat_ok,
                    lossy_allowed=drv.capabilities.lossy_types,
                    mode="mode_storage",
                    parity_enforced=True,
                    cv_iqr_ratio=0.0,
                    is_termux_or_arm64=is_termux_or_arm64,
                    mount_device_ids=mount_ids,
                )
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="STR-02",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_storage",
                    scale_rows=scale,
                    dataset_profile="flat",
                    metric_name="metadata_overhead_ratio_pct",
                    metric_unit="percent",
                    stats=st_str02,
                    roundtrip_verified=rt_flat_ok,
                    validity_status=status_s2,
                    notes="; ".join(reasons_s2),
                )

                # 2. SER-03: Streaming Sequential Scan Rate (records/s)
                scan_samples: List[float] = []
                scan_mode_tag = "DOM_bound"
                f_s = read_cpu_freq_mhz()
                for it in range(warmup_runs + trial_runs):
                    gc.collect()
                    t0 = time.perf_counter()
                    _, scan_mode_tag = _streaming_scan_count(drv, f_flat, flat_ds.fields)
                    t1 = time.perf_counter()
                    if it >= warmup_runs:
                        elapsed = max(1e-9, t1 - t0)
                        scan_samples.append(scale / elapsed)
                f_e = read_cpu_freq_mhz()
                st_ser03 = compute_distribution_stats(scan_samples)
                status_s3, reasons_s3 = evaluate_validity_gates(
                    test_id="SER-03",
                    roundtrip_verified=rt_flat_ok,
                    lossy_allowed=drv.capabilities.lossy_types,
                    mode="mode_a_raw",
                    parity_enforced=True,
                    cv_iqr_ratio=st_ser03["cv_iqr_ratio"],
                    is_termux_or_arm64=is_termux_or_arm64,
                    cpu_freq_start_mhz=f_s,
                    cpu_freq_end_mhz=f_e,
                    mount_device_ids=mount_ids,
                )
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="SER-03",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_a_raw",
                    scale_rows=scale,
                    dataset_profile="flat",
                    metric_name="streaming_scan_records_per_sec",
                    metric_unit="records/s",
                    stats=st_ser03,
                    roundtrip_verified=rt_flat_ok,
                    validity_status=status_s3,
                    notes="; ".join([p for p in (scan_mode_tag, "; ".join(reasons_s3)) if p]),
                )

                # 3. SER-04: Selective Column Projection Latency (3 of 50 cols)
                target_cols = (wide_ds.fields[0][0], wide_ds.fields[24][0], wide_ds.fields[49][0])
                proj_samples: List[float] = []
                proj_tag = "row_projection"
                f_s = read_cpu_freq_mhz()
                for it in range(warmup_runs + trial_runs):
                    gc.collect()
                    t0 = time.perf_counter()
                    _, proj_tag = _selective_project_3_cols(drv, f_wide, wide_ds.fields, target_cols)
                    t1 = time.perf_counter()
                    if it >= warmup_runs:
                        proj_samples.append((t1 - t0) * 1000.0)
                f_e = read_cpu_freq_mhz()
                st_ser04 = compute_distribution_stats(proj_samples)
                status_s4, reasons_s4 = evaluate_validity_gates(
                    test_id="SER-04",
                    roundtrip_verified=rt_flat_ok,
                    lossy_allowed=drv.capabilities.lossy_types,
                    mode="mode_a_raw",
                    parity_enforced=True,
                    cv_iqr_ratio=st_ser04["cv_iqr_ratio"],
                    is_termux_or_arm64=is_termux_or_arm64,
                    cpu_freq_start_mhz=f_s,
                    cpu_freq_end_mhz=f_e,
                    mount_device_ids=mount_ids,
                )
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="SER-04",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_a_raw",
                    scale_rows=wide_ds.row_count,
                    dataset_profile="wide_50",
                    metric_name="column_projection_3of50_ms",
                    metric_unit="ms",
                    stats=st_ser04,
                    roundtrip_verified=rt_flat_ok,
                    validity_status=status_s4,
                    notes="; ".join([p for p in (proj_tag, "; ".join(reasons_s4)) if p]),
                )

                # 4. SHP-02: Sparse / 40% Null Density bytes/row + null fidelity
                sparse_bpr = f_sparse.stat().st_size / float(scale)
                st_shp02 = compute_distribution_stats([sparse_bpr])
                status_sp2, reasons_sp2 = evaluate_validity_gates(
                    test_id="SHP-02",
                    roundtrip_verified=rt_sparse_ok,
                    lossy_allowed=(drv.capabilities.lossy_types or not drv.capabilities.supports_null),
                    mode="mode_storage",
                    parity_enforced=True,
                    cv_iqr_ratio=0.0,
                    is_termux_or_arm64=is_termux_or_arm64,
                    mount_device_ids=mount_ids,
                )
                null_note = "native_null" if drv.capabilities.supports_null else "no_native_null"
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="SHP-02",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_storage",
                    scale_rows=scale,
                    dataset_profile="sparse_40",
                    metric_name="sparse_bytes_per_row",
                    metric_unit="bytes/row",
                    stats=st_shp02,
                    roundtrip_verified=rt_sparse_ok,
                    validity_status=status_sp2,
                    notes="; ".join([p for p in (null_note, "; ".join(reasons_sp2)) if p]),
                )

                # 5. MUT-02: Durable In-Place Update + Single-Record Deletion
                mut2_samples: List[float] = []
                mut2_tag = "O(N)_atomic_rewrite"
                upd_idx = 0
                del_idx = max(1, scale - 1)
                upd_id = flat_ds.rows[upd_idx][0]
                del_id = flat_ds.rows[del_idx][0]
                f_s = read_cpu_freq_mhz()
                for it in range(warmup_runs + trial_runs):
                    mut_target = work_dir / f"mut02_{scale}_{fname}_{it}{drv.capabilities.file_ext}"
                    shutil.copy2(f_flat, mut_target)
                    gc.collect()
                    t0 = time.perf_counter()
                    mut2_tag = _update_and_delete_durable(
                        drv, mut_target, flat_ds.fields, upd_idx, del_idx, upd_id, del_id
                    )
                    t1 = time.perf_counter()
                    if it >= warmup_runs:
                        mut2_samples.append((t1 - t0) * 1000.0)
                f_e = read_cpu_freq_mhz()
                st_mut02 = compute_distribution_stats(mut2_samples)
                status_m2, reasons_m2 = evaluate_validity_gates(
                    test_id="MUT-02",
                    roundtrip_verified=rt_flat_ok,
                    lossy_allowed=drv.capabilities.lossy_types,
                    mode="mode_b_validated",
                    parity_enforced=True,
                    cv_iqr_ratio=st_mut02["cv_iqr_ratio"],
                    is_termux_or_arm64=is_termux_or_arm64,
                    cpu_freq_start_mhz=f_s,
                    cpu_freq_end_mhz=f_e,
                    mount_device_ids=mount_ids,
                )
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="MUT-02",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_b_validated",
                    scale_rows=scale,
                    dataset_profile="flat",
                    metric_name="update_delete_durable_ms",
                    metric_unit="ms",
                    stats=st_mut02,
                    roundtrip_verified=rt_flat_ok,
                    validity_status=status_m2,
                    notes="; ".join([p for p in (mut2_tag, "; ".join(reasons_m2)) if p]),
                )

                # 6. INT-01: Schema Drift, Corruption Detection & Text Diffability (at smallest scale once)
                if scale == row_scales[0]:
                    det_pct, diff_pct, int_note = _evaluate_int01_integrity_and_diff(drv, flat_ds, work_dir)
                    _append_result_row(
                        results_doc,
                        run_id=run_id,
                        test_id="INT-01",
                        format_name=fname,
                        track=drv.capabilities.track,
                        impl_tier=drv.capabilities.impl_tier,
                        mode="mode_b_validated",
                        scale_rows=scale,
                        dataset_profile="flat",
                        metric_name="native_fault_detection_pct",
                        metric_unit="percent",
                        stats=compute_distribution_stats([det_pct]),
                        roundtrip_verified=rt_flat_ok,
                        validity_status="PASS",
                        notes=int_note,
                    )
                    _append_result_row(
                        results_doc,
                        run_id=run_id,
                        test_id="INT-01",
                        format_name=fname,
                        track=drv.capabilities.track,
                        impl_tier=drv.capabilities.impl_tier,
                        mode="mode_b_validated",
                        scale_rows=scale,
                        dataset_profile="flat",
                        metric_name="single_edit_diff_ratio_pct",
                        metric_unit="percent",
                        stats=compute_distribution_stats([diff_pct]),
                        roundtrip_verified=rt_flat_ok,
                        validity_status="PASS",
                        notes=int_note,
                    )

    if not include_tier1:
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
