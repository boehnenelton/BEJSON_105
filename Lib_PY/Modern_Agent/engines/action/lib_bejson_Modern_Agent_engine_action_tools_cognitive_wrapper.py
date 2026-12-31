"""
Release_Version: 350
lib_bejson_Modern_Agent_engine_action_tools_cognitive_wrapper.py | Gatekeeper-wrapped Format 105 cognitive tool executor decorator | 10109 | 2026-11-30 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_engine_action_tools_cognitive_wrapper.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_engine_action_tools_cognitive_wrapper module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  8cf84df1-6612-4029-b91b-d269731af727
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Mapping, Optional

from Lib_PY.Modern_Agent.lib_bejson_Modern_Agent_errors import E_AGENT_UNKNOWN_TOOL, AgentError
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import (
    ActionRequest,
    AuthorizationDecision,
    EngineLifecycleMixin,
    GatekeeperInterface,
    ToolDeclaration,
    ToolExecutionResult,
    ToolExecutorInterface,
)

VERSION = 10109

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_LIB_DIR = _PROJECT_ROOT
for _p in (
    _LIB_DIR / "Core",
    _LIB_DIR / "AI_Core",
    _LIB_DIR / "AI_Extensions",
    _LIB_DIR / "AI_Extensions/cognitive_core_adapter",
    _LIB_DIR / "AI_Extensions/tool_cognitive_ops",
):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_AI_Extensions_cognitive_adapter import (  # noqa: E402
    CognitiveMFDB105Adapter,
    load_cognitive_gate,
)
from lib_bejson_AI_Extensions_cognitive_tools import (  # noqa: E402
    COGNITIVE_TOOL_NAMES,
    build_cognitive_tool_declarations,
    execute_cognitive_tool,
)


class CognitiveToolExecutorWrapper(EngineLifecycleMixin, ToolExecutorInterface):
    """Decorator over ToolExecutorInterface routing cognitive_* tools through Gatekeeper and Format 105 MFDB."""

    def __init__(
        self,
        inner: ToolExecutorInterface,
        gatekeeper: Optional[GatekeeperInterface] = None,
        config_dir: Optional[Path | str] = None,
        base_dir: Optional[Path | str] = None,
        config_manager: Any = None,
        config: Any = None,
        **ignored: Any,
    ) -> None:
        self.inner = inner
        self.gatekeeper = gatekeeper or getattr(inner, "gatekeeper", None)
        self.config_dir = Path(config_dir) if config_dir else (_PROJECT_ROOT / "config")
        self.base_dir = Path(base_dir) if base_dir else _PROJECT_ROOT
        self.config_manager = config_manager

    def tool_declarations(self) -> tuple:
        base_decls = tuple(self.inner.tool_declarations())
        cog_decls = tuple(
            ToolDeclaration(
                tool_name=d["name"],
                description_text=d["description"],
                parameters_schema=d["parameters"],
            )
            for d in build_cognitive_tool_declarations()
        )
        return base_decls + cog_decls

    async def execute(
        self,
        action_request: ActionRequest,
        decision: AuthorizationDecision,
        environment: Mapping[str, str],
    ) -> ToolExecutionResult:
        tool_name = action_request.tool_call.tool_name
        if not tool_name.startswith("cognitive_"):
            return await self.inner.execute(action_request, decision, environment)

        if self.gatekeeper is None:
            raise AgentError("CognitiveToolExecutorWrapper requires a GatekeeperInterface", E_AGENT_UNKNOWN_TOOL)
        self.gatekeeper.consume_decision(decision, action_request)
        started = time.monotonic()

        if tool_name not in COGNITIVE_TOOL_NAMES:
            raise AgentError(f"Unknown cognitive tool: {tool_name!r}", E_AGENT_UNKNOWN_TOOL)

        gate = load_cognitive_gate(self.config_dir)
        if not gate.get("enabled", False):
            payload = {"ok": False, "error": "gate_disabled", "gate": "enabled"}
            return ToolExecutionResult(
                output_text=json.dumps(payload),
                exit_code=1,
                duration_ms=int((time.monotonic() - started) * 1000),
            )

        adapter = CognitiveMFDB105Adapter.from_gate(gate, base_dir=self.base_dir)
        if adapter is None:
            payload = {"ok": False, "error": "cognitive_manifest_unavailable"}
            return ToolExecutionResult(
                output_text=json.dumps(payload),
                exit_code=1,
                duration_ms=int((time.monotonic() - started) * 1000),
            )

        result = execute_cognitive_tool(tool_name, dict(action_request.tool_call.arguments), adapter, gate)
        return ToolExecutionResult(
            output_text=json.dumps(result, sort_keys=True),
            exit_code=0 if result.get("ok") else 1,
            duration_ms=int((time.monotonic() - started) * 1000),
        )
