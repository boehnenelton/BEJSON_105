"""
Library:         __init__.py
Family:          AI_Decisions
Module Purpose:  Barrel entry point exporting the Lib_PY/AI_Decisions additive Gemini Decisions API family.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.1.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   6c749d27-ce37-4715-912a-b56b2e6cf653
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from lib_bejson_AI_Decisions_client import (  # noqa: E402, F401
    AIDecisionsClient,
    AI_Decisions_Client,
    ChoiceAnswer,
    Choice_Answer,
    DecisionResult,
    Decision_Result,
    NoulAnswer,
    Noul_Answer,
    ScoreAnswer,
    Score_Answer,
    parse_decision_response,
)
from lib_bejson_AI_Decisions_core_bridge import (  # noqa: E402, F401
    Append_Decision_Audit_105,
    Save_Rubric_105a,
    append_decision_audit_105,
    read_audit_rows_as_dicts,
    save_rubric_105a,
)
from lib_bejson_AI_Decisions_errors import (  # noqa: E402, F401
    AIDecisionBadRequestError,
    AIDecisionException,
    AIDecisionSafetyBlockError,
    E_DECISION_API_BAD_REQUEST,
    E_DECISION_AUTH_NO_KEYS,
    E_DECISION_CALIBRATION_MISMATCH,
    E_DECISION_CONFIDENCE_BELOW_THRESHOLD,
    E_DECISION_EMPTY_INPUT,
    E_DECISION_FILE_DELETE_FAILED,
    E_DECISION_FILE_PROCESSING_FAILED,
    E_DECISION_FILE_PROCESSING_TIMEOUT,
    E_DECISION_FILE_UPLOAD_FAILED,
    E_DECISION_INVALID_CRITERIA,
    E_DECISION_INVALID_INPUT_BLOCK,
    E_DECISION_INVALID_MODEL,
    E_DECISION_INVALID_QUESTION_KEY,
    E_DECISION_INVALID_QUESTION_TYPE,
    E_DECISION_INVALID_RESOLUTION,
    E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
    E_DECISION_RATE_LIMITED,
    E_DECISION_RESPONSE_MALFORMED,
    E_DECISION_SAFETY_BLOCKED,
    E_DECISION_TRANSPORT_ERROR,
)
from lib_bejson_AI_Decisions_evaluator import (  # noqa: E402, F401
    Gate_Choice,
    Gate_Noul,
    Verify_Calibration_Alignment,
    Weighted_Decision_Score,
    gate_choice,
    gate_noul,
    verify_calibration_alignment,
    weighted_decision_score,
)
from lib_bejson_AI_Decisions_files import (  # noqa: E402, F401
    DecisionsFilesHelper,
    Decisions_Files_Helper,
    TemporaryDecisionFile,
    Temporary_Decision_File,
)
from lib_bejson_AI_Decisions_models import (  # noqa: E402, F401
    ACTIVE_DECISION_MODELS_REGISTRY,
    DEFAULT_DECISION_MODEL,
    GEMINI_DECISION_1,
    GEMINI_DECISION_2,
    Resolve_Decision_Model,
    resolve_decision_model,
)
from lib_bejson_AI_Decisions_dispatcher import (  # noqa: E402, F401
    AIDecisionsDispatcher,
    DecisionDispatcher,
    Decision_Dispatcher,
    Preprocess_Decision_Input,
    preprocess_decision_input,
)
from lib_bejson_AI_Decisions_orchestrator import (  # noqa: E402, F401
    DecisionRouter,
    Decision_Router,
)
from lib_bejson_AI_Decisions_schemas import (  # noqa: E402, F401
    Build_Decision_Payload,
    Compute_Batch_Signature,
    build_decision_payload,
    build_inline_media_block,
    build_json_text_block,
    build_text_block,
    compute_batch_signature,
)
from lib_bejson_AI_Decisions_validator import (  # noqa: E402, F401
    Validate_AI_Decisions_Family,
    validate_ai_decisions_family,
)

VERSION = "1.1.0"
