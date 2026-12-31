"""
Library:         lib_bejson_AI_Decisions_errors.py
Family:          AI_Decisions
Module Purpose:  Canonical error code registry (800-819; reserved 820-829) and exception hierarchy for Lib_PY/AI_Decisions.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 350
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   cf8a3869-a53c-4a81-9181-f0cdc7b6fc02
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

from typing import Optional

VERSION = "1.0.0"

E_DECISION_INVALID_MODEL = 800
E_DECISION_EMPTY_INPUT = 801
E_DECISION_INVALID_INPUT_BLOCK = 802
E_DECISION_INVALID_RESOLUTION = 803
E_DECISION_PAYLOAD_LIMIT_EXCEEDED = 804
E_DECISION_INVALID_QUESTION_KEY = 805
E_DECISION_INVALID_QUESTION_TYPE = 806
E_DECISION_INVALID_CRITERIA = 807
E_DECISION_AUTH_NO_KEYS = 808
E_DECISION_SAFETY_BLOCKED = 809
E_DECISION_API_BAD_REQUEST = 810
E_DECISION_RATE_LIMITED = 811
E_DECISION_TRANSPORT_ERROR = 812
E_DECISION_RESPONSE_MALFORMED = 813
E_DECISION_CALIBRATION_MISMATCH = 814
E_DECISION_CONFIDENCE_BELOW_THRESHOLD = 815
E_DECISION_FILE_UPLOAD_FAILED = 816
E_DECISION_FILE_PROCESSING_TIMEOUT = 817
E_DECISION_FILE_PROCESSING_FAILED = 818
E_DECISION_FILE_DELETE_FAILED = 819

SAFETY_BLOCK_ERROR_CODES = frozenset({
    "safety",
    "prohibited_content",
    "blocklist",
    "image_safety",
    "content_blocked",
})


class AIDecisionException(Exception):
    """Base exception for all AI_Decisions validation, transport, and evaluation errors."""

    def __init__(
        self,
        error_code: int,
        message: str,
        *,
        http_status: Optional[int] = None,
        provider_code: Optional[str] = None,
    ) -> None:
        self.error_code = int(error_code)
        self.message = str(message)
        self.http_status = http_status
        self.provider_code = provider_code
        super().__init__(f"[{self.error_code}] {self.message}")


class AIDecisionSafetyBlockError(AIDecisionException):
    """Raised when the Decisions API blocks input due to safety filters (HTTP 400)."""

    def __init__(self, message: str, *, provider_code: str = "safety") -> None:
        super().__init__(
            E_DECISION_SAFETY_BLOCKED,
            message,
            http_status=400,
            provider_code=provider_code,
        )


class AIDecisionBadRequestError(AIDecisionException):
    """Raised on non-safety HTTP 400 validation errors from /v1beta/decisions."""

    def __init__(self, message: str, *, provider_code: Optional[str] = None) -> None:
        super().__init__(
            E_DECISION_API_BAD_REQUEST,
            message,
            http_status=400,
            provider_code=provider_code,
        )


AI_Decision_Exception = AIDecisionException
AI_Decision_Safety_Block_Error = AIDecisionSafetyBlockError
AI_Decision_Bad_Request_Error = AIDecisionBadRequestError
