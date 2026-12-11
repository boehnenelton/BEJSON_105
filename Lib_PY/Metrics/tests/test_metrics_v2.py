#!/usr/bin/env python3
"""
Library:         test_metrics_v2.py
Family:          Metrics
Module Purpose:  Unit, Fairness-Gate, Adversarial Regression, and Tier 1 Smoke Tests
Architecture:    unittest Conformance Suite for Lib_PY/Metrics v2.0.1
Version:         2.2.1
Release_Version: 320
Date:            2026-12-11
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   7f3b9e41-2c6a-4d8f-9a14-6b5e0c3d8a21
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_METRICS_DIR: Path = Path(__file__).resolve().parent.parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _p in (_METRICS_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import bejson_core_get_field_map, bejson_core_load_file
from lib_bejson_Metrics_datasets import (
    DEFAULT_RANDOM_SEED,
    generate_dataset,
    verify_canonical_roundtrip,
)
from lib_bejson_Metrics_drivers import SQLiteDriver, get_available_drivers
from lib_bejson_Metrics_errors import (
    E_METRICS_FAIRNESS_VIOLATION,
    METRICS_ERROR_RANGE,
    MetricsLibraryError,
)
from lib_bejson_Metrics_harness import _detect_bejson_core_version, run_tier1_baseline_suite
from lib_bejson_Metrics_schemas import (
    create_benchmark_results_document,
    create_run_metadata_document,
)
from lib_bejson_Metrics_stats import compute_distribution_stats
from lib_bejson_Metrics_validator import (
    evaluate_validity_gates,
    validate_metadata_document,
    validate_results_document,
    validate_results_file,
)


class TestMetricsV2Foundation(unittest.TestCase):
    """Verify error range, 105a schemas, stats, datasets, validity gates, drivers, and regressions."""

    def test_error_registry_bounds(self) -> None:
        self.assertEqual(METRICS_ERROR_RANGE, (580, 584))
        err = MetricsLibraryError("bad gate", E_METRICS_FAIRNESS_VIOLATION, gate_name="G1")
        self.assertEqual(err.error_code, 581)
        self.assertIn("[581:G1]", str(err))
        with self.assertRaises(ValueError):
            MetricsLibraryError("out of range", error_code=599)

    def test_105a_schema_creation_and_validation(self) -> None:
        meta = create_run_metadata_document()
        res = create_benchmark_results_document()
        self.assertEqual(meta["Format_Version"], "105a")
        self.assertEqual(res["Format_Version"], "105a")
        self.assertTrue(validate_metadata_document(meta)["valid"])
        self.assertTrue(validate_results_document(res)["valid"])

    def test_distribution_stats(self) -> None:
        stats = compute_distribution_stats([10.0, 12.0, 11.0, 13.0, 14.0, 10.5, 11.5, 12.5, 13.5, 15.0])
        self.assertEqual(stats["min_val"], 10.0)
        self.assertEqual(stats["max_val"], 15.0)
        self.assertAlmostEqual(stats["p50"], 12.25, places=4)
        self.assertGreater(stats["iqr"], 0.0)
        self.assertGreaterEqual(stats["p95"], stats["p50"])
        self.assertGreaterEqual(stats["p99"], stats["p95"])

    def test_deterministic_datasets(self) -> None:
        ds1 = generate_dataset("flat", 50, seed=DEFAULT_RANDOM_SEED)
        ds2 = generate_dataset("flat", 50, seed=DEFAULT_RANDOM_SEED)
        self.assertEqual(ds1.rows, ds2.rows)

        wide = generate_dataset("wide_50", 20, seed=DEFAULT_RANDOM_SEED)
        self.assertEqual(len(wide.fields), 50)
        self.assertEqual(len(wide.rows[0]), 50)

        sparse = generate_dataset("sparse_40", 100, seed=DEFAULT_RANDOM_SEED)
        nulls = sum(1 for r in sparse.rows for v in r[1:] if v is None)
        total = 100 * (len(sparse.fields) - 1)
        ratio = nulls / total
        self.assertGreater(ratio, 0.30)
        self.assertLess(ratio, 0.50)

        adv = generate_dataset("adversarial", 21, seed=DEFAULT_RANDOM_SEED)
        ok, _ = verify_canonical_roundtrip(adv, adv.rows)
        self.assertTrue(ok)

    def test_fairness_validity_gates(self) -> None:
        status, reasons = evaluate_validity_gates(
            test_id="SER-01",
            roundtrip_verified=False,
            lossy_allowed=False,
            mode="mode_a_raw",
            parity_enforced=True,
            cv_iqr_ratio=0.05,
            is_termux_or_arm64=False,
        )
        self.assertEqual(status, "INVALID")
        self.assertIn("GATE_1_ROUNDTRIP_FAILED", reasons)

        status, reasons = evaluate_validity_gates(
            test_id="SER-01",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_b_validated",
            parity_enforced=False,
            cv_iqr_ratio=0.05,
            is_termux_or_arm64=False,
        )
        self.assertEqual(status, "INVALID")
        self.assertIn("GATE_2_PARITY_VIOLATION", reasons)

        status, reasons = evaluate_validity_gates(
            test_id="SER-02",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_a_raw",
            parity_enforced=True,
            cv_iqr_ratio=0.22,
            is_termux_or_arm64=False,
        )
        self.assertEqual(status, "WARN_VARIANCE")
        self.assertTrue(any("GATE_3_HIGH_VARIANCE" in r for r in reasons))

        status, reasons = evaluate_validity_gates(
            test_id="SER-02",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_a_raw",
            parity_enforced=True,
            cv_iqr_ratio=0.04,
            is_termux_or_arm64=False,
            cpu_freq_start_mhz=3000.0,
            cpu_freq_end_mhz=2100.0,
        )
        self.assertEqual(status, "INVALID")
        self.assertTrue(any("GATE_3_CPU_THROTTLE_DROP" in r for r in reasons))

        status, reasons = evaluate_validity_gates(
            test_id="STR-01",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_storage",
            parity_enforced=True,
            cv_iqr_ratio=0.0,
            is_termux_or_arm64=False,
            mount_device_ids=[101, 202],
        )
        self.assertEqual(status, "INVALID")
        self.assertIn("GATE_4_CROSS_MOUNT_INCONSISTENCY", reasons)

        status, reasons = evaluate_validity_gates(
            test_id="MEM-01",
            roundtrip_verified=True,
            lossy_allowed=False,
            mode="mode_memory",
            parity_enforced=True,
            cv_iqr_ratio=0.0,
            is_termux_or_arm64=False,
            ran_in_isolated_subprocess=False,
        )
        self.assertEqual(status, "INVALID")
        self.assertIn("GATE_5_SHARED_PROCESS_MEMORY_CONTAMINATION", reasons)

    def test_all_drivers_roundtrip_flat_and_adversarial_regression(self) -> None:
        flat_ds = generate_dataset("flat", 30, seed=DEFAULT_RANDOM_SEED)
        adv_ds = generate_dataset("adversarial", 21, seed=DEFAULT_RANDOM_SEED)
        drivers = get_available_drivers()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for fname, drv in drivers.items():
                p_a = tmp_dir / f"{fname}_a{drv.capabilities.file_ext}"
                p_b = tmp_dir / f"{fname}_b{drv.capabilities.file_ext}"
                drv.write_mode_a(flat_ds, p_a)
                drv.write_mode_b(flat_ds, p_b)
                ok_a, msg_a = verify_canonical_roundtrip(flat_ds, drv.read_mode_a(p_a, flat_ds.fields))
                ok_b, msg_b = verify_canonical_roundtrip(flat_ds, drv.read_mode_b(p_b, flat_ds.fields))
                self.assertTrue(ok_a, f"{fname} flat Mode A failed: {msg_a}")
                self.assertTrue(ok_b, f"{fname} flat Mode B failed: {msg_b}")

                # Regression for Finding 1: lossless drivers (including TOML) must survive adversarial UTF-8/emoji
                if not drv.capabilities.lossy_types:
                    pa_adv = tmp_dir / f"adv_{fname}_a{drv.capabilities.file_ext}"
                    pb_adv = tmp_dir / f"adv_{fname}_b{drv.capabilities.file_ext}"
                    drv.write_mode_a(adv_ds, pa_adv)
                    drv.write_mode_b(adv_ds, pb_adv)
                    ok_adv_a, msg_adv_a = verify_canonical_roundtrip(adv_ds, drv.read_mode_a(pa_adv, adv_ds.fields))
                    ok_adv_b, msg_adv_b = verify_canonical_roundtrip(adv_ds, drv.read_mode_b(pb_adv, adv_ds.fields))
                    self.assertTrue(ok_adv_a, f"{fname} adversarial Mode A failed: {msg_adv_a}")
                    self.assertTrue(ok_adv_b, f"{fname} adversarial Mode B failed: {msg_adv_b}")

    def test_sqlite_warm_connection_lookup_and_dynamic_core_version(self) -> None:
        self.assertNotEqual(_detect_bejson_core_version(), "unknown")
        ds = generate_dataset("flat", 20, seed=DEFAULT_RANDOM_SEED)
        drv = SQLiteDriver()
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.sqlite3"
            drv.write_for_storage(ds, db_path)
            conn = drv.open_connection(db_path)
            try:
                found = drv.lookup_by_id_on_conn(conn, ds.fields[0][0], ds.rows[5][0])
                self.assertIsNotNone(found)
                self.assertEqual(found[0], ds.rows[5][0])
            finally:
                conn.close()

    def _assert_no_non_throttle_invalid_rows(self, metrics_run_summary: dict) -> None:
        """Fail on any structural/correctness INVALID gate (Gates 1, 2, 4, 5 or
        non-throttle failures); tolerate Android DVFS GATE_3_CPU_THROTTLE_DROP
        during short unit smoke runs."""
        if metrics_run_summary["results_validation"]["invalid_rows"] == 0:
            return
        results_document = bejson_core_load_file(metrics_run_summary["results_file"])
        results_field_map = bejson_core_get_field_map(results_document)
        forbidden_gates = (
            "GATE_1_ROUNDTRIP_FAILED",
            "GATE_2_PARITY_VIOLATION",
            "GATE_4_CROSS_MOUNT_INCONSISTENCY",
            "GATE_5_SHARED_PROCESS_MEMORY_CONTAMINATION",
        )
        non_throttle_failures = []
        for record_row in results_document["Values"]:
            if record_row[results_field_map["validity_status"]] != "INVALID":
                continue
            record_notes = str(record_row[results_field_map["notes"]] or "")
            has_throttle = "GATE_3_CPU_THROTTLE_DROP" in record_notes
            has_forbidden = any(gate_name in record_notes for gate_name in forbidden_gates)
            if not has_throttle or has_forbidden:
                non_throttle_failures.append(
                    (
                        record_row[results_field_map["test_id"]],
                        record_row[results_field_map["format_name"]],
                        record_row[results_field_map["metric_name"]],
                        record_notes,
                    )
                )
        self.assertEqual(
            non_throttle_failures,
            [],
            f"Unexpected non-throttle INVALID rows: {non_throttle_failures}",
        )

    def test_tier1_harness_end_to_end_smoke_and_mem01_rss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "metrics_out"
            summary = run_tier1_baseline_suite(
                output_dir=out_dir,
                formats=["bejson_105a", "json", "jsonl", "csv", "sqlite"],
                row_scales=(50,),
                warmup_runs=1,
                trial_runs=3,
                seed=DEFAULT_RANDOM_SEED,
                include_wide_profile=True,
                cache_mode="cold",
            )
            self.assertTrue(summary["metadata_validation"]["valid"])
            self.assertTrue(summary["results_validation"]["valid"])
            self._assert_no_non_throttle_invalid_rows(summary)

            res_doc = bejson_core_load_file(summary["results_file"])
            fmap = bejson_core_get_field_map(res_doc)
            mem_metrics = {
                row[fmap["metric_name"]]
                for row in res_doc["Values"]
                if row[fmap["test_id"]] == "MEM-01"
            }
            self.assertIn("parse_rss_delta_mb", mem_metrics)
            self.assertIn("parse_peak_heap_mb", mem_metrics)

            reval = validate_results_file(Path(summary["results_file"]))
            self.assertTrue(reval["valid"])


    def test_tier2_production_suite_and_tri_color_renderer(self) -> None:
        from lib_bejson_Metrics_tier2 import run_tier2_production_suite
        from lib_bejson_Metrics_renderer import render_report_from_files, COLOR_RED, COLOR_BLACK, COLOR_WHITE

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t2_out"
            summary = run_tier2_production_suite(
                output_dir=out_dir,
                formats=["bejson_105a", "json", "jsonl", "csv", "sqlite"],
                row_scales=(40,),
                warmup_runs=1,
                trial_runs=3,
                seed=DEFAULT_RANDOM_SEED,
                include_tier1=False,
            )
            self.assertTrue(summary["metadata_validation"]["valid"])
            self.assertTrue(summary["results_validation"]["valid"])
            self._assert_no_non_throttle_invalid_rows(summary)

            res_doc = bejson_core_load_file(summary["results_file"])
            fmap = bejson_core_get_field_map(res_doc)
            test_ids = {row[fmap["test_id"]] for row in res_doc["Values"]}
            for expected_tid in ("STR-02", "SER-03", "SER-04", "SHP-02", "MUT-02", "INT-01"):
                self.assertIn(expected_tid, test_ids)

            html_path = out_dir / "report.html"
            render_report_from_files(
                results_path=Path(summary["results_file"]),
                output_html_path=html_path,
                metadata_path=Path(summary["metadata_file"]),
            )
            html_txt = html_path.read_text(encoding="utf-8")
            self.assertIn(COLOR_RED, html_txt)
            self.assertIn(COLOR_BLACK, html_txt)
            self.assertIn(COLOR_WHITE, html_txt)
            self.assertIn("<svg", html_txt)
            self.assertIn("INT-01", html_txt)

    def test_cli_end_to_end_smoke(self) -> None:
        from lib_bejson_Metrics_cli import main as cli_main
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "cli_out"
            rc = cli_main([
                "--tier", "2",
                "--scales", "30",
                "--formats", "bejson_105a,json",
                "--warmup", "1",
                "--trials", "3",
                "--output-dir", str(out_dir),
                "--render-html",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "benchmark_results.105a.bejson").is_file())
            self.assertTrue((out_dir / "run_metadata.105a.bejson").is_file())
            self.assertTrue((out_dir / "benchmark_report.html").is_file())
            val_rc = cli_main(["--validate", str(out_dir / "benchmark_results.105a.bejson")])
            self.assertEqual(val_rc, 0)

    def test_tier3_exhaustive_stress_and_subtracks(self) -> None:
        from lib_bejson_Metrics_tier3 import run_tier3_stress_suite

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t3_out"
            summary = run_tier3_stress_suite(
                output_dir=out_dir,
                formats=["bejson_105a", "json", "jsonl", "csv", "sqlite"],
                row_scales=(30,),
                warmup_runs=1,
                trial_runs=3,
                seed=DEFAULT_RANDOM_SEED,
                include_tier1_and_tier2=False,
            )
            self.assertTrue(summary["metadata_validation"]["valid"])
            self.assertTrue(summary["results_validation"]["valid"])
            self._assert_no_non_throttle_invalid_rows(summary)

            res_doc = bejson_core_load_file(summary["results_file"])
            fmap = bejson_core_get_field_map(res_doc)
            test_ids = {row[fmap["test_id"]] for row in res_doc["Values"]}
            for expected_tid in ("MEM-02", "SHP-03", "SHP-04", "SHP-05", "MUT-03"):
                self.assertIn(expected_tid, test_ids)

            # Verify MUT-03 achieved 100% crash + concurrency survival across all tested drivers
            for row in res_doc["Values"]:
                if row[fmap["test_id"]] == "MUT-03" and row[fmap["metric_name"]] == "crash_and_concurrency_survival_pct":
                    self.assertEqual(row[fmap["p50"]], 100.0, f"MUT-03 survival failed for {row[fmap['format_name']]}")

    def test_token_efficiency_suite_tok01_to_tok03(self) -> None:
        from lib_bejson_Metrics_tokens import count_tokens_cl100k_regex, run_token_efficiency_suite

        # UUIDv4 strings must reflect realistic BPE fragmentation (>= 16 tokens)
        self.assertGreaterEqual(count_tokens_cl100k_regex("e1a80982-5bf4-4fc3-bd05-996309296c66"), 16)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "tok_test"
            summary = run_token_efficiency_suite(
                output_dir=out_dir,
                formats=["bejson_105a", "json", "csv"],
                profiles=("flat", "wide_50"),
                row_scales=(50,),
                seed=DEFAULT_RANDOM_SEED,
            )
            self.assertTrue(summary["metadata_validation"]["valid"])
            self.assertTrue(summary["results_validation"]["valid"])
            self.assertEqual(summary["results_validation"]["invalid_rows"], 0)

            res_doc = bejson_core_load_file(summary["results_file"])
            fmap = bejson_core_get_field_map(res_doc)
            test_ids = {row[fmap["test_id"]] for row in res_doc["Values"]}
            self.assertEqual(test_ids, {"TOK-01", "TOK-02", "TOK-03"})

            # On wide_50, BEJSON 105a must use strictly fewer tokens than JSON
            wide_tokens = {
                row[fmap["format_name"]]: row[fmap["p50"]]
                for row in res_doc["Values"]
                if row[fmap["dataset_profile"]] == "wide_50" and row[fmap["metric_name"]] == "total_tokens"
            }
            self.assertLess(wide_tokens["bejson_105a"], wide_tokens["json"])


if __name__ == "__main__":
    unittest.main()
