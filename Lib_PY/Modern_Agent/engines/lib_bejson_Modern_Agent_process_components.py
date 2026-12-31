"""
Release_Version: 350
lib_bejson_Modern_Agent_process_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 2 process engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_process_components.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_process_components module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  b0766d2c-a3a6-462a-a63a-c67495c35dae
"""
from Lib_PY.Modern_Agent.engines.process.lib_bejson_Modern_Agent_engine_process_inspector_procfs import ProcfsProcessInspectorEngine
from Lib_PY.Modern_Agent.engines.process.lib_bejson_Modern_Agent_engine_process_probe_fd3 import Fd3NullByteProbeChannelEngine
from Lib_PY.Modern_Agent.engines.process.lib_bejson_Modern_Agent_engine_process_recorder_null import NullProcessRecorderEngine
from Lib_PY.Modern_Agent.engines.process.lib_bejson_Modern_Agent_engine_process_recorder_shard import ShardProcessRecorderEngine
from Lib_PY.Modern_Agent.engines.process.lib_bejson_Modern_Agent_engine_process_supervisor_posix import PosixGroupSupervisorEngine

VERSION = 10108
DEPRECATED_SHIM = True

DefaultProcessInspector = ProcfsProcessInspectorEngine
DefaultProbeChannel = Fd3NullByteProbeChannelEngine
DefaultProcessSupervisor = PosixGroupSupervisorEngine
DefaultShardProcessRecorder = ShardProcessRecorderEngine
DefaultNullProcessRecorder = NullProcessRecorderEngine
