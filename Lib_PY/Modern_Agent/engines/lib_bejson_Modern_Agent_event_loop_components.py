"""
Library:         lib_bejson_modern_agent_event_loop_components.py
Family:          Modern_Agent
Description:     Default implementations of Tier 6 orchestrator interfaces (selected via config only)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   29119149-296f-4dff-b6b6-056ad65fb3ea
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from event_loop.lib_bejson_Modern_Agent_event_loop import MultiSessionOrchestrator

VERSION = 10102

DefaultOrchestrator = MultiSessionOrchestrator
