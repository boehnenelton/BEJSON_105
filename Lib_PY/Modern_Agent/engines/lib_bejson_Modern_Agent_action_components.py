"""
Release_Version: 350
lib_bejson_Modern_Agent_action_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 5 action engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_action_components.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_action_components module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  f3044e57-cf6a-428c-8fcb-8391c1bce34e
"""
from Lib_PY.Modern_Agent.engines.action.lib_bejson_Modern_Agent_engine_action_confirm_threshold import ThresholdCallbackDispatcherEngine
from Lib_PY.Modern_Agent.engines.action.lib_bejson_Modern_Agent_engine_action_containment_envscrub import EnvScrubContainmentEngine
from Lib_PY.Modern_Agent.engines.action.lib_bejson_Modern_Agent_engine_action_gatekeeper_shlex import ShlexConfinementGatekeeperEngine
from Lib_PY.Modern_Agent.engines.action.lib_bejson_Modern_Agent_engine_action_tokens_hmac import HmacSha256CapabilityTokenEngine
from Lib_PY.Modern_Agent.engines.action.lib_bejson_Modern_Agent_engine_action_tools_core4 import Core4ToolExecutorEngine

VERSION = 10108
DEPRECATED_SHIM = True

DefaultCapabilityTokens = HmacSha256CapabilityTokenEngine
DefaultConfirmationDispatcher = ThresholdCallbackDispatcherEngine
DefaultActionGatekeeper = ShlexConfinementGatekeeperEngine
DefaultProcessContainment = EnvScrubContainmentEngine
DefaultActionExecutor = Core4ToolExecutorEngine
