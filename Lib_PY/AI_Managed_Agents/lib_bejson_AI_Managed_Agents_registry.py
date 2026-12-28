"""
Library:         lib_bejson_AI_Managed_Agents_registry.py
Family:          AI_Managed_Agents
Module Purpose:  BEJSON 105 local registry for tracking created managed agent IDs, models, and mounted sources via Lib_PY/Core.
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   ea1fa092-02ce-4f76-87d3-53aa4ffa5a4d
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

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
    bejson_core_get_field_map,
)
from lib_bejson_Core_bejson_validator import validate_bejson  # noqa: E402

VERSION = "1.0.0"

REGISTRY_FIELDS = [
    {"name": "Agent_ID", "type": "string"},
    {"name": "Base_Agent", "type": "string"},
    {"name": "Model_ID", "type": "string"},
    {"name": "Description", "type": "string"},
    {"name": "Sources_Count", "type": "integer"},
    {"name": "Status", "type": "string"},
    {"name": "Updated_UTC", "type": "string"},
]


def record_managed_agent_105(
    registry_path: str | Path,
    *,
    agent_id: str,
    base_agent: str,
    model_id: str,
    description: str = "",
    sources_count: int = 0,
    status: str = "ACTIVE",
) -> Dict[str, Any]:
    target = Path(registry_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    with ResilientPIDLock(str(target), timeout_seconds=10):
        if target.is_file():
            doc = json.loads(target.read_text(encoding="utf-8"))
        else:
            doc = bejson_core_create_105(record_type="ManagedAgentRegistry", fields=REGISTRY_FIELDS)
        bejson_core_add_record_105(
            doc,
            [str(agent_id), str(base_agent), str(model_id), str(description), int(sources_count), str(status), ts],
        )
        verdict = validate_bejson(doc)
        if not verdict.valid:
            raise ValueError(f"Managed agent registry failed BEJSON 105 validation: {verdict.errors}")
        bejson_core_atomic_write(str(target), doc)
        return doc


def read_managed_agent_registry_105(registry_path: str | Path) -> List[Dict[str, Any]]:
    doc = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    fmap = bejson_core_get_field_map(doc)
    return [{"record_uuid": r[0], **{k: r[idx] for k, idx in fmap.items()}} for r in doc.get("Values", [])]
