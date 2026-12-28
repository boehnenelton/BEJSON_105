"""
Library:         __init__.py
Family:          AI_Managed_Agents
Module Purpose:  Barrel entry point exporting Lib_PY/AI_Managed_Agents.
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   dbbcd644-55c5-4dc3-ac8c-49970a022215
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from lib_bejson_AI_Managed_Agents_client import AIManagedAgentsClient, AI_Managed_Agents_Client  # noqa: E402, F401
from lib_bejson_AI_Managed_Agents_errors import (  # noqa: E402, F401
    AIManagedAgentException,
    AI_Managed_Agent_Exception,
    E_MANAGED_AGENT_API_BAD_REQUEST,
    E_MANAGED_AGENT_AUTH_NO_KEYS,
    E_MANAGED_AGENT_BUNDLE_ERROR,
    E_MANAGED_AGENT_CONFLICT,
    E_MANAGED_AGENT_INVALID_BASE,
    E_MANAGED_AGENT_INVALID_ID,
    E_MANAGED_AGENT_INVALID_MODEL,
    E_MANAGED_AGENT_INVALID_NETWORK,
    E_MANAGED_AGENT_INVALID_SOURCE,
    E_MANAGED_AGENT_NOT_FOUND,
    E_MANAGED_AGENT_RATE_LIMITED,
    E_MANAGED_AGENT_RESERVED_PREFIX,
    E_MANAGED_AGENT_TRANSPORT_ERROR,
)
from lib_bejson_AI_Managed_Agents_registry import (  # noqa: E402, F401
    read_managed_agent_registry_105,
    record_managed_agent_105,
)
from lib_bejson_AI_Managed_Agents_schemas import (  # noqa: E402, F401
    Build_Create_Agent_Payload,
    Bundle_Local_Agent_Sources,
    DEFAULT_AGENT_MODEL,
    DEFAULT_BASE_AGENT,
    RESERVED_AGENT_ID_PREFIXES,
    SUPPORTED_AGENT_MODELS,
    Validate_Managed_Agent_ID,
    build_create_agent_payload,
    bundle_local_agent_sources,
    validate_managed_agent_id,
)

VERSION = "1.0.0"
