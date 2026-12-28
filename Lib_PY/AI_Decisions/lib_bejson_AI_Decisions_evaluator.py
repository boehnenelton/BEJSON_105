"""
Library:         lib_bejson_AI_Decisions_evaluator.py
Family:          AI_Decisions
Module Purpose:  Deterministic threshold, confidence-gating, score-normalization, and composite branching helpers for Decisions answers.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   2014b786-ee81-47cf-ad39-99d4e7213930
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

from typing import Dict, Mapping, Optional

from lib_bejson_AI_Decisions_client import ChoiceAnswer, DecisionResult, NoulAnswer, ScoreAnswer
from lib_bejson_AI_Decisions_errors import (
    AIDecisionException,
    E_DECISION_CALIBRATION_MISMATCH,
    E_DECISION_CONFIDENCE_BELOW_THRESHOLD,
)

VERSION = "1.0.0"


def gate_choice(
    answer: ChoiceAnswer,
    *,
    confidence_floor: float = 0.7,
    fallback: Optional[str] = "human_review",
) -> str:
    """Return answer.choice if confidence >= floor; else fallback or raise E_DECISION_CONFIDENCE_BELOW_THRESHOLD."""
    if answer.confidence >= confidence_floor:
        return answer.choice
    if fallback is not None:
        return fallback
    raise AIDecisionException(
        E_DECISION_CONFIDENCE_BELOW_THRESHOLD,
        f"Choice confidence {answer.confidence:.4f} below floor {confidence_floor:.4f}.",
    )


def gate_noul(
    answer: NoulAnswer,
    *,
    yes_threshold: float = 0.5,
    confidence_floor: float = 0.0,
    invert: bool = False,
) -> Optional[bool]:
    """Evaluate a yes/no probability with optional confidence gate and positive-phrasing inversion (1 - noul)."""
    if answer.confidence < confidence_floor:
        return None
    prob = answer.prob_no if invert else answer.noul
    return prob >= yes_threshold


def weighted_decision_score(
    result: DecisionResult,
    weights: Mapping[str, float],
) -> float:
    """Compute a normalized [0, 1] weighted composite score across noul and score questions."""
    total_w = 0.0
    weighted_sum = 0.0
    for q_key, weight in weights.items():
        w = float(weight)
        if w <= 0.0 or q_key not in result.answers:
            continue
        ans = result.answers[q_key]
        if isinstance(ans, NoulAnswer):
            val = ans.noul
        elif isinstance(ans, ScoreAnswer):
            val = ans.normalized_score
        else:
            val = ans.confidence
        weighted_sum += val * w
        total_w += w
    return (weighted_sum / total_w) if total_w > 0.0 else 0.0


def verify_calibration_alignment(
    result: DecisionResult,
    *,
    expected_model: str,
    expected_batch_signature: Optional[str] = None,
) -> None:
    """Ensure a DecisionResult matches the calibrated rubric model and (for Decision 2) batch signature."""
    if result.model != expected_model:
        raise AIDecisionException(
            E_DECISION_CALIBRATION_MISMATCH,
            f"Calibration model mismatch: rubric expects '{expected_model}', got '{result.model}'.",
        )
    if expected_batch_signature and result.batch_signature != expected_batch_signature:
        raise AIDecisionException(
            E_DECISION_CALIBRATION_MISMATCH,
            "Batch signature mismatch: sibling questions changed relative to calibrated rubric.",
        )


Gate_Choice = gate_choice
Gate_Noul = gate_noul
Weighted_Decision_Score = weighted_decision_score
Verify_Calibration_Alignment = verify_calibration_alignment
