"""
Release_Version: 350
lib_bejson_Modern_Agent_session_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 3 session engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_session_components.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_session_components module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  4ce1afe7-f958-41f4-93fe-3e2683eab75d
"""
from Lib_PY.Modern_Agent.engines.session.lib_bejson_Modern_Agent_engine_session_audit_wal import WriteAheadShardAuditEngine
from Lib_PY.Modern_Agent.engines.session.lib_bejson_Modern_Agent_engine_session_fsm_strict import StrictTurnStateMachineEngine
from Lib_PY.Modern_Agent.engines.session.lib_bejson_Modern_Agent_engine_session_manager_sharded import ShardedMultiSessionEngine
from Lib_PY.Modern_Agent.engines.session.lib_bejson_Modern_Agent_engine_session_reconciler_startup import StartupIntegrityReconcilerEngine

VERSION = 10108
DEPRECATED_SHIM = True

DefaultStateMachineValidator = StrictTurnStateMachineEngine
DefaultAuditTrailManager = WriteAheadShardAuditEngine
DefaultSessionManager = ShardedMultiSessionEngine
DefaultReconciler = StartupIntegrityReconcilerEngine
