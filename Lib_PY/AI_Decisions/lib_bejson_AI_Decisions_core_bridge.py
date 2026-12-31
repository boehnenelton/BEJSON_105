"""
Library:         lib_bejson_AI_Decisions_core_bridge.py
Family:          AI_Decisions
Module Purpose:  BEJSON 105/105a persistence adapter for versioned decision rubrics and decision audit logs via Lib_PY/Core.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 350
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   13bb61cd-cb9d-4dec-9af4-d8150585d673
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

_THIS_DIR = Path(__file__).resolve().parent
_CORE_DIR = _THIS_DIR.parent / "Core"
for _p in (str(_THIS_DIR), str(_CORE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_Core_bejson_core import (  # noqa: E402
    ResilientPIDLock,
    bejson_core_add_record_105,
    bejson_core_atomic_write,
    bejson_core_create_105,
    bejson_core_create_105a,
    bejson_core_get_field_map,
)
from lib_bejson_Core_bejson_validator import validate_bejson  # noqa: E402
from lib_bejson_AI_Decisions_client import ChoiceAnswer, DecisionResult, NoulAnswer, ScoreAnswer  # noqa: E402
from lib_bejson_AI_Decisions_models import DEFAULT_DECISION_MODEL  # noqa: E402
from lib_bejson_AI_Decisions_schemas import compute_batch_signature  # noqa: E402

VERSION = "1.0.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Decisions_core_bridge")

RUBRIC_FIELDS = [
    {"name": "Question_Key", "type": "string"},
    {"name": "Question_Type", "type": "string"},
    {"name": "Instructions", "type": "string"},
    {"name": "Criteria_JSON", "type": "string"},
    {"name": "Min_Confidence", "type": "number"},
    {"name": "Pass_Threshold", "type": "number"},
    {"name": "Fallback_Action", "type": "string"},
]

AUDIT_FIELDS = [
    {"name": "Timestamp_UTC", "type": "string"},
    {"name": "Model_Id", "type": "string"},
    {"name": "Question_Key", "type": "string"},
    {"name": "Question_Type", "type": "string"},
    {"name": "Result_Value", "type": "string"},
    {"name": "Confidence", "type": "number"},
    {"name": "Probabilities_JSON", "type": "string"},
    {"name": "Input_Tokens", "type": "integer"},
    {"name": "Output_Tokens", "type": "integer"},
    {"name": "Action_Taken", "type": "string"},
]


def save_rubric_105a(
    path: str | Path,
    questions: Mapping[str, Mapping[str, Any]],
    *,
    model: str = DEFAULT_DECISION_MODEL,
    thresholds: Optional[Mapping[str, Mapping[str, Any]]] = None,
    rubric_version: str = "1.0.0",
) -> Dict[str, Any]:
    """Persist a calibrated decision rubric as a validated BEJSON 105a document with PID lock & atomic write."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = bejson_core_create_105a(
        record_type="DecisionRubric",
        fields=RUBRIC_FIELDS,
        Model_Id=model,
        Batch_Signature=compute_batch_signature(questions),
        Rubric_Version=rubric_version,
    )
    t_map = thresholds or {}
    for q_key, q_spec in questions.items():
        t_cfg = t_map.get(q_key, {})
        bejson_core_add_record_105(
            doc,
            [
                str(q_key),
                str(q_spec["type"]),
                json.dumps(q_spec["instructions"], ensure_ascii=False) if not isinstance(q_spec["instructions"], str) else q_spec["instructions"],
                json.dumps(q_spec.get("criteria"), ensure_ascii=False),
                float(t_cfg.get("min_confidence", 0.7)),
                float(t_cfg.get("pass_threshold", 0.5)),
                str(t_cfg.get("fallback_action", "human_review")),
            ],
        )
    verdict = validate_bejson(doc)
    if not verdict.valid:
        raise ValueError(f"Generated rubric failed BEJSON 105a validation: {verdict.errors}")
    with ResilientPIDLock(str(target), timeout_seconds=10):
        bejson_core_atomic_write(str(target), doc)
    return doc


def append_decision_audit_105(
    path: str | Path,
    result: DecisionResult,
    *,
    action_taken: str = "",
) -> Dict[str, Any]:
    """Append every question answer from a DecisionResult into a Format 105 audit log atomically."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    input_tokens = int(result.usage.get("total_input_tokens", 0) or 0)
    output_tokens = int(result.usage.get("total_output_tokens", 0) or 0)

    with ResilientPIDLock(str(target), timeout_seconds=10):
        if target.is_file():
            try:
                doc = json.loads(target.read_text(encoding="utf-8"))
                verdict = validate_bejson(doc)
                if not verdict.valid:
                    raise ValueError(str(verdict.errors))
            except Exception as exc:
                quarantine = target.with_name(f"{target.name}.corrupt-{int(datetime.now(timezone.utc).timestamp())}")
                target.replace(quarantine)
                _LOGGER.warning("Quarantined corrupt decision audit log to %s: %s", quarantine, exc)
                doc = bejson_core_create_105(record_type="DecisionAudit", fields=AUDIT_FIELDS)
        else:
            doc = bejson_core_create_105(record_type="DecisionAudit", fields=AUDIT_FIELDS)

        for q_key, ans in result.answers.items():
            if isinstance(ans, NoulAnswer):
                val_str = f"{ans.noul:.6f}"
                probs_json = json.dumps({"yes": ans.noul, "no": ans.prob_no})
            elif isinstance(ans, ChoiceAnswer):
                val_str = ans.choice
                probs_json = json.dumps(ans.probabilities)
            elif isinstance(ans, ScoreAnswer):
                val_str = f"{ans.score:.6f}"
                probs_json = json.dumps(ans.probabilities)
            else:
                val_str = str(ans)
                probs_json = "{}"

            bejson_core_add_record_105(
                doc,
                [
                    ts,
                    result.model,
                    q_key,
                    ans.type,
                    val_str,
                    float(ans.confidence),
                    probs_json,
                    input_tokens,
                    output_tokens,
                    str(action_taken),
                ],
            )
        verdict = validate_bejson(doc)
        if not verdict.valid:
            raise ValueError(f"Audit log failed BEJSON 105 validation: {verdict.errors}")
        bejson_core_atomic_write(str(target), doc)
        return doc


def read_audit_rows_as_dicts(path: str | Path) -> List[Dict[str, Any]]:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    fmap = bejson_core_get_field_map(doc)
    rows: List[Dict[str, Any]] = []
    for row in doc.get("Values", []):
        item: Dict[str, Any] = {"record_uuid": row[0]}
        for name, idx in fmap.items():
            item[name] = row[idx]
        rows.append(item)
    return rows


Save_Rubric_105a = save_rubric_105a
Append_Decision_Audit_105 = append_decision_audit_105
