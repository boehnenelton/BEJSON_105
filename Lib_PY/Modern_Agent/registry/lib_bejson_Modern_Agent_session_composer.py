"""
Release_Version: 350
lib_bejson_Modern_Agent_session_composer.py | Builds session stack by resolving components through config-gated router | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_session_composer.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_session_composer module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  4ef23cb4-2454-4825-a43d-fe0f0e0e6c4c
"""
from dataclasses import dataclass
from pathlib import Path

from Lib_PY.Modern_Agent.lib_bejson_Modern_Agent_constants import (
    DEFAULT_MAX_TOOL_ITERATIONS_PER_TURN, DEFAULT_PAYLOAD_INLINE_CAP_BYTES,
)
from Lib_PY.Modern_Agent.registry.lib_bejson_Modern_Agent_component_router import ComponentRouter
from Lib_PY.Modern_Agent.registry.lib_bejson_Modern_Agent_process_composer import ProcessStack
from Lib_PY.Modern_Agent.registry.lib_bejson_Modern_Agent_storage_composer import StorageStack
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import (
    AuditTrailInterface, ReconcilerInterface, SessionManagerInterface, StateMachineInterface,
)

VERSION = 10107
SESSION_SUBSYSTEM = "session"


@dataclass
class SessionStack:
    state_machine: StateMachineInterface
    audit_trail: AuditTrailInterface
    session_manager: SessionManagerInterface
    reconciler: ReconcilerInterface


def compose_session_stack(router: ComponentRouter, storage_stack: StorageStack,
                          process_stack: ProcessStack, data_root_path: Path) -> SessionStack:
    config = router.config
    resolve = lambda component, interface, **arguments: router.resolve(  # noqa: E731
        SESSION_SUBSYSTEM, component, interface, **arguments)

    state_machine = resolve(
        "state_machine", StateMachineInterface,
        max_tool_iterations=int(config.get("max_tool_iterations_per_turn", DEFAULT_MAX_TOOL_ITERATIONS_PER_TURN)),
    )
    audit_trail = resolve(
        "audit_trail", AuditTrailInterface,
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
        payload_inline_cap=int(config.get("payload_inline_cap", DEFAULT_PAYLOAD_INLINE_CAP_BYTES)),
    )
    reconciler = resolve(
        "reconciler", ReconcilerInterface,
        database_root_path=storage_stack.shard_store.database_root_path,
        shard_store=storage_stack.shard_store,
        registry=storage_stack.schema_registry,
        inspector=process_stack.inspector,
    )
    return SessionStack(state_machine, audit_trail, session_manager, reconciler)
