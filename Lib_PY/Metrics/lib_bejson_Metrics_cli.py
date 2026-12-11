#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_cli.py
Family:          Metrics
Module Purpose:  Standardized CLI Entrypoint for Tier 1, 2 & 3 Fair Benchmarks & HTML Rendering
Architecture:    Zero-Dependency Stdlib CLI Runner (Termux ARM64 & Linux x86_64)
Version:         2.2.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   8c6a2d0e-7f9b-4c1a-e63d-9a0b1c2d3e00
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
if str(_METRICS_DIR) not in sys.path:
    sys.path.insert(0, str(_METRICS_DIR))

from lib_bejson_Metrics_datasets import DEFAULT_RANDOM_SEED
from lib_bejson_Metrics_drivers import get_available_drivers
from lib_bejson_Metrics_errors import ERR_METRICS_SUCCESS, MetricsLibraryError
from lib_bejson_Metrics_harness import run_tier1_baseline_suite
from lib_bejson_Metrics_renderer import render_report_from_files
from lib_bejson_Metrics_tier2 import run_tier2_production_suite
from lib_bejson_Metrics_tier3 import run_tier3_stress_suite
from lib_bejson_Metrics_tokens import run_token_efficiency_suite
from lib_bejson_Metrics_validator import validate_results_file

CLI_VERSION = "2.3.0"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bejson-metrics",
        description="BEJSON 105 Equal-Footing Fair Benchmark CLI (Lib_PY/Metrics v2.3.0)",
    )
    parser.add_argument("--version", action="version", version=f"Lib_PY/Metrics {CLI_VERSION}")
    parser.add_argument("--list-drivers", action="store_true", help="List available format drivers and exit.")
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), default=1, help="Benchmark tier to run (1, 2, or 3).")
    parser.add_argument("--tokens", action="store_true", help="Run TOK-01/TOK-02/TOK-03 LLM token efficiency suite.")
    parser.add_argument("--tokenizer", type=str, default="cl100k_regex", help="Tokenizer backend (default: cl100k_regex).")
    parser.add_argument("--scales", type=str, default="100,1000", help="Comma-separated row counts (e.g., 100,1000,10000).")
    parser.add_argument("--formats", type=str, default="", help="Comma-separated format subset (default: all available).")
    parser.add_argument("--warmup", type=int, default=3, help="Warmup iterations per test (default: 3).")
    parser.add_argument("--trials", type=int, default=10, help="Measured iterations per test (default: 10).")
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED, help="Deterministic RNG seed (default: 42).")
    parser.add_argument("--cache-mode", choices=("warm", "cold"), default="warm", help="SER-02 page cache mode.")
    parser.add_argument("--output-dir", type=str, default="./metrics_output", help="Directory for 105a ledgers and HTML.")
    parser.add_argument("--render-html", action="store_true", help="Render Tri-Color HTML report from run results.")
    parser.add_argument("--validate", type=str, default="", help="Validate an existing benchmark_results.105a.bejson file.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        if args.list_drivers:
            drvs = get_available_drivers()
            listing = {
                name: {
                    "track": d.capabilities.track,
                    "impl_tier": d.capabilities.impl_tier,
                    "supports_null": d.capabilities.supports_null,
                    "native_validation": d.capabilities.native_validation,
                }
                for name, d in sorted(drvs.items())
            }
            sys.stdout.write(json.dumps(listing, indent=2) + "\n")
            return ERR_METRICS_SUCCESS

        if args.validate:
            val_res = validate_results_file(Path(args.validate))
            sys.stdout.write(json.dumps(val_res, indent=2) + "\n")
            return ERR_METRICS_SUCCESS

        scales: List[int] = [int(s.strip()) for s in args.scales.split(",") if s.strip()]
        fmt_list: Optional[List[str]] = (
            [f.strip() for f in args.formats.split(",") if f.strip()] if args.formats.strip() else None
        )
        out_dir = Path(args.output_dir).resolve()

        if args.tokens:
            summary = run_token_efficiency_suite(
                output_dir=out_dir,
                formats=fmt_list,
                row_scales=scales,
                seed=args.seed,
                tokenizer_name=args.tokenizer,
            )
        elif args.tier == 1:
            summary = run_tier1_baseline_suite(
                output_dir=out_dir,
                formats=fmt_list,
                row_scales=scales,
                warmup_runs=args.warmup,
                trial_runs=args.trials,
                seed=args.seed,
                cache_mode=args.cache_mode,
            )
        elif args.tier == 2:
            summary = run_tier2_production_suite(
                output_dir=out_dir,
                formats=fmt_list,
                row_scales=scales,
                warmup_runs=args.warmup,
                trial_runs=args.trials,
                seed=args.seed,
                cache_mode=args.cache_mode,
                include_tier1=True,
            )
        else:
            summary = run_tier3_stress_suite(
                output_dir=out_dir,
                formats=fmt_list,
                row_scales=scales,
                warmup_runs=args.warmup,
                trial_runs=args.trials,
                seed=args.seed,
                cache_mode=args.cache_mode,
                include_tier1_and_tier2=True,
            )

        if args.render_html:
            html_out = out_dir / "benchmark_report.html"
            render_report_from_files(
                results_path=Path(summary["results_file"]),
                output_html_path=html_out,
                metadata_path=Path(summary["metadata_file"]),
            )
            summary["report_html"] = str(html_out)

        sys.stdout.write(json.dumps(summary, indent=2) + "\n")
        return ERR_METRICS_SUCCESS

    except MetricsLibraryError as exc:
        sys.stderr.write(f"{exc}\n")
        return exc.error_code


if __name__ == "__main__":
    raise SystemExit(main())
