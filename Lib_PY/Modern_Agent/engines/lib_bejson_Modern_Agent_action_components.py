"""
Release_Version: 320
lib_bejson_Modern_Agent_action_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 5 action engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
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
