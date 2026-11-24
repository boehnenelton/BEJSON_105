"""
Library:         lib_bejson_modern_agent_process_composer.py
Family:          Modern_Agent
Description:     Builds the process stack by resolving every component through the config-gated router
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   06a89cda-fb9f-4dc2-89ab-0ad54d661b88
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from dataclasses import dataclass
from typing import Optional

from process.lib_bejson_Modern_Agent_process_recorder import NullProcessRecorder
from registry.lib_bejson_Modern_Agent_component_router import ComponentRouter, DisabledComponent
from registry.lib_bejson_Modern_Agent_storage_composer import StorageStack
from spi.lib_bejson_Modern_Agent_interfaces import (
    ProbeChannelInterface, ProcessInspectorInterface, ProcessRecorderInterface, ProcessSupervisorInterface,
)

VERSION = 10102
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
                            byte_cap=int(config.get("probe_byte_cap", 1048576)))
    recorder_arguments = ({"shard_store": storage_stack.shard_store, "registry": storage_stack.schema_registry}
                          if storage_stack else {})
    recorder = router.resolve_or_disabled(PROCESS_SUBSYSTEM, "process_recorder",
                                          ProcessRecorderInterface, **recorder_arguments)
    if isinstance(recorder, DisabledComponent):
        recorder = NullProcessRecorder()
    supervisor = resolve(
        "process_supervisor", ProcessSupervisorInterface,
        inspector=inspector, probe_channel=probe_channel, recorder=recorder,
        grace_period_seconds=float(config.get("process_grace_period_seconds", 1.5)),
        group_empty_deadline_seconds=float(config.get("process_group_empty_deadline_seconds", 2.0)),
        escapee_sweep_enabled=config.get("process_escapee_sweep_enabled", True) is True,
        subreaper_enabled=config.get("process_subreaper_enabled", False) is True,
    )
    return ProcessStack(inspector, probe_channel, recorder, supervisor)
