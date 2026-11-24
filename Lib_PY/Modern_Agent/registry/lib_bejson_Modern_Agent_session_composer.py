"""
Library:         lib_bejson_modern_agent_session_composer.py
Family:          Modern_Agent
Description:     Builds session stack by resolving components through config-gated router
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   989f6556-369a-4871-84e5-a785397c7921
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from dataclasses import dataclass
from pathlib import Path

from registry.lib_bejson_Modern_Agent_component_router import ComponentRouter
from registry.lib_bejson_Modern_Agent_process_composer import ProcessStack
from registry.lib_bejson_Modern_Agent_storage_composer import StorageStack
from session.lib_bejson_Modern_Agent_audit_trail import AuditTrailManager
from session.lib_bejson_Modern_Agent_state_machine import StateMachineValidator
from spi.lib_bejson_Modern_Agent_interfaces import ReconcilerInterface, SessionManagerInterface

VERSION = 10102
SESSION_SUBSYSTEM = "session"


@dataclass
class SessionStack:
    state_machine: StateMachineValidator
    audit_trail: AuditTrailManager
    session_manager: SessionManagerInterface
    reconciler: ReconcilerInterface


def compose_session_stack(router: ComponentRouter, storage_stack: StorageStack,
                          process_stack: ProcessStack, data_root_path: Path) -> SessionStack:
    config = router.config
    resolve = lambda component, interface, **arguments: router.resolve(  # noqa: E731
        SESSION_SUBSYSTEM, component, interface, **arguments)

    state_machine = resolve(
        "state_machine", StateMachineValidator,
        max_tool_iterations=int(config.get("max_tool_iterations_per_turn", 16)),
    )
    audit_trail = resolve(
        "audit_trail", AuditTrailManager,
        shard_store=storage_stack.shard_store,
        registry=storage_stack.schema_registry,
    )
    session_manager = resolve(
        "session_manager", SessionManagerInterface,
        registry=storage_stack.schema_registry,
        shard_store=storage_stack.shard_store,
        audit_trail=audit_trail,
        state_machine=state_machine,
        inspector=process_stack.inspector,
        database_root_path=storage_stack.shard_store.database_root_path,
        data_root_path=Path(data_root_path),
        payload_inline_cap=int(config.get("payload_inline_cap", 65536)),
    )
    reconciler = resolve(
        "reconciler", ReconcilerInterface,
        database_root_path=storage_stack.shard_store.database_root_path,
        shard_store=storage_stack.shard_store,
        registry=storage_stack.schema_registry,
        inspector=process_stack.inspector,
    )
    return SessionStack(state_machine, audit_trail, session_manager, reconciler)
