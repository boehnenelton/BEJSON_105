"""
Library:         lib_bejson_modern_agent_action_components.py
Family:          Modern_Agent
Description:     Default implementations of Tier 5 action and gatekeeper interfaces (selected via config only)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   7d696c72-95c2-4429-bdd0-b9461aedd79b
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from action.lib_bejson_Modern_Agent_capability_tokens import HmacCapabilityTokenManager
from action.lib_bejson_Modern_Agent_containment import DefaultContainment
from action.lib_bejson_Modern_Agent_gatekeeper import DefaultGatekeeper, PolicyConfirmationDispatcher
from action.lib_bejson_Modern_Agent_tool_executor import DefaultToolExecutor

VERSION = 10102

DefaultCapabilityTokens = HmacCapabilityTokenManager
DefaultConfirmationDispatcher = PolicyConfirmationDispatcher
DefaultActionGatekeeper = DefaultGatekeeper
DefaultProcessContainment = DefaultContainment
DefaultActionExecutor = DefaultToolExecutor
