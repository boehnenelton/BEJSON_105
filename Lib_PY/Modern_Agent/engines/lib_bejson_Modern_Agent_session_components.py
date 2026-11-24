"""
Library:         lib_bejson_modern_agent_session_components.py
Family:          Modern_Agent
Description:     Default implementations of session-tier interfaces
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   d2c82463-28c2-40f1-8168-be200bac69f0
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from session.lib_bejson_Modern_Agent_audit_trail import AuditTrailManager
from session.lib_bejson_Modern_Agent_reconciliation import StartupReconciler
from session.lib_bejson_Modern_Agent_session_manager import MultiSessionManager
from session.lib_bejson_Modern_Agent_state_machine import StateMachineValidator

VERSION = 10102

DefaultStateMachineValidator = StateMachineValidator
DefaultAuditTrailManager = AuditTrailManager
DefaultSessionManager = MultiSessionManager
DefaultReconciler = StartupReconciler
