"""
Library:         lib_bejson_modern_agent_errors.py
Family:          Modern_Agent
Description:     Agent error registry (codes 520-579, Agent Core range reserved in libraries_105); Core codes are reused, never redefined
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   42acaf02-19ee-4b7b-94d6-9a1a48d38105
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[0])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
VERSION = "10104"

(AGENT_ERROR_RANGE_MINIMUM, AGENT_ERROR_RANGE_MAXIMUM) = (700, 759)

# Persistence
E_AGENT_ROW_DIGEST_MISMATCH = 701
E_AGENT_SHARD_CHAIN_BROKEN = 702
E_AGENT_SHARD_SEAL_VIOLATION = 703
E_AGENT_MIGRATION_FAILED = 704
E_AGENT_RECONCILE_FAILED = 705
# Process
E_AGENT_PROCESS_SPAWN_FAIL = 711
E_AGENT_PROCESS_ORPHAN_DETECTED = 712
E_AGENT_PROCESS_TIMEOUT = 713
E_AGENT_FD_LEAK = 714
E_AGENT_ESCAPEE_UNVERIFIED = 715
E_AGENT_PROBE_STATE_LOST = 716
# Network
E_AGENT_STREAM_OVERFLOW = 721
E_AGENT_AUTH_MISSING = 722
E_AGENT_QUERY_AUTH_LEAK_PREVENTED = 723
E_AGENT_PROVIDER_RETRY_EXHAUSTED = 724
E_AGENT_STREAM_DEADLINE = 725
E_AGENT_PROVIDER_CIRCUIT_OPEN = 726
E_AGENT_PROVIDER_RESPONSE_INVALID = 727
E_AGENT_PROVIDER_REQUEST_REJECTED = 728
# State
E_AGENT_GRAPH_POINTER_DESYNC = 731
E_AGENT_REVERT_LOCK_VIOLATION = 732
E_AGENT_SESSION_ISOLATION_BREACH = 733
E_AGENT_INVALID_STATE_TRANSITION = 734
E_AGENT_TOOL_LOOP_DEPTH_EXCEEDED = 735
E_AGENT_TURN_CANCELLED = 736
E_AGENT_SIDE_EFFECT_OUTCOME_UNKNOWN = 737
E_AGENT_TURN_IN_PROGRESS = 738
E_AGENT_SHUTDOWN_IN_PROGRESS = 739
# Security
E_AGENT_GATEKEEPER_DENIED = 741
E_AGENT_DELEGATION_ESCALATION = 742
E_AGENT_GATE_BYPASS = 743
E_AGENT_CAPABILITY_TOKEN_INVALID = 744
E_AGENT_CONFIRMATION_DECLINED = 745
E_AGENT_CONTAINMENT_UNAVAILABLE = 746
E_AGENT_PATH_CONFINEMENT_VIOLATION = 747
E_AGENT_UNKNOWN_TOOL = 748
# Registry
E_AGENT_ENGINE_DISABLED = 751
E_AGENT_GATE_DISABLED_CASCADE = 752
E_AGENT_ENGINE_SWITCH_FAILED = 753
E_AGENT_NO_HEALTHY_ENGINE = 754
E_AGENT_ENGINE_PATH_REJECTED = 755
E_AGENT_PROVIDER_CAPABILITY_MISSING = 756  # selected provider path cannot carry tools, or the adapter self-check failed
E_AGENT_ACTION_PARSE_FAILED = 757  # malformed, truncated, unsupported or oversize action tag; the whole turn is rejected
E_AGENT_FREE_MODELS_FETCH_FAILED = 758  # OpenRouter model list could not be fetched (network, HTTP status, timeout)
E_AGENT_FREE_MODELS_BAD_RESPONSE = 759  # OpenRouter model list had an unexpected shape; nothing was written

CLI_EXIT_CODES = {
    "EXIT_SUCCESS": 0,
    "EXIT_PATH_SELECTION_FAILURE": 10,
    "EXIT_ENVIRONMENT_FAILURE": 20,
    "EXIT_SCHEMA_VALIDATION_FAILURE": 30,
}
EXIT_SUCCESS = CLI_EXIT_CODES["EXIT_SUCCESS"]
EXIT_PATH_SELECTION_FAILURE = CLI_EXIT_CODES["EXIT_PATH_SELECTION_FAILURE"]
EXIT_ENVIRONMENT_FAILURE = CLI_EXIT_CODES["EXIT_ENVIRONMENT_FAILURE"]
EXIT_SCHEMA_VALIDATION_FAILURE = CLI_EXIT_CODES["EXIT_SCHEMA_VALIDATION_FAILURE"]


def agent_error_registry() -> dict:
    """Return {constant_name: code} for every agent-defined error."""
    return {
        constant_name: constant_value
        for constant_name, constant_value in globals().items()
        if constant_name.startswith("E_AGENT_") and isinstance(constant_value, int)
    }


class AgentError(Exception):
    """Raised for agent-layer failures; carries a numeric registry code."""

    def __init__(self, message: str, code: int):
        super().__init__(message)
        self.code = code
