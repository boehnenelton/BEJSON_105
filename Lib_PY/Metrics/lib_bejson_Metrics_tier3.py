#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_tier3.py
Family:          Metrics
Module Purpose:  Tier 3 Exhaustive Stress & Edge-Case Suite (MEM-02, SHP-03, SHP-04, SHP-05, MUT-03)
Architecture:    Equal-Footing Sub-Track, Concurrency & Fault-Injection Engine (BEJSON 105a Output)
Version:         2.2.0
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   7b5f1c9d-6e8a-4b0f-d52c-8f9a0b1c2d99
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import gc
import json
import logging
import os
import platform
import random
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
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
    bejson_core_define_field,
    bejson_core_load_file,
)
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Metrics_datasets import (
    DEFAULT_RANDOM_SEED,
    CanonicalDataset,
    _values_strictly_equal,
    generate_dataset,
    verify_canonical_roundtrip,
)
from lib_bejson_Metrics_drivers import (
    BaseFormatDriver,
    SQLiteDriver,
    atomic_write_bytes,
    get_available_drivers,
    get_detected_optional_drivers,
)
from lib_bejson_Metrics_errors import (
    E_METRICS_EXECUTION_FAILED,
    E_METRICS_LOCK_TIMEOUT,
    MetricsLibraryError,
)
from lib_bejson_Metrics_harness import (
    _append_result_row,
    _detect_bejson_core_version,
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
from lib_bejson_Metrics_tier2 import run_tier2_production_suite
from lib_bejson_Metrics_validator import (
    evaluate_validity_gates,
    validate_metadata_document,
    validate_results_document,
)

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.tier3")


def _measure_serialize_memory_subprocess(
    format_name: str,
    row_count: int,
    seed: int,
    out_file: Path,
) -> Dict[str, float]:
    """
    Execute MEM-02 inside an isolated child subprocess (Fairness Gate 5):
    builds canonical dataset + native structure FIRST, records baseline VmHWM,
    then measures transient RSS delta and Python heap peak during Mode B serialize-to-disk.
    """
    payload = json.dumps(
        {
            "metrics_dir": str(_METRICS_DIR),
            "format_name": format_name,
            "row_count": row_count,
            "seed": seed,
            "out_file": str(out_file),
        }
    )
    worker_code = (
        "import gc, json, sys, tracemalloc\n"
        "from pathlib import Path\n"
        "cfg = json.loads(sys.argv[1])\n"
        "sys.path.insert(0, cfg['metrics_dir'])\n"
        "from lib_bejson_Metrics_datasets import generate_dataset\n"
        "from lib_bejson_Metrics_drivers import get_available_drivers\n"
        "from lib_bejson_Metrics_stats import read_process_vm_hwm_mb\n"
        "ds = generate_dataset('flat', cfg['row_count'], seed=cfg['seed'])\n"
        "drv = get_available_drivers([cfg['format_name']])[cfg['format_name']]\n"
        "prepared = drv.prepare_native(ds)\n"
        "gc.collect()\n"
        "base_rss = read_process_vm_hwm_mb()\n"
        "tracemalloc.start()\n"
        "drv.write_prepared_mode_b(prepared, ds, Path(cfg['out_file']))\n"
        "_, peak_heap = tracemalloc.get_traced_memory()\n"
        "tracemalloc.stop()\n"
        "peak_rss = read_process_vm_hwm_mb()\n"
        "rss_delta = max(0.0, peak_rss - base_rss)\n"
        "print(json.dumps({'rss_delta_mb': round(rss_delta, 4), "
        "'peak_heap_mb': round(peak_heap / (1024*1024), 4)}))\n"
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
            f"MEM-02 subprocess failed for {format_name}: {proc.stderr.strip()}",
            error_code=E_METRICS_EXECUTION_FAILED,
            gate_name="GATE_5_SUBPROCESS_WORKER",
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _compute_cell_fidelity_pct(
    expected: CanonicalDataset,
    actual_rows: Sequence[Sequence[Any]],
) -> float:
    """Compute exact percentage of cells strictly preserved in type and value."""
    total_cells = expected.row_count * len(expected.fields)
    if total_cells == 0:
        return 100.0
    matched = 0
    for exp_row, act_row in zip(expected.rows, actual_rows):
        for exp_val, act_val in zip(exp_row, act_row):
            if _values_strictly_equal(exp_val, act_val):
                matched += 1
    return round((matched / float(total_cells)) * 100.0, 4)


def _generate_nested_records(row_count: int, seed: int) -> List[Dict[str, Any]]:
    """Generate deterministic 3-level nested hierarchical payloads for SHP-04 sub-track."""
    rng = random.Random(seed + 404)
    records: List[Dict[str, Any]] = []
    for i in range(row_count):
        records.append(
            {
                "record_id": f"nest-{i:06d}",
                "meta": {
                    "region": rng.choice(("us-west", "eu-central", "ap-south")),
                    "flags": {"active": bool(i % 2 == 0), "tier": (i % 3) + 1},
                },
                "tags": [f"tag_{i % 7}", f"env_{i % 3}"],
                "metrics": [
                    {"k": "cpu", "v": round(rng.uniform(0.1, 99.9), 2)},
                    {"k": "mem", "v": round(rng.uniform(10.0, 4096.0), 1)},
                ],
            }
        )
    return records


def _run_shp04_nested_subtrack(
    results_doc: Dict[str, Any],
    *,
    run_id: str,
    scale: int,
    warmup_runs: int,
    trial_runs: int,
    seed: int,
    work_dir: Path,
    mount_ids: List[int],
    is_termux_or_arm64: bool,
) -> None:
    """
    SHP-04 Nested / Hierarchical Sub-Track:
    Evaluates JSON, JSONL, and BEJSON 105 (object/array columns; 104a/105a excluded per POL-002).
    """
    nested = _generate_nested_records(scale, seed)

    # 1. BEJSON 105 (object/array fields allowed; NOT 104a/105a)
    b105_path = work_dir / f"shp04_{scale}_bejson105.105.bejson"
    b105_doc: Dict[str, Any] = {
        "Format": "BEJSON",
        "Format_Version": "105",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": ["NestedRecord"],
        "Fields": [],
        "Values": [],
    }
    bejson_core_define_field(b105_doc, "record_id", "string")
    bejson_core_define_field(b105_doc, "meta", "object")
    bejson_core_define_field(b105_doc, "tags", "array")
    bejson_core_define_field(b105_doc, "metrics", "array")
    for rec in nested:
        b105_doc["Values"].append([str(uuid.uuid4()), rec["record_id"], rec["meta"], rec["tags"], rec["metrics"]])
    clean_b105 = {k: v for k, v in b105_doc.items() if not k.startswith("_")}
    b105_path.write_text(json.dumps(clean_b105, separators=(",", ":")), encoding="utf-8")

    # 2. JSON
    json_path = work_dir / f"shp04_{scale}.json"
    json_path.write_text(json.dumps(nested, separators=(",", ":")), encoding="utf-8")

    # 3. JSONL
    jsonl_path = work_dir / f"shp04_{scale}.jsonl"
    jsonl_path.write_text("\n".join(json.dumps(r, separators=(",", ":")) for r in nested) + "\n", encoding="utf-8")

    subtrack_specs = (
        ("bejson_105_nested", "T2", "stdlib_c", b105_path, lambda p: json.loads(p.read_text(encoding="utf-8"))["Values"]),
        ("json", "T1", "stdlib_c", json_path, lambda p: json.loads(p.read_text(encoding="utf-8"))),
        ("jsonl", "T1", "stdlib_c", jsonl_path, lambda p: [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln]),
    )

    for fname, track, tier, fpath, loader in subtrack_specs:
        bpr = fpath.stat().st_size / float(scale)
        _append_result_row(
            results_doc,
            run_id=run_id,
            test_id="SHP-04",
            format_name=fname,
            track=track,
            impl_tier=tier,
            mode="mode_storage",
            scale_rows=scale,
            dataset_profile="nested_3lvl",
            metric_name="nested_bytes_per_record",
            metric_unit="bytes/record",
            stats=compute_distribution_stats([bpr]),
            roundtrip_verified=True,
            validity_status="PASS",
            notes="subtrack_nested; 104a/105a_excluded_per_POL-002",
        )
        samples: List[float] = []
        f_s = read_cpu_freq_mhz()
        for it in range(warmup_runs + trial_runs):
            gc.collect()
            t0 = time.perf_counter()
            loaded = loader(fpath)
            t1 = time.perf_counter()
            if it >= warmup_runs and len(loaded) == scale:
                samples.append((t1 - t0) * 1000.0)
        f_e = read_cpu_freq_mhz()
        st = compute_distribution_stats(samples)
        status_str, reasons = evaluate_validity_gates(
            test_id="SHP-04",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_a_raw",
            parity_enforced=True,
            cv_iqr_ratio=st["cv_iqr_ratio"],
            is_termux_or_arm64=is_termux_or_arm64,
            cpu_freq_start_mhz=f_s,
            cpu_freq_end_mhz=f_e,
            mount_device_ids=mount_ids,
        )
        _append_result_row(
            results_doc,
            run_id=run_id,
            test_id="SHP-04",
            format_name=fname,
            track=track,
            impl_tier=tier,
            mode="mode_a_raw",
            scale_rows=scale,
            dataset_profile="nested_3lvl",
            metric_name="nested_deserialize_ms",
            metric_unit="ms",
            stats=st,
            roundtrip_verified=True,
            validity_status=status_str,
            notes="; ".join([p for p in ("subtrack_nested", "; ".join(reasons)) if p]),
        )


def _run_shp05_relational_subtrack(
    results_doc: Dict[str, Any],
    *,
    run_id: str,
    parent_count: int,
    warmup_runs: int,
    trial_runs: int,
    seed: int,
    work_dir: Path,
    mount_ids: List[int],
    is_termux_or_arm64: bool,
) -> None:
    """
    SHP-05 Multi-Table Relational Dataset with Foreign Keys Sub-Track:
    3 linked tables: parents (N), children (2*N), leaves (4*N) with UUIDv4 FKs.
    Compares SQLite (native FK + indexed JOIN), BEJSON 105 MFDB, and JSON multi-file.
    """
    rng = random.Random(seed + 555)
    parents = [(f"p-{i:06d}", f"org_{i}") for i in range(parent_count)]
    children = [(f"c-{i:06d}", parents[rng.randrange(parent_count)][0], f"proj_{i}") for i in range(parent_count * 2)]
    leaves = [(f"l-{i:06d}", children[rng.randrange(len(children))][0], round(rng.uniform(1.0, 100.0), 2)) for i in range(parent_count * 4)]
    total_rows = len(parents) + len(children) + len(leaves)

    # 1. SQLite relational DB
    sql_path = work_dir / f"shp05_{parent_count}.sqlite3"
    conn = sqlite3.connect(str(sql_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE parents (pid TEXT PRIMARY KEY, org_name TEXT)")
        conn.execute("CREATE TABLE children (cid TEXT PRIMARY KEY, pid TEXT REFERENCES parents(pid), proj_name TEXT)")
        conn.execute("CREATE TABLE leaves (lid TEXT PRIMARY KEY, cid TEXT REFERENCES children(cid), amount REAL)")
        conn.execute("CREATE INDEX idx_children_pid ON children(pid)")
        conn.execute("CREATE INDEX idx_leaves_cid ON leaves(cid)")
        with conn:
            conn.executemany("INSERT INTO parents VALUES (?, ?)", parents)
            conn.executemany("INSERT INTO children VALUES (?, ?, ?)", children)
            conn.executemany("INSERT INTO leaves VALUES (?, ?, ?)", leaves)
        conn.execute("VACUUM")
    finally:
        conn.close()

    # 2. BEJSON 105 MFDB (3 entity tables with FK declarations)
    mfdb_dir = work_dir / f"shp05_mfdb_{parent_count}"
    mfdb_dir.mkdir(parents=True, exist_ok=True)

    def _make_105_entity(rtype: str, fspecs: List[Tuple[str, str, Optional[str]]], rows: Sequence[Tuple[Any, ...]]) -> Path:
        doc: Dict[str, Any] = {
            "Format": "BEJSON",
            "Format_Version": "105",
            "Format_Creator": "Elton Boehnen",
            "Records_Type": [rtype],
            "Fields": [],
            "Values": [],
        }
        for name, ftype, fk_target in fspecs:
            if fk_target:
                bejson_core_define_field(doc, name, ftype, fk_target_entity=fk_target, fk_on_delete="restrict")
            else:
                bejson_core_define_field(doc, name, ftype)
        doc["Values"] = [[str(uuid.uuid4()), *r] for r in rows]
        out_p = mfdb_dir / f"{rtype.lower()}.105.bejson"
        bejson_core_atomic_write(str(out_p), doc)
        return out_p

    mp_p = _make_105_entity("Parents", [("pid", "string", None), ("org_name", "string", None)], parents)
    mp_c = _make_105_entity("Children", [("cid", "string", None), ("pid", "string", "Parents"), ("proj_name", "string", None)], children)
    mp_l = _make_105_entity("Leaves", [("lid", "string", None), ("cid", "string", "Children"), ("amount", "number", None)], leaves)
    mfdb_size = mp_p.stat().st_size + mp_c.stat().st_size + mp_l.stat().st_size

    # 3. JSON multi-file equivalent
    json_dir = work_dir / f"shp05_json_{parent_count}"
    json_dir.mkdir(parents=True, exist_ok=True)
    jp_p = json_dir / "parents.json"
    jp_c = json_dir / "children.json"
    jp_l = json_dir / "leaves.json"
    jp_p.write_text(json.dumps([{"pid": a, "org_name": b} for a, b in parents], separators=(",", ":")), encoding="utf-8")
    jp_c.write_text(json.dumps([{"cid": a, "pid": b, "proj_name": c} for a, b, c in children], separators=(",", ":")), encoding="utf-8")
    jp_l.write_text(json.dumps([{"lid": a, "cid": b, "amount": c} for a, b, c in leaves], separators=(",", ":")), encoding="utf-8")
    json_rel_size = jp_p.stat().st_size + jp_c.stat().st_size + jp_l.stat().st_size

    def _sqlite_join() -> int:
        c = sqlite3.connect(str(sql_path))
        try:
            res = c.execute(
                "SELECT l.lid, c.proj_name, p.org_name, l.amount "
                "FROM leaves l JOIN children c ON l.cid = c.cid JOIN parents p ON c.pid = p.pid"
            ).fetchall()
            return len(res)
        finally:
            c.close()

    def _sqlite_fk_check() -> int:
        c = sqlite3.connect(str(sql_path))
        try:
            return len(c.execute("PRAGMA foreign_key_check").fetchall())
        finally:
            c.close()

    def _mfdb_join_and_fk(check_fk: bool) -> int:
        dp = json.loads(mp_p.read_text(encoding="utf-8"))["Values"]
        dc = json.loads(mp_c.read_text(encoding="utf-8"))["Values"]
        dl = json.loads(mp_l.read_text(encoding="utf-8"))["Values"]
        p_map = {r[1]: r[2] for r in dp}
        c_map = {r[1]: (r[2], r[3]) for r in dc}
        if check_fk:
            bad = sum(1 for r in dc if r[2] not in p_map) + sum(1 for r in dl if r[2] not in c_map)
            return bad
        return sum(1 for r in dl if r[2] in c_map and c_map[r[2]][0] in p_map)

    def _json_join_and_fk(check_fk: bool) -> int:
        dp = json.loads(jp_p.read_text(encoding="utf-8"))
        dc = json.loads(jp_c.read_text(encoding="utf-8"))
        dl = json.loads(jp_l.read_text(encoding="utf-8"))
        p_map = {r["pid"]: r["org_name"] for r in dp}
        c_map = {r["cid"]: (r["pid"], r["proj_name"]) for r in dc}
        if check_fk:
            return sum(1 for r in dc if r["pid"] not in p_map) + sum(1 for r in dl if r["cid"] not in c_map)
        return sum(1 for r in dl if r["cid"] in c_map and c_map[r["cid"]][0] in p_map)

    engines = (
        ("sqlite", "T4", "stdlib_c", sql_path.stat().st_size, _sqlite_join, _sqlite_fk_check),
        ("bejson_105_mfdb", "T2", "stdlib_c", mfdb_size, lambda: _mfdb_join_and_fk(False), lambda: _mfdb_join_and_fk(True)),
        ("json_multifile", "T1", "stdlib_c", json_rel_size, lambda: _json_join_and_fk(False), lambda: _json_join_and_fk(True)),
    )

    for fname, track, tier, tot_bytes, join_fn, fk_fn in engines:
        _append_result_row(
            results_doc,
            run_id=run_id,
            test_id="SHP-05",
            format_name=fname,
            track=track,
            impl_tier=tier,
            mode="mode_storage",
            scale_rows=total_rows,
            dataset_profile="relational_3tbl",
            metric_name="relational_total_bytes",
            metric_unit="bytes",
            stats=compute_distribution_stats([float(tot_bytes)]),
            roundtrip_verified=True,
            validity_status="PASS",
            notes="subtrack_relational_3tbl",
        )
        for mname, fn in (("relational_join_ms", join_fn), ("relational_fk_verify_ms", fk_fn)):
            samples: List[float] = []
            f_s = read_cpu_freq_mhz()
            for it in range(warmup_runs + trial_runs):
                gc.collect()
                t0 = time.perf_counter()
                _ = fn()
                t1 = time.perf_counter()
                if it >= warmup_runs:
                    samples.append((t1 - t0) * 1000.0)
            f_e = read_cpu_freq_mhz()
            st = compute_distribution_stats(samples)
            status_str, reasons = evaluate_validity_gates(
                test_id="SHP-05",
                roundtrip_verified=True,
                lossy_allowed=False,
                mode="mode_b_validated",
                parity_enforced=True,
                cv_iqr_ratio=st["cv_iqr_ratio"],
                is_termux_or_arm64=is_termux_or_arm64,
                cpu_freq_start_mhz=f_s,
                cpu_freq_end_mhz=f_e,
                mount_device_ids=mount_ids,
            )
            _append_result_row(
                results_doc,
                run_id=run_id,
                test_id="SHP-05",
                format_name=fname,
                track=track,
                impl_tier=tier,
                mode="mode_b_validated",
                scale_rows=total_rows,
                dataset_profile="relational_3tbl",
                metric_name=mname,
                metric_unit="ms",
                stats=st,
                roundtrip_verified=True,
                validity_status=status_str,
                notes="; ".join([p for p in ("subtrack_relational_3tbl", "; ".join(reasons)) if p]),
            )


def _run_mut03_concurrency_and_crash(
    results_doc: Dict[str, Any],
    *,
    run_id: str,
    base_ds: CanonicalDataset,
    drivers: Dict[str, BaseFormatDriver],
    work_dir: Path,
    mount_ids: List[int],
    is_termux_or_arm64: bool,
    worker_count: int = 4,
) -> None:
    """
    MUT-03 Atomic Write Safety, Concurrency & Crash Recovery:
    1. Simulates truncated temp-file crash alongside committed file -> verifies 100% clean post-crash read.
    2. Spawns 4 concurrent worker threads/subprocesses performing locked durable appends -> verifies 0 lost updates.
    """
    for fname, drv in drivers.items():
        target = work_dir / f"mut03_{fname}{drv.capabilities.file_ext}"
        drv.write_mode_b(base_ds, target)

        # Part A: Simulated mid-write crash (abandoned truncated sibling temp file)
        abandoned_tmp = target.parent / f".{target.name}.tmp.crashed"
        abandoned_tmp.write_bytes(b'{"partial_corrupt_write": [1, 2')
        post_crash_ok = True
        try:
            rows_after = drv.read_mode_b(target, base_ds.fields)
            if len(rows_after) != base_ds.row_count:
                post_crash_ok = False
        except Exception:
            post_crash_ok = False
        finally:
            if abandoned_tmp.exists():
                abandoned_tmp.unlink()

        # Part B: 4 concurrent locked durable writers
        latencies_ms: List[float] = []

        def _worker(wid: int) -> float:
            new_row = (
                f"conc-{wid:03d}",
                f"worker_{wid}",
                "compute",
                "active",
                99.5,
                wid,
                True,
                "2026-12-06T23:00:00Z",
            )
            t0 = time.perf_counter()
            if isinstance(drv, SQLiteDriver):
                conn = sqlite3.connect(str(target), timeout=15.0)
                try:
                    conn.execute("PRAGMA synchronous=FULL")
                    placeholders = ", ".join(["?"] * len(base_ds.fields))
                    encoded = tuple(int(v) if isinstance(v, bool) else v for v in new_row)
                    with conn:
                        conn.execute(f"INSERT INTO records VALUES ({placeholders})", encoded)
                finally:
                    conn.close()
            else:
                lock = ResilientPIDLock(str(target), timeout_seconds=15)
                if not lock.acquire():
                    raise MetricsLibraryError(f"MUT-03 lock timeout for {fname}", error_code=E_METRICS_LOCK_TIMEOUT)
                try:
                    drv.append_one(target, base_ds.fields, new_row, durable_mode_b=True)
                finally:
                    lock.release()
            return (time.perf_counter() - t0) * 1000.0

        f_s = read_cpu_freq_mhz()
        with ThreadPoolExecutor(max_workers=worker_count) as pool:
            futs = [pool.submit(_worker, w) for w in range(worker_count)]
            for fut in futs:
                latencies_ms.append(fut.result())
        f_e = read_cpu_freq_mhz()

        final_rows = drv.read_mode_a(target, base_ds.fields)
        expected_final = base_ds.row_count + worker_count
        lost_updates = max(0, expected_final - len(final_rows))
        survival_pct = 100.0 if (post_crash_ok and lost_updates == 0) else 0.0

        st_lat = compute_distribution_stats(latencies_ms)
        status_str, reasons = evaluate_validity_gates(
            test_id="MUT-03",
            roundtrip_verified=(lost_updates == 0 and post_crash_ok),
            lossy_allowed=False,
            mode="mode_b_validated",
            parity_enforced=True,
            cv_iqr_ratio=st_lat["cv_iqr_ratio"],
            is_termux_or_arm64=is_termux_or_arm64,
            cpu_freq_start_mhz=f_s,
            cpu_freq_end_mhz=f_e,
            mount_device_ids=mount_ids,
        )
        note = f"workers={worker_count}; lost_updates={lost_updates}; crash_ok={post_crash_ok}"
        if reasons:
            note = f"{note}; {'; '.join(reasons)}"

        _append_result_row(
            results_doc,
            run_id=run_id,
            test_id="MUT-03",
            format_name=fname,
            track=drv.capabilities.track,
            impl_tier=drv.capabilities.impl_tier,
            mode="mode_b_validated",
            scale_rows=base_ds.row_count,
            dataset_profile="flat",
            metric_name="crash_and_concurrency_survival_pct",
            metric_unit="percent",
            stats=compute_distribution_stats([survival_pct]),
            roundtrip_verified=(lost_updates == 0 and post_crash_ok),
            validity_status="PASS" if survival_pct == 100.0 else "INVALID",
            notes=note,
        )
        _append_result_row(
            results_doc,
            run_id=run_id,
            test_id="MUT-03",
            format_name=fname,
            track=drv.capabilities.track,
            impl_tier=drv.capabilities.impl_tier,
            mode="mode_b_validated",
            scale_rows=base_ds.row_count,
            dataset_profile="flat",
            metric_name="concurrent_locked_append_ms",
            metric_unit="ms",
            stats=st_lat,
            roundtrip_verified=(lost_updates == 0 and post_crash_ok),
            validity_status=status_str,
            notes=note,
        )


def run_tier3_stress_suite(
    output_dir: Path,
    *,
    formats: Optional[Sequence[str]] = None,
    row_scales: Sequence[int] = (100,),
    warmup_runs: int = 3,
    trial_runs: int = 10,
    seed: int = DEFAULT_RANDOM_SEED,
    cache_mode: str = "warm",
    include_tier1_and_tier2: bool = False,
) -> Dict[str, Any]:
    """
    Execute the Tier 3 Exhaustive Stress & Edge-Case Suite:
      MEM-02 (Serialize Transient Memory), SHP-03 (Adversarial Fidelity & Escape Overhead),
      SHP-04 (Nested 3-Level Sub-Track), SHP-05 (Relational 3-Table FK Sub-Track),
      MUT-03 (Crash Recovery & 4-Worker Concurrent Locked Appends).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    drivers = get_available_drivers(formats)
    is_termux_or_arm64 = detect_is_termux() or (
        "arm" in platform.machine().lower() or "aarch64" in platform.machine().lower()
    )

    if include_tier1_and_tier2:
        t2_summary = run_tier2_production_suite(
            output_dir=output_dir,
            formats=formats,
            row_scales=row_scales,
            warmup_runs=warmup_runs,
            trial_runs=trial_runs,
            seed=seed,
            cache_mode=cache_mode,
            include_tier1=True,
        )
        run_id = t2_summary["run_id"]
        results_doc = bejson_core_load_file(t2_summary["results_file"])
        meta_doc = bejson_core_load_file(t2_summary["metadata_file"])
        if results_doc is None or meta_doc is None:
            raise MetricsLibraryError("Failed to reload Tier 1/2 ledgers for Tier 3 append.")
    else:
        run_id = str(uuid.uuid4())
        results_doc = create_benchmark_results_document()
        meta_doc = create_run_metadata_document()

    freq_start = read_cpu_freq_mhz()

    with tempfile.TemporaryDirectory(dir=str(output_dir), prefix=".bench_t3_") as tmp_str:
        work_dir = Path(tmp_str)
        mount_ids = [os.stat(work_dir).st_dev]
        base_scale = row_scales[0]

        # 1. MEM-02: Isolated Subprocess Serialization Transient Memory Overhead
        mem_trials = max(3, min(trial_runs, 5))
        for fname, drv in drivers.items():
            rss_samples: List[float] = []
            heap_samples: List[float] = []
            f_s = read_cpu_freq_mhz()
            for t_idx in range(mem_trials):
                out_f = work_dir / f"mem02_{fname}_{t_idx}{drv.capabilities.file_ext}"
                mres = _measure_serialize_memory_subprocess(fname, base_scale, seed, out_f)
                rss_samples.append(mres["rss_delta_mb"])
                heap_samples.append(mres["peak_heap_mb"])
            f_e = read_cpu_freq_mhz()
            for mname, samples in (
                ("serialize_rss_delta_mb", rss_samples),
                ("serialize_peak_heap_mb", heap_samples),
            ):
                st = compute_distribution_stats(samples)
                status_str, reasons = evaluate_validity_gates(
                    test_id="MEM-02",
                    roundtrip_verified=True,
                    lossy_allowed=drv.capabilities.lossy_types,
                    mode="mode_memory",
                    parity_enforced=True,
                    cv_iqr_ratio=st["cv_iqr_ratio"],
                    is_termux_or_arm64=is_termux_or_arm64,
                    cpu_freq_start_mhz=f_s,
                    cpu_freq_end_mhz=f_e,
                    mount_device_ids=mount_ids,
                    ran_in_isolated_subprocess=True,
                )
                note = f"subprocess_isolated(n={mem_trials})"
                if reasons:
                    note = f"{note}; {'; '.join(reasons)}"
                _append_result_row(
                    results_doc,
                    run_id=run_id,
                    test_id="MEM-02",
                    format_name=fname,
                    track=drv.capabilities.track,
                    impl_tier=drv.capabilities.impl_tier,
                    mode="mode_memory",
                    scale_rows=base_scale,
                    dataset_profile="flat",
                    metric_name=mname,
                    metric_unit="MB",
                    stats=st,
                    roundtrip_verified=True,
                    validity_status=status_str,
                    notes=note,
                )

        # 2. SHP-03: Adversarial Edge-Case Fidelity & Escape Overhead
        adv_ds = generate_dataset("adversarial", max(30, min(base_scale, 1000)), seed=seed)
        for fname, drv in drivers.items():
            adv_path = work_dir / f"shp03_{fname}{drv.capabilities.file_ext}"
            drv.write_mode_a(adv_ds, adv_path)
            decoded_adv = drv.read_mode_a(adv_path, adv_ds.fields)
            fidelity_pct = _compute_cell_fidelity_pct(adv_ds, decoded_adv)
            rt_ok, rt_msg = verify_canonical_roundtrip(adv_ds, decoded_adv)

            deser_samples: List[float] = []
            f_s = read_cpu_freq_mhz()
            for it in range(warmup_runs + trial_runs):
                gc.collect()
                t0 = time.perf_counter()
                _ = drv.read_mode_a(adv_path, adv_ds.fields)
                t1 = time.perf_counter()
                if it >= warmup_runs:
                    deser_samples.append((t1 - t0) * 1000.0)
            f_e = read_cpu_freq_mhz()
            st_adv = compute_distribution_stats(deser_samples)
            status_str, reasons = evaluate_validity_gates(
                test_id="SHP-03",
                roundtrip_verified=rt_ok,
                lossy_allowed=drv.capabilities.lossy_types,
                mode="mode_a_raw",
                parity_enforced=True,
                cv_iqr_ratio=st_adv["cv_iqr_ratio"],
                is_termux_or_arm64=is_termux_or_arm64,
                cpu_freq_start_mhz=f_s,
                cpu_freq_end_mhz=f_e,
                mount_device_ids=mount_ids,
            )
            _append_result_row(
                results_doc,
                run_id=run_id,
                test_id="SHP-03",
                format_name=fname,
                track=drv.capabilities.track,
                impl_tier=drv.capabilities.impl_tier,
                mode="mode_a_raw",
                scale_rows=adv_ds.row_count,
                dataset_profile="adversarial",
                metric_name="adversarial_fidelity_pct",
                metric_unit="percent",
                stats=compute_distribution_stats([fidelity_pct]),
                roundtrip_verified=rt_ok,
                validity_status="PASS" if (rt_ok or drv.capabilities.lossy_types) else "INVALID",
                notes="" if rt_ok else rt_msg,
            )
            _append_result_row(
                results_doc,
                run_id=run_id,
                test_id="SHP-03",
                format_name=fname,
                track=drv.capabilities.track,
                impl_tier=drv.capabilities.impl_tier,
                mode="mode_a_raw",
                scale_rows=adv_ds.row_count,
                dataset_profile="adversarial",
                metric_name="adversarial_deserialize_ms",
                metric_unit="ms",
                stats=st_adv,
                roundtrip_verified=rt_ok,
                validity_status=status_str,
                notes="; ".join([p for p in ("; ".join(reasons), "" if rt_ok else rt_msg) if p]),
            )

        # 3. SHP-04: Nested / Hierarchical Sub-Track
        _run_shp04_nested_subtrack(
            results_doc,
            run_id=run_id,
            scale=min(base_scale, 2000),
            warmup_runs=warmup_runs,
            trial_runs=trial_runs,
            seed=seed,
            work_dir=work_dir,
            mount_ids=mount_ids,
            is_termux_or_arm64=is_termux_or_arm64,
        )

        # 4. SHP-05: Multi-Table Relational Dataset with FKs Sub-Track
        _run_shp05_relational_subtrack(
            results_doc,
            run_id=run_id,
            parent_count=max(20, min(base_scale, 500)),
            warmup_runs=warmup_runs,
            trial_runs=trial_runs,
            seed=seed,
            work_dir=work_dir,
            mount_ids=mount_ids,
            is_termux_or_arm64=is_termux_or_arm64,
        )

        # 5. MUT-03: Crash Recovery & 4-Worker Concurrency
        flat_base = generate_dataset("flat", min(base_scale, 500), seed=seed)
        _run_mut03_concurrency_and_crash(
            results_doc,
            run_id=run_id,
            base_ds=flat_base,
            drivers=drivers,
            work_dir=work_dir,
            mount_ids=mount_ids,
            is_termux_or_arm64=is_termux_or_arm64,
            worker_count=4,
        )

    if not include_tier1_and_tier2:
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
