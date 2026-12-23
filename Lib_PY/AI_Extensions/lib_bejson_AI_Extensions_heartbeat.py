"""
Library:         lib_bejson_AI_Extensions_heartbeat.py
Family:          AI_Extensions
Module Purpose:  Reusable async heartbeat, 10-minute idle timeout watchdog, and
                 multi-turn goal-driven execution engine backed by AI_Core
                 (AIDispatcher, InteractionsSessionCoordinator, AIEnvVault,
                 JITKeyHandler) and BEJSON 105a Core bridge persistence.
Architecture:    BEJSON 105 Multi-AI Gateway (AI_Extensions: Async Heartbeat & Goal Loop)
Version:         1.2.0
Release_Version: 320
Date:            2026-12-20
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
License:         PolyForm-Noncommercial-1.0.0
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   3f8c2e14-6b91-4d72-8a05-9c4e1b7d2f63
"""
from __future__ import annotations

import asyncio
import logging
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_AI_CORE_DIR = Path(__file__).resolve().parent.parent / "AI_Core"
if str(_AI_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_AI_CORE_DIR))

from lib_bejson_AI_Core_core_bridge import (  # noqa: E402
    core_add_record,
    core_field_map,
    core_load,
    core_lock,
    core_new_document,
    core_save,
    core_validate,
)
from lib_bejson_AI_Core_dispatcher import (  # noqa: E402
    AIDispatcher,
    Get_Interaction_ID,
    Get_Response_Text,
)
from lib_bejson_AI_Core_env_vault import AIEnvVault  # noqa: E402
from lib_bejson_AI_Core_errors import AIException  # noqa: E402
from lib_bejson_AI_Core_interactions_session import InteractionsSessionCoordinator  # noqa: E402
from lib_bejson_AI_Core_jit_key_handler import JITKeyHandler, mask_key  # noqa: E402
from lib_bejson_AI_Core_models import Resolve_Model_Identifier  # noqa: E402
from lib_bejson_AI_Core_preprocessor import AIPreprocessor  # noqa: E402
from lib_bejson_AI_Core_tooling_registry import AIGlobalConfigManager, ToolingRegistry  # noqa: E402

VERSION = "1.2.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Extensions_heartbeat")

DEFAULT_HEARTBEAT_INTERVAL_SEC: float = 2.0
DEFAULT_IDLE_TIMEOUT_SEC: float = 600.0  # 10 minutes
DEFAULT_MAX_CONSECUTIVE_ERRORS: int = 5
DEFAULT_RETRY_BACKOFF_SEC: float = 3.0

HEARTBEAT_STATE_FIELDS: List[Tuple[str, str]] = [
    ("goal_text", "string"),
    ("status", "string"),
    ("turn_count", "integer"),
    ("beat_count", "integer"),
    ("model_id", "string"),
    ("interaction_id", "string"),
    ("next_step", "string"),
    ("started_at", "string"),
    ("updated_at", "string"),
]

GOAL_SYSTEM_INSTRUCTION: str = (
    "You are an autonomous, multi-turn, goal-driven agent running on an async heartbeat. "
    "Work through the user's goal step by step across as many turns as needed until the entire goal "
    "is genuinely completed. Do not stop early.\n\n"
    "At the very end of EVERY response, you MUST emit exactly one status tag on its own line:\n"
    "- If more work remains:\n"
    "  [GOAL_STATUS: CONTINUE | NEXT: <concrete next step to execute on the next turn>]\n"
    "- If the goal is fully complete:\n"
    "  [GOAL_STATUS: COMPLETE]\n"
    "- Only if genuinely blocked on missing user input or external credentials:\n"
    "  [GOAL_STATUS: BLOCKED | REASON: <concise reason>]\n"
)

