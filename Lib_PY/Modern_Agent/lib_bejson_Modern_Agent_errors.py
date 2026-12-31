"""
Release_Version: 350
errors.py | Agent error registry (codes 520-599, Agent Core range reserved in libraries_105); Core codes are reused, never redefined | 10109 | 2026-12-03 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_errors.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_errors module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  0f5b34db-2e8a-4d7e-951b-7d745d02de57
"""
VERSION = 10109

AGENT_ERROR_RANGE_MINIMUM = int(700)
AGENT_ERROR_RANGE_MAXIMUM = int(809)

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

# HUD (Tier 7) — 587 permanently reserved-unused (native "TIMEOUT" token)
E_AGENT_HUD_DISABLED = 790               # subsystem/component off -> legacy stdin/stdout loop
E_AGENT_HUD_RENDER_OVERFLOW = 791        # strict guard: main >57 / submenu >46 visible cols
E_AGENT_HUD_SLOT_COLLISION = 792         # duplicate slot_id/hotkey or unknown router_component_name
E_AGENT_HUD_ENGINE_UNAVAILABLE = 793     # renderer + all .fallbacks unhealthy
E_AGENT_HUD_SWAP_FAILED = 794            # live viewport swap failed during hud_start()
E_AGENT_HUD_REPLAY_CORRUPT = 795         # replay schema/digest/gap-marker validation failure
E_AGENT_HUD_CAPABILITY_UNSUPPORTED = 796 # forced viewport conflicts with environment

EXIT_SUCCESS = 0
EXIT_PATH_SELECTION_FAILURE = 10
EXIT_ENVIRONMENT_FAILURE = 20
EXIT_SCHEMA_VALIDATION_FAILURE = 30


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
