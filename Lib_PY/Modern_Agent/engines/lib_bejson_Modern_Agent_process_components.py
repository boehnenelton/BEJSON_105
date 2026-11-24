"""
Library:         lib_bejson_modern_agent_process_components.py
Family:          Modern_Agent
Description:     Default implementations of the process-tier interfaces (selected via config only)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   4cb086e1-6813-4624-a8e9-5fde9ec5e922
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from process.lib_bejson_Modern_Agent_probe_channel import NullByteProbeChannel
from process.lib_bejson_Modern_Agent_process_group import PosixProcessSupervisor
from process.lib_bejson_Modern_Agent_process_inspector import ProcInspector
from process.lib_bejson_Modern_Agent_process_recorder import (
    NullProcessRecorder, ShardProcessRecorder,
)

VERSION = 10102

DefaultProcessInspector = ProcInspector
DefaultProbeChannel = NullByteProbeChannel
DefaultProcessSupervisor = PosixProcessSupervisor
DefaultShardProcessRecorder = ShardProcessRecorder


class DefaultNullProcessRecorder(NullProcessRecorder):
    """Accepts and ignores the composer's recorder arguments so config can swap it in."""

    def __init__(self, **_unused_arguments):
        pass
