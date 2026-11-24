"""
Library:         lib_bejson_modern_agent_event_loop_composer.py
Family:          Modern_Agent
Description:     Builds the Tier 6 orchestrator stack by resolving components through the config-gated router
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   3f047da7-2edc-4ec5-ae92-ddacb1c82c24
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from dataclasses import dataclass
from pathlib import Path

from registry.lib_bejson_Modern_Agent_action_composer import ActionStack
from registry.lib_bejson_Modern_Agent_component_router import ComponentRouter
from registry.lib_bejson_Modern_Agent_provider_composer import ProviderStack
from registry.lib_bejson_Modern_Agent_session_composer import SessionStack
from spi.lib_bejson_Modern_Agent_interfaces import OrchestratorInterface

VERSION = 10102
EVENT_LOOP_SUBSYSTEM = "event_loop"


@dataclass
class EventLoopStack:
    orchestrator: OrchestratorInterface


def compose_event_loop_stack(router: ComponentRouter,
                             session_stack: SessionStack,
                             provider_stack: ProviderStack,
                             action_stack: ActionStack,
                             data_root_path: Path,
                             system_instruction_text: str = "",
                             install_signal_handlers: bool = False) -> EventLoopStack:
    orchestrator = router.resolve(
        EVENT_LOOP_SUBSYSTEM,
        "orchestrator",
        OrchestratorInterface,
        session_manager=session_stack.session_manager,
        reconciler=session_stack.reconciler,
        provider_transport=provider_stack.provider_transport,
        gatekeeper=action_stack.gatekeeper,
        tool_executor=action_stack.tool_executor,
        data_root_path=Path(data_root_path),
        system_instruction_text=system_instruction_text,
        install_signal_handlers=install_signal_handlers,
    )
    return EventLoopStack(orchestrator=orchestrator)
