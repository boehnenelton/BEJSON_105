"""
Library:         lib_bejson_modern_agent_state_machine.py
Family:          Modern_Agent
Description:     Modern_Agent family module (lib_bejson_modern_agent_state_machine.py).
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   2e1cd0cf-4df0-4cfd-b49b-526f8082d318
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from typing import Dict

from lib_bejson_Modern_Agent_errors import (
    E_AGENT_INVALID_STATE_TRANSITION, E_AGENT_TOOL_LOOP_DEPTH_EXCEEDED, AgentError,
)
from spi.lib_bejson_Modern_Agent_interfaces import (
    AGENT_STATE_CANCELLING, AGENT_STATE_COMMITTING_TURN_TRANSACTION, AGENT_STATE_DISPATCHING_PROVIDER,
    AGENT_STATE_IDLE, AGENT_STATE_RECOVERING_ERROR, AGENT_STATE_TERMINATED, AGENT_STATE_TERMINATING,
    AGENT_STATE_USER_PROMPT_INGESTED, STATE_TRANSITION_MAP,
)

VERSION = 10102
DEFAULT_MAX_TOOL_ITERATIONS = 16
TURN_BOUNDARY_STATES = frozenset({
    AGENT_STATE_IDLE, AGENT_STATE_USER_PROMPT_INGESTED, AGENT_STATE_CANCELLING,
    AGENT_STATE_RECOVERING_ERROR, AGENT_STATE_TERMINATING, AGENT_STATE_TERMINATED,
})


class StateMachineValidator:
    def __init__(self, max_tool_iterations: int = DEFAULT_MAX_TOOL_ITERATIONS):
        self.max_tool_iterations = max_tool_iterations
        self._iteration_count_by_session: Dict[str, int] = {}

    def validate_transition(self, session_uuid: str, current_state: str, target_state: str) -> None:
        """Enforces legal state transitions and bounds consecutive tool dispatch iterations."""
        allowed_targets = STATE_TRANSITION_MAP.get(current_state, set())
        if target_state not in allowed_targets:
            raise AgentError(
                f"illegal state transition from {current_state} to {target_state}",
                E_AGENT_INVALID_STATE_TRANSITION,
            )

        # Track tool loop iteration count on COMMITTING_TURN_TRANSACTION -> DISPATCHING_PROVIDER
        if (current_state == AGENT_STATE_COMMITTING_TURN_TRANSACTION
                and target_state == AGENT_STATE_DISPATCHING_PROVIDER):
            current_count = self._iteration_count_by_session.get(session_uuid, 0) + 1
            if current_count > self.max_tool_iterations:
                self._iteration_count_by_session[session_uuid] = 0
                raise AgentError(
                    f"max tool loop depth ({self.max_tool_iterations}) exceeded for session {session_uuid}",
                    E_AGENT_TOOL_LOOP_DEPTH_EXCEEDED,
                )
            self._iteration_count_by_session[session_uuid] = current_count
        elif target_state in TURN_BOUNDARY_STATES:
            # Reset only when the turn ends; intermediate tool-cycle states keep the count
            self._iteration_count_by_session[session_uuid] = 0

    def reset_session(self, session_uuid: str) -> None:
        self._iteration_count_by_session.pop(session_uuid, None)
