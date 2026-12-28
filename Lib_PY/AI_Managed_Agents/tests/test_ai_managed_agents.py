"""
Library:         test_ai_managed_agents.py
Family:          AI_Managed_Agents
Module Purpose:  Unit, wire-mock CRUD/fork, reserved-prefix, local bundler, and BEJSON 105 registry tests for Lib_PY/AI_Managed_Agents.
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   f9c8336c-0c5f-47b2-9887-3b7f83dd58e2
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
for _p in (
    str(_REPO_ROOT / "Lib_PY" / "AI_Managed_Agents"),
    str(_REPO_ROOT / "Lib_PY" / "AI_Core"),
    str(_REPO_ROOT / "Lib_PY" / "Core"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_AI_Core_client_geminiagents import GeminiAgentsClient  # noqa: E402
from lib_bejson_AI_Managed_Agents_client import AIManagedAgentsClient  # noqa: E402
from lib_bejson_AI_Managed_Agents_errors import (  # noqa: E402
    AIManagedAgentException,
    E_MANAGED_AGENT_INVALID_MODEL,
    E_MANAGED_AGENT_RESERVED_PREFIX,
)
from lib_bejson_AI_Managed_Agents_registry import (  # noqa: E402
    read_managed_agent_registry_105,
    record_managed_agent_105,
)
from lib_bejson_AI_Managed_Agents_schemas import (  # noqa: E402
    build_create_agent_payload,
    bundle_local_agent_sources,
    validate_managed_agent_id,
)


class _FakeResp:
    def __init__(self, payload: Any) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeResp":
        return self

    def __exit__(self, *args: Any) -> None:
        return None


class AIManagedAgentsTests(unittest.TestCase):
    def test_reserved_prefixes_and_models_validated(self) -> None:
        for bad in ("google-bot", "Gemini-helper", "antigravity-custom", "kaggle-runner"):
            with self.assertRaises(AIManagedAgentException) as ctx:
                validate_managed_agent_id(bad)
            self.assertEqual(ctx.exception.error_code, E_MANAGED_AGENT_RESERVED_PREFIX)

        with self.assertRaises(AIManagedAgentException) as m_ctx:
            build_create_agent_payload(agent_id="data-analyst", model="gpt-4o")
        self.assertEqual(m_ctx.exception.error_code, E_MANAGED_AGENT_INVALID_MODEL)

    def test_local_agents_md_and_skills_bundler(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            agents_md = root / "AGENTS.md"
            agents_md.write_text("# Rules\nBe concise.", encoding="utf-8")
            sk_dir = root / "skills" / "slide-maker"
            sk_dir.mkdir(parents=True)
            (sk_dir / "SKILL.md").write_text("---\nname: slide-maker\n---\nMake slides.", encoding="utf-8")
            sources = bundle_local_agent_sources(
                agents_md_path=agents_md,
                skills_dir=root / "skills",
                repositories=[{"source": "https://github.com/my-org/templates", "target": "/workspace/templates"}],
            )
            self.assertEqual(len(sources), 3)
            self.assertEqual(sources[0]["target"], ".agents/AGENTS.md")
            self.assertEqual(sources[1]["target"], ".agents/skills/slide-maker/SKILL.md")
            self.assertEqual(sources[2]["type"], "repository")

    def test_crud_fork_invoke_and_delegation(self) -> None:
        log: List[str] = []

        def fake_open(req: Any, timeout: float = 60.0) -> _FakeResp:
            log.append(f"{req.get_method()} {req.full_url}")
            if req.get_method() == "POST" and req.full_url.endswith("/agents"):
                body = json.loads(req.data.decode("utf-8"))
                return _FakeResp({"id": body["id"], "base_agent": body["base_agent"]})
            if req.get_method() == "GET" and req.full_url.endswith("/agents"):
                return _FakeResp({"agents": [{"id": "data-analyst", "description": "Analyst"}]})
            if req.get_method() == "GET" and "/agents/data-analyst" in req.full_url:
                return _FakeResp({"id": "data-analyst"})
            if req.get_method() == "DELETE" and "/agents/data-analyst" in req.full_url:
                return _FakeResp({})
            if req.get_method() == "POST" and req.full_url.endswith("/interactions"):
                return _FakeResp({"output_text": "Q1 summary table ready"})
            raise AssertionError(f"Unexpected: {req.get_method()} {req.full_url}")

        client = AIManagedAgentsClient(api_key="STATIC_KEY", opener=fake_open)
        created = client.create_agent(agent_id="data-analyst", system_instruction="Analyze data.")
        self.assertEqual(created["id"], "data-analyst")
        forked = client.fork_agent_from_environment(agent_id="forked-analyst", environment_id="env_123")
        self.assertEqual(forked["id"], "forked-analyst")
        self.assertEqual(len(client.list_agents()), 1)
        self.assertEqual(client.get_agent("data-analyst")["id"], "data-analyst")
        res = client.invoke_agent(agent_id="data-analyst", prompt="Summarize Q1", tools=[{"type": "code_execution"}])
        self.assertEqual(res["output_text"], "Q1 summary table ready")
        client.delete_agent("data-analyst")
        self.assertIsInstance(client.build_streaming_client(), GeminiAgentsClient)

    def test_bejson_105_registry_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            reg = Path(td) / "managed_agents.105.bejson"
            record_managed_agent_105(
                reg,
                agent_id="data-analyst",
                base_agent="antigravity-preview-09-2026",
                model_id="gemini-4-hydrogen",
                sources_count=2,
            )
            rows = read_managed_agent_registry_105(reg)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["Agent_ID"], "data-analyst")
            self.assertEqual(rows[0]["Sources_Count"], 2)


if __name__ == "__main__":
    unittest.main()
