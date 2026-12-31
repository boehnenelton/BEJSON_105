"""
Library:        lib_bejson_Automation_automation_errors.py
Family:         Automation
Description:    Deterministic error-code registry (670-679) and CLI exit codes for BEJSON Automation FSM pipelines.
BEJSON:         BEJSON stands for BOEHNEN ELTON JSON. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
                (Pronounced Bee-Jay-Son / Bay-nin Elton JSON)
MFDB:           MFDB stands for Multi File Database. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
Version:        1.1.0
Release_Version: 350
Date:           2026-11-11
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  a4e18b02-73df-4821-b841-86105f9cb531
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Deterministic error-code registry (670-679) and CLI exit codes for BEJSON Automation FSM pipelines.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

from typing import Dict

VERSION = "1.1.0"

# ---------------------------------------------------------------------------
# Automation Domain Error Codes (670-679)
# ---------------------------------------------------------------------------
E_AUTOMATION_FSM_FAILURE            = 670  # General FSM execution failure
E_AUTOMATION_SCHEMA_INVALID         = 671  # FSM manifest or framework registry failed 105a validation
E_AUTOMATION_PATH_NOT_FOUND         = 672  # Required path, directory, or staged asset missing
E_AUTOMATION_ENV_INVALID            = 673  # Malformed environment or missing configuration
E_AUTOMATION_DEP_MISSING            = 674  # Required binary, command, or callable missing
E_AUTOMATION_LOCK_BUSY              = 675  # Concurrency lock held by active process
E_AUTOMATION_CYCLE_DETECTED         = 676  # Recursive DAG loop or cycle encountered
E_AUTOMATION_THRESHOLD_EXCEEDED     = 677  # Max repetition count exceeded without resolution
E_AUTOMATION_TIMEOUT_EXHAUSTED      = 678  # Stage wall-clock execution timeout exceeded
E_AUTOMATION_DISPATCH_REJECTED      = 679  # Disallowed AST expression or unknown dispatch mode

ERROR_NAMES: Dict[int, str] = {
    670: "E_AUTOMATION_FSM_FAILURE",
    671: "E_AUTOMATION_SCHEMA_INVALID",
    672: "E_AUTOMATION_PATH_NOT_FOUND",
    673: "E_AUTOMATION_ENV_INVALID",
    674: "E_AUTOMATION_DEP_MISSING",
    675: "E_AUTOMATION_LOCK_BUSY",
    676: "E_AUTOMATION_CYCLE_DETECTED",
    677: "E_AUTOMATION_THRESHOLD_EXCEEDED",
    678: "E_AUTOMATION_TIMEOUT_EXHAUSTED",
    679: "E_AUTOMATION_DISPATCH_REJECTED",
}

# Deterministic Process Exit Codes (isolated in CLI_EXIT_CODES namespace)
CLI_EXIT_CODES: Dict[str, int] = {
    "EXIT_OK": 0,
    "EXIT_PARTIAL_FAILURE": 1,
    "EXIT_PATH_FAILURE": 10,
    "EXIT_ENV_FAILURE": 20,
    "EXIT_SCHEMA_FAILURE": 30,
    "EXIT_DEP_MISSING": 40,
    "EXIT_BUSY": 50,
    "EXIT_CYCLE_DETECTED": 60,
    "EXIT_THRESHOLD_EXCEEDED": 70,
    "EXIT_TIMEOUT_EXHAUSTED": 80,
    "EXIT_INTERRUPTED": 130,
}

EXIT_OK = CLI_EXIT_CODES["EXIT_OK"]
EXIT_PARTIAL_FAILURE = CLI_EXIT_CODES["EXIT_PARTIAL_FAILURE"]
EXIT_PATH_FAILURE = CLI_EXIT_CODES["EXIT_PATH_FAILURE"]
EXIT_ENV_FAILURE = CLI_EXIT_CODES["EXIT_ENV_FAILURE"]
EXIT_SCHEMA_FAILURE = CLI_EXIT_CODES["EXIT_SCHEMA_FAILURE"]
EXIT_DEP_MISSING = CLI_EXIT_CODES["EXIT_DEP_MISSING"]
EXIT_BUSY = CLI_EXIT_CODES["EXIT_BUSY"]
EXIT_CYCLE_DETECTED = CLI_EXIT_CODES["EXIT_CYCLE_DETECTED"]
EXIT_THRESHOLD_EXCEEDED = CLI_EXIT_CODES["EXIT_THRESHOLD_EXCEEDED"]
EXIT_TIMEOUT_EXHAUSTED = CLI_EXIT_CODES["EXIT_TIMEOUT_EXHAUSTED"]
EXIT_INTERRUPTED = CLI_EXIT_CODES["EXIT_INTERRUPTED"]


class AutomationFSMError(Exception):
    """Base exception for all BEJSON Automation FSM pipeline errors."""
    def __init__(self, message: str, exit_code: int = EXIT_PARTIAL_FAILURE, code: int = E_AUTOMATION_FSM_FAILURE) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.code = code


class AutomationSchemaValidationError(AutomationFSMError):
    """Raised when an FSM manifest or signal violates canonical BEJSON 105a schema."""
    def __init__(self, message: str) -> None:
        super().__init__(message, exit_code=EXIT_SCHEMA_FAILURE, code=E_AUTOMATION_SCHEMA_INVALID)


class AutomationCycleError(AutomationFSMError):
    """Raised when an infinite transition loop or recursive trace cycle is detected."""
    def __init__(self, message: str) -> None:
        super().__init__(message, exit_code=EXIT_CYCLE_DETECTED, code=E_AUTOMATION_CYCLE_DETECTED)


class AutomationTimeoutError(AutomationFSMError):
    """Raised when a stage node exceeds its configured wall-clock timeout ceiling."""
    def __init__(self, message: str) -> None:
        super().__init__(message, exit_code=EXIT_TIMEOUT_EXHAUSTED, code=E_AUTOMATION_TIMEOUT_EXHAUSTED)


class AutomationThresholdExceededError(AutomationFSMError):
    """Raised when a repetition count ceiling is exceeded with no conditional route."""
    def __init__(self, message: str) -> None:
        super().__init__(message, exit_code=EXIT_THRESHOLD_EXCEEDED, code=E_AUTOMATION_THRESHOLD_EXCEEDED)
