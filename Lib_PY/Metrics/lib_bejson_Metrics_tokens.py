#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_tokens.py
Family:          Metrics
Module Purpose:  Equal-Footing LLM Token & Context-Window Efficiency Suite (TOK-01, TOK-02, TOK-03)
Architecture:    Zero-Dependency Regex Pre-Tokenizer + Optional tiktoken Auto-Detection (v2.3.0)
Version:         2.3.0
Release_Version: 310
Date:            2026-12-08
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   c8e4a1f2-6b3d-4e9a-8c5f-2d7e9a1b3c4d
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import logging
import re
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Final, List, Optional, Sequence, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _path_entry in (_METRICS_DIR, _CORE_DIR):
    if str(_path_entry) not in sys.path:
        sys.path.insert(0, str(_path_entry))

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
from lib_bejson_Metrics_drivers import get_available_drivers, get_detected_optional_drivers
from lib_bejson_Metrics_errors import (
    E_METRICS_ENVIRONMENT_ERROR,
    E_METRICS_LOCK_TIMEOUT,
    MetricsLibraryError,
)
from lib_bejson_Metrics_harness import _append_result_row, _detect_bejson_core_version
from lib_bejson_Metrics_schemas import (
    RUN_METADATA_FIELD_SPECS,
    create_benchmark_results_document,
    create_run_metadata_document,
)
from lib_bejson_Metrics_stats import collect_environment_metadata, compute_distribution_stats
from lib_bejson_Metrics_validator import (
    evaluate_validity_gates,
    validate_metadata_document,
    validate_results_document,
)

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.tokens")

DEFAULT_CONTEXT_WINDOW_TOKENS: Final[int] = 128_000
TEXT_TOKEN_FORMATS: Final[Tuple[str, ...]] = (
    "bejson_104a",
    "bejson_105a",
    "json",
    "jsonl",
    "csv",
    "toml",
    "yaml",
)

# Zero-pip cl100k-inspired structural pre-tokenizer:
# - Matches UUIDv4 hex chunks (2-4 hex chars per subword token, reflecting real BPE UUID fragmentation)
# - Matches 1-3 digit numeric chunks (matching cl100k_base digit grouping)
# - Matches identifier/word spans, single punctuation tokens, or whitespace runs
_UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_CL100K_TOKEN_PATTERN = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]{0,11}|[0-9]{1,3}|\s+|[^\sA-Za-z0-9_]"
)


def count_tokens_cl100k_regex(text_payload: str) -> int:
    """
    Deterministic zero-pip structural token estimator calibrated against BPE behavior.
    Splits high-entropy UUIDv4 literals into realistic ~16-token chunks instead of
    under-counting them with a naive bytes/4 heuristic.
    """
    if not text_payload:
        return 0
    uuid_matches = _UUID_PATTERN.findall(text_payload)
    uuid_token_cost = len(uuid_matches) * 16
    stripped_payload = _UUID_PATTERN.sub(" ", text_payload)
    base_tokens = len(_CL100K_TOKEN_PATTERN.findall(stripped_payload))
    return int(base_tokens + uuid_token_cost)


def get_available_tokenizers() -> Dict[str, Callable[[str], int]]:
    """Return available tokenizer backends (always includes zero-pip cl100k_regex)."""
    backends: Dict[str, Callable[[str], int]] = {
        "cl100k_regex": count_tokens_cl100k_regex,
    }
    try:
        import tiktoken  # type: ignore

        for enc_name in ("cl100k_base", "o200k_base"):
            try:
                enc = tiktoken.get_encoding(enc_name)
                backends[f"tiktoken_{enc_name}"] = lambda txt, _e=enc: len(_e.encode(txt))
            except Exception:
                continue
    except ImportError:
        pass
    return backends


def compute_canonical_payload_tokens(
    dataset: CanonicalDataset,
    tokenizer_fn: Callable[[str], int],
) -> int:
    """Compute baseline token count of raw cell values (excluding keys, braces, and formatting)."""
    value_fragments: List[str] = []
    for row in dataset.rows:
        for cell_val in row:
            if cell_val is not None:
                value_fragments.append(str(cell_val))
    return int(tokenizer_fn(" ".join(value_fragments)))


