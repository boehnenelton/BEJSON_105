"""
Library:         lib_bejson_AI_Managed_Agents_errors.py
Family:          AI_Managed_Agents
Module Purpose:  Canonical error code registry (830-842; reserved 843-849) for Lib_PY/AI_Managed_Agents.
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 350
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   c7fdc74c-8eb4-4f19-b3de-58618b5db4fd
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

from typing import Optional

VERSION = "1.0.0"

E_MANAGED_AGENT_INVALID_ID = 830
E_MANAGED_AGENT_RESERVED_PREFIX = 831
E_MANAGED_AGENT_INVALID_BASE = 832
E_MANAGED_AGENT_INVALID_MODEL = 833
E_MANAGED_AGENT_INVALID_SOURCE = 834
E_MANAGED_AGENT_INVALID_NETWORK = 835
E_MANAGED_AGENT_AUTH_NO_KEYS = 836
E_MANAGED_AGENT_NOT_FOUND = 837
E_MANAGED_AGENT_CONFLICT = 838
E_MANAGED_AGENT_API_BAD_REQUEST = 839
E_MANAGED_AGENT_RATE_LIMITED = 840
E_MANAGED_AGENT_TRANSPORT_ERROR = 841
E_MANAGED_AGENT_BUNDLE_ERROR = 842


class AIManagedAgentException(Exception):
    """Base exception for AI_Managed_Agents lifecycle, bundling, and transport errors."""

    def __init__(self, error_code: int, message: str, *, http_status: Optional[int] = None) -> None:
        self.error_code = int(error_code)
        self.message = str(message)
        self.http_status = http_status
        super().__init__(f"[{self.error_code}] {self.message}")


AI_Managed_Agent_Exception = AIManagedAgentException
