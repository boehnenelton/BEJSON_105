#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_renderer.py
Family:          Metrics
Module Purpose:  Tri-Color (#000000/#FFFFFF/#DE2626) Distribution SVG & HTML Dashboard Renderer
Architecture:    Track-Grouped Equal-Footing Visualization Layer (Zero Fabricated Data)
Version:         2.1.0
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   3d1b7e5f-2a4c-4d6b-f18e-4b5c6d7e8f95
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import html
import logging
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _p in (_METRICS_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import bejson_core_get_field_map, bejson_core_load_file
from lib_bejson_Metrics_errors import E_METRICS_EXECUTION_FAILED, MetricsLibraryError
from lib_bejson_Metrics_validator import validate_results_document

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.renderer")

COLOR_BLACK = "#000000"
COLOR_WHITE = "#FFFFFF"
COLOR_RED = "#DE2626"


def render_distribution_bar_svg(
    chart_title: str,
    rows: List[Dict[str, Any]],
    unit: str,
    width_px: int = 720,
    theme: str = "light",
) -> str:
    """
    Render a mobile-friendly stacked Tri-Color (#000000/#FFFFFF/#DE2626) SVG bar chart
    displaying p50 bars, p95 whisker markers, impl_tier tags, and validity badges.
    Supports theme='light' (white canvas) and theme='dark' (#0C0C10 canvas for dark.css CMS).
    """
    if not rows:
        raise MetricsLibraryError(
            f"Cannot render empty chart '{chart_title}'.",
            error_code=E_METRICS_EXECUTION_FAILED,
        )

    is_dark = theme.lower().strip() == "dark"
    bg_fill = "#0C0C10" if is_dark else COLOR_WHITE
    outer_stroke = COLOR_RED if is_dark else COLOR_BLACK
    text_primary = COLOR_WHITE if is_dark else COLOR_BLACK
    text_secondary = "#D4D4D8" if is_dark else COLOR_BLACK
    track_fill = "#14141A" if is_dark else COLOR_WHITE
    track_stroke = "#2A2A32" if is_dark else COLOR_BLACK
    comp_bar_fill = COLOR_WHITE if is_dark else COLOR_BLACK

    row_height = 54
    header_h = 42
    pad_x = 16
    bar_max_w = max(180, width_px - (pad_x * 2) - 180)
    total_h = header_h + len(rows) * row_height + 16
    max_val = max(max(float(r["p95"]), float(r["p50"])) for r in rows) or 1.0

    svg_parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width_px} {total_h}" '
        f'width="100%" role="img" aria-label="{html.escape(chart_title)}">',
        f'<rect x="0" y="0" width="{width_px}" height="{total_h}" fill="{bg_fill}" '
        f'stroke="{outer_stroke}" stroke-width="2"/>',
        f'<rect x="0" y="0" width="{width_px}" height="32" fill="{COLOR_BLACK}"/>',
        f'<line x1="0" y1="32" x2="{width_px}" y2="32" stroke="{COLOR_RED}" stroke-width="1"/>' if is_dark else '',
        f'<text x="{pad_x}" y="21" fill="{COLOR_WHITE}" font-family="monospace" '
        f'font-size="13" font-weight="bold">{html.escape(chart_title)} ({html.escape(unit)})</text>',
    ]
    svg_parts = [p for p in svg_parts if p]

    for idx, r in enumerate(rows):
        y_top = header_h + idx * row_height
        fname = str(r["format_name"])
        track = str(r["track"])
        tier = str(r["impl_tier"])
        status = str(r["validity_status"])
        p50 = float(r["p50"])
        iqr = float(r["iqr"])
        p95 = float(r["p95"])

        is_bejson = fname.startswith("bejson")
        bar_color = COLOR_RED if is_bejson else comp_bar_fill
        w_p50 = max(2.0, (p50 / max_val) * bar_max_w)
        x_p95 = pad_x + min(bar_max_w, (p95 / max_val) * bar_max_w)

        label = f"{fname} [{track} | {tier}]"
        val_txt = f"p50={p50:.3f} | iqr={iqr:.3f} | p95={p95:.3f} [{status}]"

        svg_parts.append(
            f'<text x="{pad_x}" y="{y_top + 13}" fill="{text_primary}" '
            f'font-family="monospace" font-size="11" font-weight="bold">{html.escape(label)}</text>'
        )
        svg_parts.append(
            f'<rect x="{pad_x}" y="{y_top + 20}" width="{bar_max_w}" height="16" '
            f'fill="{track_fill}" stroke="{track_stroke}" stroke-width="1"/>'
        )
        svg_parts.append(
            f'<rect x="{pad_x}" y="{y_top + 20}" width="{w_p50:.2f}" height="16" fill="{bar_color}"/>'
        )
        # p95 whisker tick mark
        svg_parts.append(
            f'<line x1="{x_p95:.2f}" y1="{y_top + 17}" x2="{x_p95:.2f}" y2="{y_top + 39}" '
            f'stroke="{COLOR_RED}" stroke-width="2"/>'
        )
        svg_parts.append(
            f'<text x="{pad_x + bar_max_w + 8}" y="{y_top + 32}" fill="{text_secondary}" '
            f'font-family="monospace" font-size="10">{html.escape(val_txt)}</text>'
        )

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def render_benchmark_report_html(
    results_doc: Dict[str, Any],
    metadata_doc: Optional[Dict[str, Any]] = None,
    output_html_path: Optional[Path] = None,
) -> str:
    """
    Build a self-contained Tri-Color (#000000/#FFFFFF/#DE2626) HTML report strictly
    from validated BEJSON 105a benchmark ledgers, grouped by (test_id, mode, profile, scale, metric).
    """
    validate_results_document(results_doc)
    fmap = bejson_core_get_field_map(results_doc)

    grouped: Dict[Tuple[str, str, str, int, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for row in results_doc.get("Values", []):
        rec = {k: row[idx] for k, idx in fmap.items()}
        key = (
            str(rec["test_id"]),
            str(rec["mode"]),
            str(rec["dataset_profile"]),
            int(rec["scale_rows"]),
            str(rec["metric_name"]),
            str(rec["metric_unit"]),
        )
        grouped[key].append(rec)

    meta_html = ""
    if metadata_doc is not None and metadata_doc.get("Values"):
        mfmap = bejson_core_get_field_map(metadata_doc)
        mrow = metadata_doc["Values"][-1]
        meta_items = "".join(
            f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(mrow[idx]))}</td></tr>"
            for k, idx in sorted(mfmap.items())
        )
        meta_html = f"<section><h2>Run Environment & Reproducibility Metadata</h2><table>{meta_items}</table></section>"

    sections_html: List[str] = []
    for key in sorted(grouped.keys()):
        test_id, mode, profile, scale, metric_name, unit = key
        rows = sorted(grouped[key], key=lambda r: float(r["p50"]))
        title = f"{test_id} | {mode} | {profile} ({scale} rows) — {metric_name}"
        svg_markup = render_distribution_bar_svg(title, rows, unit)
        sections_html.append(f'<section class="chart-card">{svg_markup}</section>')

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>BEJSON 105 Fair Benchmark Report</title>
<style>
  body {{ background: {COLOR_WHITE}; color: {COLOR_BLACK}; font-family: monospace; margin: 0; padding: 16px; }}
  header {{ background: {COLOR_BLACK}; color: {COLOR_WHITE}; padding: 16px; border-bottom: 4px solid {COLOR_RED}; margin-bottom: 16px; }}
  header h1 {{ margin: 0 0 6px 0; font-size: 18px; }}
  header p {{ margin: 0; font-size: 12px; color: {COLOR_WHITE}; }}
  h2 {{ font-size: 15px; border-left: 4px solid {COLOR_RED}; padding-left: 8px; }}
  .chart-card {{ margin-bottom: 20px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 12px; margin-bottom: 16px; }}
  th, td {{ border: 1px solid {COLOR_BLACK}; padding: 4px 8px; text-align: left; }}
  th {{ background: {COLOR_BLACK}; color: {COLOR_WHITE}; width: 260px; }}
</style>
</head>
<body>
<header>
  <h1>BEJSON 105 Equal-Footing Benchmark Report (Lib_PY/Metrics v2.1.0)</h1>
  <p>Red bars: BEJSON 104a/105a | Black bars: Comparison Formats | Red vertical tick: p95</p>
</header>
{meta_html}
{''.join(sections_html)}
</body>
</html>
"""
    if output_html_path is not None:
        output_html_path.parent.mkdir(parents=True, exist_ok=True)
        output_html_path.write_text(full_html, encoding="utf-8")
    return full_html


def render_report_from_files(
    results_path: Path,
    output_html_path: Path,
    metadata_path: Optional[Path] = None,
) -> Path:
    """Load persisted BEJSON 105a ledgers from disk and render the Tri-Color HTML report."""
    res_doc = bejson_core_load_file(str(results_path))
    if res_doc is None:
        raise MetricsLibraryError(
            f"Unable to load results ledger: {results_path}",
            error_code=E_METRICS_EXECUTION_FAILED,
        )
    meta_doc = bejson_core_load_file(str(metadata_path)) if (metadata_path and metadata_path.is_file()) else None
    render_benchmark_report_html(res_doc, metadata_doc=meta_doc, output_html_path=output_html_path)
    return output_html_path