_STATUS_RE = re.compile(
    r"\[GOAL_STATUS:\s*(CONTINUE|COMPLETE|BLOCKED)(?:\s*\|\s*(?:NEXT|REASON):\s*(.+?))?\s*\]",
    re.IGNORECASE,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_goal_status(reply_text: str) -> Tuple[str, str]:
    """Extract the final [GOAL_STATUS: ...] tag as (status, detail)."""
    matches = list(_STATUS_RE.finditer(reply_text or ""))
    if not matches:
        return ("CONTINUE", "Continue executing the remaining steps toward the goal.")
    last = matches[-1]
    return (last.group(1).upper(), (last.group(2) or "").strip())


def persist_heartbeat_state(
    state_file: Path,
    goal: str,
    status: str,
    turn: int,
    beats: int,
    model: str,
    interaction_id: str,
    next_step: str,
    started_at: str,
    owner_name: str = "lib_bejson_AI_Extensions_heartbeat",
) -> None:
    """Atomically write BEJSON 105a heartbeat state guarded by Core ResilientPIDLock."""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_document = core_new_document(
        "105a",
        "HeartbeatGoalState",
        HEARTBEAT_STATE_FIELDS,
        Owner_Module=owner_name,
        Heartbeat_Version=VERSION,
    )
    core_add_record(
        state_document,
        {
            "goal_text": goal,
            "status": status,
            "turn_count": int(turn),
            "beat_count": int(beats),
            "model_id": model,
            "interaction_id": interaction_id or "",
            "next_step": next_step or "",
            "started_at": started_at,
            "updated_at": _utc_now_iso(),
        },
    )
    validation_errors = core_validate(state_document)
    if validation_errors:
        _LOGGER.warning("Heartbeat state BEJSON validation warnings: %s", validation_errors)
    with core_lock(state_file):
        core_save(state_file, state_document)


def read_heartbeat_state(state_file: Path | str) -> Dict[str, Any]:
    """Read the latest BEJSON 105a heartbeat telemetry row using ResilientPIDLock + O(1) field_map."""
    state_result: Dict[str, Any] = {
        "goal_text": "",
        "status": "",
        "turn_count": 0,
        "beat_count": 0,
        "model_id": "",
        "interaction_id": "",
        "next_step": "",
        "started_at": "",
        "updated_at": "",
    }
    state_path = Path(state_file)
    if not state_path.is_file():
        return state_result
    try:
        with core_lock(state_path):
            state_document = core_load(state_path)
        field_map = core_field_map(state_document)
        document_rows = state_document.get("Values") or []
        if not document_rows:
            return state_result
        latest_state_row = document_rows[-1]
        for state_field_name, _ in HEARTBEAT_STATE_FIELDS:
            if (
                state_field_name in field_map
                and field_map[state_field_name] < len(latest_state_row)
                and latest_state_row[field_map[state_field_name]] is not None
            ):
                state_result[state_field_name] = latest_state_row[field_map[state_field_name]]
    except Exception as error_detail:
        _LOGGER.debug("Failed to read heartbeat state %s: %s", state_path, error_detail)
    return state_result


class AICoreHeartbeat:
    """
    Async heartbeat controller + multi-turn goal-driven executor for AI_Core.

    Features:
      - Auto-starting async chat heartbeat with configurable idle timeout (default 10m / 600s).
      - Multi-turn goal-driven execution loop that continues until [GOAL_STATUS: COMPLETE].
      - Model-bound Gemini Interactions session chaining via InteractionsSessionCoordinator.
      - Secure environment key resolution via AIEnvVault + JITKeyHandler.
      - Atomic BEJSON 105a state persistence via Core bridge + ResilientPIDLock.
    """

    def __init__(
        self,
        state_file: Path,
        ai_global_config_file: Path,
        provider: str = "geminiinteractions",
        model: str = "gemini-3.6-flash",
        interval_sec: float = DEFAULT_HEARTBEAT_INTERVAL_SEC,
        idle_timeout_sec: float = DEFAULT_IDLE_TIMEOUT_SEC,
        max_turns: int = 0,
        max_consecutive_errors: int = DEFAULT_MAX_CONSECUTIVE_ERRORS,
        retry_backoff_sec: float = DEFAULT_RETRY_BACKOFF_SEC,
        explicit_keys: Optional[List[str]] = None,
        vault_path: Optional[Path] = None,
        custom_provider_client: Optional[Any] = None,
        core_system_instruction: str = "",
        bubble_context_dir: Optional[Path] = None,
        bubble_config_dir: Optional[Path] = None,
        bubble_enabled: bool = False,
        bubble_rebuild_interval: Optional[int] = None,
    ) -> None:
        self.state_file = Path(state_file)
        self.provider = str(provider).strip().lower()
        self.model = Resolve_Model_Identifier(str(model))
        self.interval_sec = max(0.25, float(interval_sec))
        self.idle_timeout_sec = max(1.0, float(idle_timeout_sec))
        self.max_turns = max(0, int(max_turns))
        self.max_consecutive_errors = max(1, int(max_consecutive_errors))
        self.retry_backoff_sec = max(0.5, float(retry_backoff_sec))
        self.explicit_keys = explicit_keys
        self.vault_path = vault_path

        ai_global_config_file.parent.mkdir(parents=True, exist_ok=True)
        self.env_vault = AIEnvVault()
        self.key_handler = JITKeyHandler(vault=self.env_vault)
        self.ai_config_mgr = AIGlobalConfigManager(ai_global_config_file)
        self.tooling = ToolingRegistry(config_manager_instance=self.ai_config_mgr)
        self.preprocessor = AIPreprocessor(
            default_system_instruction=str(core_system_instruction or "").strip(),
            bubble_context_dir=bubble_context_dir,
            bubble_config_dir=bubble_config_dir,
            bubble_enabled=bool(bubble_enabled),
            bubble_rebuild_interval=bubble_rebuild_interval,
        )
        self.dispatcher = AIDispatcher(
            preprocessor=self.preprocessor,
            key_handler=self.key_handler,
            tooling_registry=self.tooling,
        )
        if custom_provider_client is not None:
            self.dispatcher.register_provider(custom_provider_client)

        self.sessions = InteractionsSessionCoordinator()
        self.chat_session_id = "terminal_chat"
        self.chat_turns = 0
        self.total_beats = 0
        self.active_goal_status = "IDLE"
        self.active_goal_turn = 0
        self.last_interaction_id = ""
        self.last_goal_reply = ""
        self.goal_turn_history: List[Dict[str, Any]] = []
        self.last_activity_mono = time.monotonic()
        self._goal_running = False
        self._chat_started_at = _utc_now_iso()
        self._stop_chat_hb: Optional[asyncio.Event] = None
        self._idle_timed_out: Optional[asyncio.Event] = None
        self._chat_hb_task: Optional[asyncio.Task[Any]] = None

    def set_core_system_instruction(self, core_instruction: str) -> None:
        """Update AI_Core AIPreprocessor.default_system_instruction (core instructions)."""
        self.preprocessor.default_system_instruction = str(core_instruction or "").strip()

    def get_core_system_instruction(self) -> str:
        """Return active AI_Core AIPreprocessor.default_system_instruction."""
        return str(self.preprocessor.default_system_instruction or "")

    def configure_context_bubble(
        self,
        context_dir: Path | str,
        config_dir: Path | str,
        *,
        enabled: bool = True,
        rebuild_interval: Optional[int] = None,
    ) -> None:
        """Configure AI_Core AIPreprocessor native ContextBubblePreParser settings."""
        self.preprocessor.bubble_context_dir = Path(context_dir)
        self.preprocessor.bubble_config_dir = Path(config_dir)
        self.preprocessor.bubble_enabled = bool(enabled)
        self.preprocessor.bubble_rebuild_interval = rebuild_interval

    def touch_activity(self) -> None:
        """Reset the idle watchdog timer."""
        self.last_activity_mono = time.monotonic()

    def idle_seconds(self) -> float:
        """Return seconds elapsed since the last user/model activity."""
        return max(0.0, time.monotonic() - self.last_activity_mono)

    def inspect_vault_summary(self, mock_mode: bool = False) -> str:
        if mock_mode:
            return "MOCK"
        try:
            pairs = self.key_handler.resolve_keys(
                provider=self.provider,
                vault_path=self.vault_path,
                explicit_keys=self.explicit_keys,
            )
            return f"{len(pairs)}KEY" if pairs else "0KEY"
        except Exception as error_detail:
            _LOGGER.warning("Vault summary check failed: %s", error_detail)
            return "ERR"

    def inspect_vault_detail(self, mock_mode: bool = False) -> str:
        if mock_mode:
            return "MOCK_OFFLINE_KEY (offline test)"
        try:
            pairs = self.key_handler.resolve_keys(
                provider=self.provider,
                vault_path=self.vault_path,
                explicit_keys=self.explicit_keys,
            )
            if not pairs:
                return "0 keys found (set GEMINI_API_KEY or secureenv_file.json)"
            names = ", ".join(f"{key_name}:{mask_key(key_value)}" for key_name, key_value in pairs[:3])
            extra = f" (+{len(pairs) - 3} more)" if len(pairs) > 3 else ""
            return f"{len(pairs)} key(s) [{names}{extra}]"
        except Exception as error_detail:
            _LOGGER.warning("Vault detail check failed: %s", error_detail)
            return f"vault error ({error_detail})"

    @staticmethod
    def _is_stale_interaction_error(error_detail: BaseException) -> bool:
        error_lower = str(error_detail).lower()
        return (
            "404" in error_lower
            or "previous_interaction_id" in error_lower
            or ("interaction" in error_lower and "not found" in error_lower)
        )

    async def send_turn(
        self,
        prompt: str,
        session_id: str,
        system_instruction: str,
        force_new_turn: bool = False,
        bubble_enabled: Optional[bool] = None,
        bubble_extras: Optional[Dict[str, Any]] = None,
        bubble_interval_override: Optional[int] = None,
    ) -> Tuple[str, str, str]:
        """Dispatch a single chained Interactions turn via AIDispatcher.dispatch_async.

        Always preserves top-level system_instruction on chained turns so persona
        enforcement and prompt caching persist across previous_interaction_id hops.
        Clears stale previous_interaction_id from session state if the server
        reports HTTP 404 (even if the fresh retry fails with 503/timeout).
        """
        self.touch_activity()
        base_payload: Dict[str, Any] = {
            "prompt": prompt,
            "model": self.model,
            "store": True,
        }
        if system_instruction:
            base_payload["system_instruction"] = system_instruction
        if bubble_enabled is not None:
            base_payload["bubble_enabled"] = bool(bubble_enabled)
        if bubble_extras is not None:
            base_payload["bubble_extras"] = dict(bubble_extras)
        if bubble_interval_override is not None:
            base_payload["bubble_interval_override"] = int(bubble_interval_override)

        prepared = self.sessions.prepare_request_payload(
            base_payload,
            session_id=session_id,
            force_new_turn=force_new_turn,
        )
        if system_instruction and not prepared.get("system_instruction"):
            prepared["system_instruction"] = system_instruction

        previous_interaction_id = str(prepared.get("previous_interaction_id") or "")
        try:
            response = await self.dispatcher.dispatch_async(
                payload=prepared,
                provider=self.provider,
                model=self.model,
                vault_path=self.vault_path,
                explicit_keys=self.explicit_keys,
                tool_loop_enabled=False,
            )
        except Exception as error_detail:
            was_invalidated = bool(getattr(error_detail, "interaction_id_invalidated", False))
            is_stale_err = bool(previous_interaction_id) and self._is_stale_interaction_error(error_detail)
            if was_invalidated or is_stale_err:
                _LOGGER.warning(
                    "Clearing stale interaction_id for session '%s' after upstream invalidation.",
                    session_id,
                )
                self.sessions.clear_session(session_id)
                if previous_interaction_id and self.last_interaction_id == previous_interaction_id:
                    self.last_interaction_id = ""
                if is_stale_err and not was_invalidated and not force_new_turn:
                    return await self.send_turn(
                        prompt=prompt,
                        session_id=session_id,
                        system_instruction=system_instruction,
                        force_new_turn=True,
                        bubble_enabled=bubble_enabled,
                        bubble_extras=bubble_extras,
                        bubble_interval_override=bubble_interval_override,
                    )
            raise

        text = Get_Response_Text(response)
        interaction_id = Get_Interaction_ID(response)
        effective_model = str(response.get("_effective_model") or self.model)
        if interaction_id:
            self.sessions.record_turn(session_id, interaction_id, model=effective_model)
            self.last_interaction_id = interaction_id
        self.touch_activity()
        return text, interaction_id, effective_model

    async def run_headless_prompt(
        self,
        prompt: str,
        system_instruction: str,
        session_id: str = "headless_prompt",
    ) -> Dict[str, Any]:
        """Execute a single non-interactive prompt turn and persist BEJSON 105a telemetry."""
        started_at = _utc_now_iso()
        start_mono = time.monotonic()
        self.total_beats += 1
        reply, interaction_id, effective_model = await self.send_turn(
            prompt=prompt,
            session_id=session_id,
            system_instruction=system_instruction,
            force_new_turn=True,
        )
        self.model = effective_model
        self.chat_turns += 1
        elapsed_sec = round(max(0.0, time.monotonic() - start_mono), 3)
        persist_heartbeat_state(
            state_file=self.state_file,
            goal=f"headless_prompt: {prompt[:80]}",
            status="COMPLETE",
            turn=1,
            beats=self.total_beats,
            model=effective_model,
            interaction_id=interaction_id,
            next_step="Done",
            started_at=started_at,
        )
        return {
            "mode": "headless_prompt",
            "status": "COMPLETE",
            "provider": self.provider,
            "model": effective_model,
            "interaction_id": interaction_id,
            "turns": 1,
            "beats": self.total_beats,
            "elapsed_sec": elapsed_sec,
            "reply": reply.strip(),
            "state_file": str(self.state_file),
        }

    def start_chat_heartbeat(self) -> asyncio.Event:
        """
        Auto-start the background async chat heartbeat on chat start.
        Returns the `idle_timed_out` asyncio.Event that triggers when idle >= idle_timeout_sec.
        """
        self._chat_started_at = _utc_now_iso()
        self.touch_activity()
        self._stop_chat_hb = asyncio.Event()
        self._idle_timed_out = asyncio.Event()

        async def _pulse() -> None:
            assert self._stop_chat_hb is not None and self._idle_timed_out is not None
            while not self._stop_chat_hb.is_set():
                if not self._goal_running:
                    self.total_beats += 1
                    idle_sec = self.idle_seconds()
                    interaction_id = self.sessions.get_session_interaction_id(self.chat_session_id) or ""
                    if idle_sec >= self.idle_timeout_sec:
                        persist_heartbeat_state(
                            state_file=self.state_file,
                            goal="interactive_chat",
                            status="IDLE_TIMEOUT",
                            turn=self.chat_turns,
                            beats=self.total_beats,
                            model=self.model,
                            interaction_id=interaction_id,
                            next_step=f"Timed out after {int(self.idle_timeout_sec)}s idle",
                            started_at=self._chat_started_at,
                        )
                        self._idle_timed_out.set()
                        break
                    persist_heartbeat_state(
                        state_file=self.state_file,
                        goal="interactive_chat",
                        status="CHAT_ACTIVE",
                        turn=self.chat_turns,
                        beats=self.total_beats,
                        model=self.model,
                        interaction_id=interaction_id,
                        next_step=f"Idle {int(idle_sec)}s / {int(self.idle_timeout_sec)}s",
                        started_at=self._chat_started_at,
                    )
                try:
                    await asyncio.wait_for(self._stop_chat_hb.wait(), timeout=self.interval_sec)
                except asyncio.TimeoutError:
                    pass

        self._chat_hb_task = asyncio.create_task(_pulse())
        return self._idle_timed_out

    async def stop_chat_heartbeat(self, reason: str = "Exited via /exit") -> None:
        """Stop the background chat heartbeat task and persist final state."""
        if self._stop_chat_hb is not None:
            self._stop_chat_hb.set()
        if self._chat_hb_task is not None:
            try:
                await self._chat_hb_task
            except asyncio.CancelledError:
                pass
            self._chat_hb_task = None
        if self._idle_timed_out is None or not self._idle_timed_out.is_set():
            interaction_id = self.sessions.get_session_interaction_id(self.chat_session_id) or ""
            persist_heartbeat_state(
                state_file=self.state_file,
                goal="interactive_chat",
                status="CHAT_EXITED",
                turn=self.chat_turns,
                beats=self.total_beats,
                model=self.model,
                interaction_id=interaction_id,
                next_step=reason,
                started_at=self._chat_started_at,
            )

    async def run_goal_loop(
        self,
        goal: str,
        on_beat: Optional[Callable[[int, float, int, str], None]] = None,
        on_turn: Optional[Callable[[int, str, str], None]] = None,
        on_error: Optional[Callable[[int, int, int, Exception], None]] = None,
        system_instruction: Optional[str] = None,
    ) -> Tuple[str, int, int]:
        """
        Execute a continuous multi-turn goal-driven loop driven by an async heartbeat
        until [GOAL_STATUS: COMPLETE] (or BLOCKED / max_turns / cancellation).

        Returns (final_status, total_turns, total_beats).
        """
        goal_session_id = f"goal_{time.time_ns()}"
        started_at = _utc_now_iso()
        start_mono = time.monotonic()
        stop_goal_hb = asyncio.Event()
        self._goal_running = True
        self.active_goal_status = "RUNNING"
        self.active_goal_turn = 0
        self.last_goal_reply = ""
        self.goal_turn_history = []
        beats = 0
        last_interaction_id = ""
        next_step = "Analyze the goal and begin execution."
        consecutive_errors = 0
        effective_goal_sys_inst = (
            f"{system_instruction.strip()}\n\n{GOAL_SYSTEM_INSTRUCTION}"
            if system_instruction and system_instruction.strip()
            else GOAL_SYSTEM_INSTRUCTION
        )

        async def _goal_pulse() -> None:
            nonlocal beats
            while not stop_goal_hb.is_set():
                beats += 1
                self.total_beats += 1
                self.touch_activity()
                elapsed = time.monotonic() - start_mono
                persist_heartbeat_state(
                    state_file=self.state_file,
                    goal=goal,
                    status=self.active_goal_status,
                    turn=self.active_goal_turn,
                    beats=beats,
                    model=self.model,
                    interaction_id=last_interaction_id,
                    next_step=next_step,
                    started_at=started_at,
                )
                if on_beat is not None:
                    on_beat(beats, elapsed, self.active_goal_turn, self.active_goal_status)
                try:
                    await asyncio.wait_for(stop_goal_hb.wait(), timeout=self.interval_sec)
                except asyncio.TimeoutError:
                    pass

        goal_heartbeat_task = asyncio.create_task(_goal_pulse())
        try:
            while True:
                if self.max_turns > 0 and self.active_goal_turn >= self.max_turns:
                    self.active_goal_status = "MAX_TURNS_REACHED"
                    break

                self.active_goal_turn += 1
                if self.active_goal_turn == 1:
                    turn_prompt = (
                        f"GOAL:\n{goal}\n\n"
                        "Begin executing Step 1 now. Keep working turn by turn until complete."
                    )
                else:
                    turn_prompt = (
                        f"[Heartbeat Beat #{beats} | Turn {self.active_goal_turn}]\n"
                        f"Continue executing the goal.\n"
                        f"Planned next step: {next_step}\n"
                        "Do not repeat finished work. Advance directly and emit your GOAL_STATUS tag."
                    )

                try:
                    reply_text, interaction_id, effective_model = await self.send_turn(
                        prompt=turn_prompt,
                        session_id=goal_session_id,
                        system_instruction=effective_goal_sys_inst,
                        force_new_turn=(self.active_goal_turn == 1),
                    )
                    consecutive_errors = 0
                    last_interaction_id = interaction_id or last_interaction_id
                    self.model = effective_model
                except (AIException, Exception) as error_detail:
                    consecutive_errors += 1
                    _LOGGER.error(
                        "Goal turn %d failed (%d/%d): %s",
                        self.active_goal_turn,
                        consecutive_errors,
                        self.max_consecutive_errors,
                        error_detail,
                    )
                    if on_error is not None:
                        on_error(self.active_goal_turn, consecutive_errors, self.max_consecutive_errors, error_detail)
                    if consecutive_errors >= self.max_consecutive_errors:
                        self.active_goal_status = "ERROR_HALT"
                        break
                    self.active_goal_turn -= 1
                    await asyncio.sleep(self.retry_backoff_sec)
                    continue

                if on_turn is not None:
                    on_turn(self.active_goal_turn, effective_model, reply_text)

                status, detail = parse_goal_status(reply_text)
                self.last_goal_reply = reply_text.strip()
                self.goal_turn_history.append(
                    {
                        "turn": self.active_goal_turn,
                        "model": effective_model,
                        "interaction_id": interaction_id or "",
                        "status": status,
                        "detail": detail,
                        "reply": reply_text.strip(),
                    }
                )
                if status == "COMPLETE":
                    self.active_goal_status = "COMPLETE"
                    next_step = "Done"
                    break
                if status == "BLOCKED":
                    self.active_goal_status = "BLOCKED"
                    next_step = detail or "Blocked on external requirement"
                    break

                next_step = detail or "Continue toward goal completion."
                await asyncio.sleep(min(self.interval_sec, 1.0))

        except (KeyboardInterrupt, asyncio.CancelledError):
            self.active_goal_status = "INTERRUPTED"
        finally:
            self._goal_running = False
            stop_goal_hb.set()
            try:
                await goal_heartbeat_task
            except asyncio.CancelledError:
                pass
            persist_heartbeat_state(
                state_file=self.state_file,
                goal=goal,
                status=self.active_goal_status,
                turn=self.active_goal_turn,
                beats=beats,
                model=self.model,
                interaction_id=last_interaction_id,
                next_step=next_step,
                started_at=started_at,
            )

        return (self.active_goal_status, self.active_goal_turn, beats)


# Name_Case Alias
AI_Core_Heartbeat = AICoreHeartbeat