def run_token_efficiency_suite(
    output_dir: Path,
    *,
    formats: Optional[Sequence[str]] = None,
    profiles: Sequence[str] = ("flat", "wide_50", "sparse_40"),
    row_scales: Sequence[int] = (100, 1000),
    seed: int = DEFAULT_RANDOM_SEED,
    context_window_tokens: int = DEFAULT_CONTEXT_WINDOW_TOKENS,
    tokenizer_name: str = "cl100k_regex",
) -> Dict[str, Any]:
    """
    Execute TOK-01 (total tokens & chars/token), TOK-02 (payload signal-to-noise ratio
    & structural key-tax overhead), and TOK-03 (records per 128k context window) across
    text-serializable format drivers, persisting validated BEJSON 105a ledgers.
    """
    tokenizers = get_available_tokenizers()
    if tokenizer_name not in tokenizers:
        raise MetricsLibraryError(
            f"Tokenizer '{tokenizer_name}' unavailable. Available: {sorted(tokenizers.keys())}",
            error_code=E_METRICS_ENVIRONMENT_ERROR,
        )
    tokenizer_fn = tokenizers[tokenizer_name]

    available_drivers = get_available_drivers(formats)
    selected_drivers = {
        name: drv for name, drv in available_drivers.items() if name in TEXT_TOKEN_FORMATS
    }
    if not selected_drivers:
        raise MetricsLibraryError(
            "No text-serializable format drivers selected for token efficiency suite.",
            error_code=E_METRICS_ENVIRONMENT_ERROR,
        )

    out_path = Path(output_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)
    run_id = f"tok-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"

    metadata_doc = create_run_metadata_document()
    results_doc = create_benchmark_results_document()

    with tempfile.TemporaryDirectory(prefix="bejson_metrics_tok_") as tmp_dir_str:
        work_dir = Path(tmp_dir_str)
        env_meta = collect_environment_metadata(
            run_id=run_id,
            work_dir=work_dir,
            bejson_core_version=_detect_bejson_core_version(),
            optional_drivers=get_detected_optional_drivers(),
            random_seed=seed,
            warmup_runs=0,
            trial_runs=1,
            row_scales=row_scales,
            execution_order_strategy="deterministic_token_sweep",
            cache_mode="none",
            gc_mode="none",
        )
        bejson_core_add_record_105(
            metadata_doc,
            [env_meta[field_name] for field_name, _ in RUN_METADATA_FIELD_SPECS],
        )

        for profile in profiles:
            for scale in row_scales:
                dataset = generate_dataset(profile, int(scale), seed=seed)
                canonical_val_tokens = max(1, compute_canonical_payload_tokens(dataset, tokenizer_fn))

                for fmt_name, drv in sorted(selected_drivers.items()):
                    if profile == "sparse_40" and not drv.capabilities.supports_null:
                        continue
                    out_file = work_dir / f"{profile}_{scale}_{fmt_name}.dat"
                    drv.write_mode_a(dataset, out_file)
                    raw_text = out_file.read_text(encoding="utf-8", errors="replace")

                    actual_rows = drv.read_mode_a(out_file, dataset.fields)
                    rt_ok, rt_msg = verify_canonical_roundtrip(dataset, actual_rows)
                    lossy_allowed = fmt_name in ("csv", "toml")
                    validity_status, gate_reasons = evaluate_validity_gates(
                        test_id="TOK-01",
                        roundtrip_verified=rt_ok,
                        lossy_allowed=lossy_allowed,
                        mode="mode_token",
                        parity_enforced=True,
                        cv_iqr_ratio=0.0,
                        is_termux_or_arm64=bool(env_meta["is_termux"]),
                    )
                    note_parts = [f"tokenizer={tokenizer_name}"]
                    if not rt_ok:
                        note_parts.append(f"roundtrip={rt_msg}")
                    if gate_reasons:
                        note_parts.extend(gate_reasons)
                    notes_str = "; ".join(note_parts)

                    total_tokens = max(1, tokenizer_fn(raw_text))
                    chars_per_tok = round(len(raw_text) / float(total_tokens), 4)
                    payload_ratio = round(min(1.0, canonical_val_tokens / float(total_tokens)), 6)
                    structural_tax_tokens = max(0, total_tokens - canonical_val_tokens)
                    records_per_ctx = int((float(context_window_tokens) / float(total_tokens)) * dataset.row_count)

                    metric_rows = [
                        ("TOK-01", "total_tokens", "tokens", float(total_tokens)),
                        ("TOK-01", "chars_per_token", "chars/tok", float(chars_per_tok)),
                        ("TOK-02", "payload_token_ratio", "ratio", float(payload_ratio)),
                        ("TOK-02", "structural_overhead_tokens", "tokens", float(structural_tax_tokens)),
                        ("TOK-03", "records_per_128k_context", "records", float(records_per_ctx)),
                    ]
                    for test_id, metric_name, metric_unit, metric_val in metric_rows:
                        stats = compute_distribution_stats([metric_val])
                        _append_result_row(
                            results_doc,
                            run_id=run_id,
                            test_id=test_id,
                            format_name=fmt_name,
                            track=drv.capabilities.track,
                            impl_tier=drv.capabilities.impl_tier,
                            mode="mode_token",
                            scale_rows=int(scale),
                            dataset_profile=profile,
                            metric_name=metric_name,
                            metric_unit=metric_unit,
                            stats=stats,
                            roundtrip_verified=rt_ok,
                            validity_status=validity_status,
                            notes=notes_str,
                        )

    meta_val = validate_metadata_document(metadata_doc)
    res_val = validate_results_document(results_doc)

    meta_file = out_path / "run_metadata.105a.bejson"
    res_file = out_path / "benchmark_results.105a.bejson"
    try:
        with ResilientPIDLock(str(out_path / ".metrics_tokens.lock"), timeout_seconds=15.0):
            bejson_core_atomic_write(str(meta_file), metadata_doc)
            bejson_core_atomic_write(str(res_file), results_doc)
    except Exception as exc:
        raise MetricsLibraryError(
            f"Failed atomic 105a persistence for token suite: {exc}",
            error_code=E_METRICS_LOCK_TIMEOUT,
        ) from exc

    LOGGER_INSTANCE.info(
        "Completed token efficiency suite %s (%d rows, tokenizer=%s).",
        run_id,
        res_val["record_count"],
        tokenizer_name,
    )
    return {
        "run_id": run_id,
        "tokenizer": tokenizer_name,
        "metadata_file": str(meta_file),
        "results_file": str(res_file),
        "metadata_validation": meta_val,
        "results_validation": res_val,
    }
