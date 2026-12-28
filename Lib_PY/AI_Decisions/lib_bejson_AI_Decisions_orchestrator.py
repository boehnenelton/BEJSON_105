"""
Library:         lib_bejson_AI_Decisions_orchestrator.py
Family:          AI_Decisions
Module Purpose:  Backwards-compatible Decision_Router facade delegating to peer DecisionDispatcher above AI_Core's AIDispatcher without modifying AI_Core.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.1.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   9b934b26-73ce-4db1-aaaa-085e4c376bd2
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

from lib_bejson_AI_Decisions_dispatcher import (
    AIDecisionsDispatcher,
    DecisionDispatcher,
    Decision_Dispatcher,
    Preprocess_Decision_Input,
    preprocess_decision_input,
)

VERSION = "1.1.0"


class DecisionRouter(DecisionDispatcher):
    """Backwards-compatible alias for DecisionDispatcher (zero-output-token front-door router)."""


Decision_Router = DecisionRouter
__all__ = [
    "VERSION",
    "DecisionRouter",
    "Decision_Router",
    "DecisionDispatcher",
    "Decision_Dispatcher",
    "AIDecisionsDispatcher",
    "preprocess_decision_input",
    "Preprocess_Decision_Input",
]
