"""
Release_Version: 350
lib_bejson_Modern_Agent_process_composer.py | Builds the process stack by resolving every component through the config-gated router | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_process_composer.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_process_composer module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  60d02de0-dfe9-4c03-a998-3de7ec96637f
"""
from dataclasses import dataclass
from typing import Optional

from Lib_PY.Modern_Agent.lib_bejson_Modern_Agent_constants import (
    DEFAULT_PROBE_BYTE_CAP, DEFAULT_PROCESS_GRACE_PERIOD_SECONDS,
    DEFAULT_PROCESS_GROUP_EMPTY_DEADLINE_SECONDS,
)
from Lib_PY.Modern_Agent.process.lib_bejson_Modern_Agent_process_recorder import NullProcessRecorder
from Lib_PY.Modern_Agent.registry.lib_bejson_Modern_Agent_component_router import ComponentRouter, DisabledComponent
from Lib_PY.Modern_Agent.registry.lib_bejson_Modern_Agent_storage_composer import StorageStack
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import (
    ProbeChannelInterface, ProcessInspectorInterface, ProcessRecorderInterface, ProcessSupervisorInterface,
)

VERSION = 10107
PROCESS_SUBSYSTEM = "process"


@dataclass
class ProcessStack:
    inspector: ProcessInspectorInterface
    probe_channel: ProbeChannelInterface
    recorder: ProcessRecorderInterface
    supervisor: ProcessSupervisorInterface


def compose_process_stack(router: ComponentRouter, storage_stack: Optional[StorageStack] = None) -> ProcessStack:
    config = router.config
    resolve = lambda component, interface, **arguments: router.resolve(  # noqa: E731
        PROCESS_SUBSYSTEM, component, interface, **arguments)
    inspector = resolve("process_inspector", ProcessInspectorInterface)
    probe_channel = resolve("probe_channel", ProbeChannelInterface,
                            byte_cap=int(config.get("probe_byte_cap", DEFAULT_PROBE_BYTE_CAP)))
    recorder_arguments = ({"shard_store": storage_stack.shard_store, "registry": storage_stack.schema_registry}
                          if storage_stack else {})
    recorder = router.resolve_or_disabled(PROCESS_SUBSYSTEM, "process_recorder",
                                          ProcessRecorderInterface, **recorder_arguments)
    if isinstance(recorder, DisabledComponent):
        recorder = NullProcessRecorder()
    supervisor = resolve(
        "process_supervisor", ProcessSupervisorInterface,
        inspector=inspector, probe_channel=probe_channel, recorder=recorder,
        grace_period_seconds=float(config.get("process_grace_period_seconds", DEFAULT_PROCESS_GRACE_PERIOD_SECONDS)),
        group_empty_deadline_seconds=float(config.get("process_group_empty_deadline_seconds", DEFAULT_PROCESS_GROUP_EMPTY_DEADLINE_SECONDS)),
        escapee_sweep_enabled=config.gate_enabled("process_escapee_sweep_enabled", True),
        subreaper_enabled=config.gate_enabled("process_subreaper_enabled", False),
    )
    return ProcessStack(inspector, probe_channel, recorder, supervisor)
