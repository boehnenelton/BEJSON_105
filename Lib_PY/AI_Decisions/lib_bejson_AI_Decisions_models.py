"""
Library:         lib_bejson_AI_Decisions_models.py
Family:          AI_Decisions
Module Purpose:  Authoritative Gemini Decision model catalog and version-aware calibration metadata.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   79dffcfb-e6cd-403e-80ee-ac666dc80924
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from lib_bejson_AI_Decisions_errors import AIDecisionException, E_DECISION_INVALID_MODEL

VERSION = "1.0.0"

GEMINI_DECISION_2 = "gemini-decision-2"
GEMINI_DECISION_1 = "gemini-decision-1"
DEFAULT_DECISION_MODEL = GEMINI_DECISION_2


@dataclass(frozen=True)
class DecisionModelSpec:
    model_id: str
    noul_min: float
    noul_max: float
    score_confidence_mode: str
    context_window_tokens: int
    batch_packing_sensitive: bool


ACTIVE_DECISION_MODELS_REGISTRY: Dict[str, DecisionModelSpec] = {
    GEMINI_DECISION_2: DecisionModelSpec(
        model_id=GEMINI_DECISION_2,
        noul_min=0.0,
        noul_max=1.0,
        score_confidence_mode="spread_aware",
        context_window_tokens=262_144,
        batch_packing_sensitive=True,
    ),
    GEMINI_DECISION_1: DecisionModelSpec(
        model_id=GEMINI_DECISION_1,
        noul_min=0.01,
        noul_max=0.99,
        score_confidence_mode="max_level_probability",
        context_window_tokens=262_144,
        batch_packing_sensitive=False,
    ),
}


def resolve_decision_model(model_id: str = DEFAULT_DECISION_MODEL) -> DecisionModelSpec:
    """Validate and return the DecisionModelSpec for a supported Gemini Decision model."""
    if not isinstance(model_id, str) or not model_id.strip():
        raise AIDecisionException(E_DECISION_INVALID_MODEL, "Decision model ID must be a non-empty string.")
    normalized = model_id.strip()
    if normalized.startswith("models/"):
        normalized = normalized[len("models/"):]
    spec = ACTIVE_DECISION_MODELS_REGISTRY.get(normalized)
    if spec is None:
        allowed = ", ".join(sorted(ACTIVE_DECISION_MODELS_REGISTRY.keys()))
        raise AIDecisionException(
            E_DECISION_INVALID_MODEL,
            f"Unsupported decision model '{model_id}'. Supported models: {allowed}.",
        )
    return spec


Resolve_Decision_Model = resolve_decision_model
