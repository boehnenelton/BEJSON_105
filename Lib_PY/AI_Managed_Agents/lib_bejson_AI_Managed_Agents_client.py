"""
Library:         lib_bejson_AI_Managed_Agents_client.py
Family:          AI_Managed_Agents
Module Purpose:  Zero-dependency stdlib HTTPS client for /v1beta/agents CRUD + fork + override invocation, reusing AI_Core JITKeyHandler and GeminiAgentsClient.
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   4914765c-d38c-4cdb-9c4b-bf7af9a06a79
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import json
import logging
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Union

_THIS_DIR = Path(__file__).resolve().parent
_AI_CORE_DIR = _THIS_DIR.parent / "AI_Core"
for _p in (str(_THIS_DIR), str(_AI_CORE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_AI_Core_client_geminiagents import GeminiAgentsClient  # noqa: E402
from lib_bejson_AI_Core_features_common import redact_provider_error_text  # noqa: E402
from lib_bejson_AI_Core_jit_key_handler import JITKeyHandler  # noqa: E402
from lib_bejson_AI_Managed_Agents_errors import (  # noqa: E402
    AIManagedAgentException,
    E_MANAGED_AGENT_API_BAD_REQUEST,
    E_MANAGED_AGENT_AUTH_NO_KEYS,
    E_MANAGED_AGENT_CONFLICT,
    E_MANAGED_AGENT_NOT_FOUND,
    E_MANAGED_AGENT_RATE_LIMITED,
    E_MANAGED_AGENT_TRANSPORT_ERROR,
)
from lib_bejson_AI_Managed_Agents_schemas import (  # noqa: E402
    DEFAULT_AGENT_MODEL,
    DEFAULT_BASE_AGENT,
    build_create_agent_payload,
    validate_environment_source,
    validate_network_config,
)

VERSION = "1.0.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Managed_Agents_client")
DEFAULT_AGENTS_API_URL = "https://generativelanguage.googleapis.com/v1beta/agents"
DEFAULT_INTERACTIONS_API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class AIManagedAgentsClient:
    """Zero-dependency /v1beta/agents CRUD client that delegates streaming runs to AI_Core's GeminiAgentsClient."""

    def __init__(
        self,
        *,
        jit_key_handler: Optional[JITKeyHandler] = None,
        api_key: Optional[str] = None,
        agents_base_url: str = DEFAULT_AGENTS_API_URL,
        interactions_url: str = DEFAULT_INTERACTIONS_API_URL,
        timeout_seconds: float = 60.0,
        max_retries: int = 3,
        backoff_seconds: float = 0.5,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._jit_key_handler = jit_key_handler
        self._static_api_key = api_key
        self._agents_base_url = agents_base_url.rstrip("/")
        self._interactions_url = interactions_url.rstrip("/")
        self._timeout_seconds = float(timeout_seconds)
        self._max_retries = max(1, int(max_retries))
        self._backoff_seconds = float(backoff_seconds)
        self._urlopen = opener or urllib.request.urlopen

    def _acquire_api_key(self) -> str:
        if self._static_api_key:
            return self._static_api_key
        if self._jit_key_handler is not None:
            key = self._jit_key_handler.acquire_key(provider="gemini")
            if key:
                return key
        raise AIManagedAgentException(E_MANAGED_AGENT_AUTH_NO_KEYS, "No Gemini API key available.")

    def _request_json(self, method: str, url: str, payload: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        last_exc: Optional[Exception] = None
        for attempt in range(self._max_retries):
            api_key = self._acquire_api_key()
            headers = {"x-goog-api-key": api_key}
            if encoded is not None:
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=encoded, method=method, headers=headers)
            try:
                with self._urlopen(req, timeout=self._timeout_seconds) as resp:
                    raw = resp.read().decode("utf-8")
                    data = json.loads(raw) if raw.strip() else {}
                if self._jit_key_handler is not None:
                    self._jit_key_handler.record_success(api_key)
                return data if isinstance(data, dict) else {"data": data}
            except urllib.error.HTTPError as http_err:
                status = int(http_err.code)
                raw_err = ""
                try:
                    raw_err = http_err.read().decode("utf-8", errors="replace")
                except Exception:
                    pass
                safe_err = redact_provider_error_text(raw_err)
                if status == 400:
                    raise AIManagedAgentException(E_MANAGED_AGENT_API_BAD_REQUEST, safe_err or "HTTP 400", http_status=400) from http_err
                if status == 404:
                    raise AIManagedAgentException(E_MANAGED_AGENT_NOT_FOUND, safe_err or "Agent not found (404)", http_status=404) from http_err
                if status == 409:
                    raise AIManagedAgentException(E_MANAGED_AGENT_CONFLICT, safe_err or "Agent already exists (409)", http_status=409) from http_err
                if status in (401, 403):
                    if self._jit_key_handler is not None:
                        self._jit_key_handler.quarantine_key(api_key)
                    last_exc = AIManagedAgentException(E_MANAGED_AGENT_AUTH_NO_KEYS, f"Auth failed ({status}): {safe_err}", http_status=status)
                    continue
                if status == 429:
                    if self._jit_key_handler is not None:
                        self._jit_key_handler.mark_rate_limited(api_key)
                    last_exc = AIManagedAgentException(E_MANAGED_AGENT_RATE_LIMITED, f"Rate limited (429): {safe_err}", http_status=429)
                    if attempt + 1 < self._max_retries:
                        time.sleep(self._backoff_seconds * (2 ** attempt))
                    continue
                last_exc = AIManagedAgentException(E_MANAGED_AGENT_TRANSPORT_ERROR, f"HTTP {status}: {safe_err}", http_status=status)
                if attempt + 1 < self._max_retries:
                    time.sleep(self._backoff_seconds * (2 ** attempt))
            except AIManagedAgentException:
                raise
            except Exception as exc:
                if self._jit_key_handler is not None:
                    self._jit_key_handler.record_error(api_key)
                last_exc = AIManagedAgentException(E_MANAGED_AGENT_TRANSPORT_ERROR, redact_provider_error_text(str(exc)))
                if attempt + 1 < self._max_retries:
                    time.sleep(self._backoff_seconds * (2 ** attempt))
        assert last_exc is not None
        raise last_exc

    def create_agent(
        self,
        *,
        agent_id: str,
        base_agent: str = DEFAULT_BASE_AGENT,
        model: Optional[str] = DEFAULT_AGENT_MODEL,
        description: Optional[str] = None,
        system_instruction: Optional[str] = None,
        tools: Optional[Sequence[Mapping[str, Any]]] = None,
        base_environment: Optional[Union[str, Mapping[str, Any]]] = None,
    ) -> Dict[str, Any]:
        payload = build_create_agent_payload(
            agent_id=agent_id,
            base_agent=base_agent,
            model=model,
            description=description,
            system_instruction=system_instruction,
            tools=tools,
            base_environment=base_environment,
        )
        return self._request_json("POST", self._agents_base_url, payload)

    def fork_agent_from_environment(
        self,
        *,
        agent_id: str,
        environment_id: str,
        base_agent: str = DEFAULT_BASE_AGENT,
        model: Optional[str] = DEFAULT_AGENT_MODEL,
        system_instruction: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fork an existing remote interaction environment_id into a reusable named managed agent."""
        return self.create_agent(
            agent_id=agent_id,
            base_agent=base_agent,
            model=model,
            description=description,
            system_instruction=system_instruction,
            base_environment=str(environment_id),
        )

    def list_agents(self) -> List[Dict[str, Any]]:
        data = self._request_json("GET", self._agents_base_url)
        agents = data.get("agents", [])
        return list(agents) if isinstance(agents, list) else []

    def get_agent(self, agent_id: str) -> Dict[str, Any]:
        safe_id = urllib.parse.quote(str(agent_id), safe="")
        return self._request_json("GET", f"{self._agents_base_url}/{safe_id}")

    def delete_agent(self, agent_id: str) -> Dict[str, Any]:
        safe_id = urllib.parse.quote(str(agent_id), safe="")
        return self._request_json("DELETE", f"{self._agents_base_url}/{safe_id}")

    def invoke_agent(
        self,
        *,
        agent_id: str,
        prompt: str,
        system_instruction: Optional[str] = None,
        tools: Optional[Sequence[Mapping[str, Any]]] = None,
        sources: Optional[Sequence[Mapping[str, Any]]] = None,
        network: Optional[Mapping[str, Any]] = None,
        previous_interaction_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Invoke a named managed agent (or base agent inline) with optional per-run overrides."""
        payload: Dict[str, Any] = {
            "agent": str(agent_id),
            "input": str(prompt),
        }
        if system_instruction is not None:
            payload["system_instruction"] = str(system_instruction)
        if tools is not None:
            payload["tools"] = [dict(t) for t in tools]
        if previous_interaction_id:
            payload["previous_interaction_id"] = str(previous_interaction_id)
        if sources is not None or network is not None:
            env: Dict[str, Any] = {"type": "remote"}
            if sources is not None:
                env["sources"] = [validate_environment_source(s) for s in sources]
            if network is not None:
                env["network"] = validate_network_config(network)
            payload["environment"] = env
        else:
            payload["environment"] = "remote"
        return self._request_json("POST", self._interactions_url, payload)

    def build_streaming_client(self, **kwargs: Any) -> GeminiAgentsClient:
        """Return AI_Core's existing GeminiAgentsClient for SSE streaming with watchdogs (zero duplication)."""
        return GeminiAgentsClient(**kwargs)


AI_Managed_Agents_Client = AIManagedAgentsClient
