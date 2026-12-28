"""
Library:         lib_bejson_AI_Decisions_client.py
Family:          AI_Decisions
Module Purpose:  Zero-dependency stdlib HTTPS client for POST /v1beta/decisions with read-only AI_Core JITKeyHandler rotation, flag-filtered key parity, and redact_provider_error_text reuse.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.1.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   cd417602-3e19-44df-a1dd-7938c5620d59
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import inspect
import json
import logging
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Union

_THIS_DIR = Path(__file__).resolve().parent
_AI_CORE_DIR = _THIS_DIR.parent / "AI_Core"
for _p in (str(_THIS_DIR), str(_AI_CORE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_AI_Core_features_common import redact_provider_error_text  # noqa: E402
from lib_bejson_AI_Core_jit_key_handler import JITKeyHandler  # noqa: E402
from lib_bejson_AI_Decisions_errors import (  # noqa: E402
    AIDecisionBadRequestError,
    AIDecisionException,
    AIDecisionSafetyBlockError,
    E_DECISION_AUTH_NO_KEYS,
    E_DECISION_RATE_LIMITED,
    E_DECISION_RESPONSE_MALFORMED,
    E_DECISION_TRANSPORT_ERROR,
    SAFETY_BLOCK_ERROR_CODES,
)
from lib_bejson_AI_Decisions_files import DecisionsFilesHelper  # noqa: E402
from lib_bejson_AI_Decisions_models import DEFAULT_DECISION_MODEL  # noqa: E402
from lib_bejson_AI_Decisions_schemas import build_decision_payload, compute_batch_signature  # noqa: E402

VERSION = "1.1.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Decisions_client")
DEFAULT_DECISIONS_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
DEFAULT_KEY_PROVIDER = "geminirest"


@dataclass(frozen=True)
class NoulAnswer:
    type: str
    noul: float
    confidence: float

    @property
    def prob_no(self) -> float:
        return max(0.0, min(1.0, 1.0 - self.noul))


@dataclass(frozen=True)
class ChoiceAnswer:
    type: str
    choice: str
    probabilities: Dict[str, float]
    confidence: float


@dataclass(frozen=True)
class ScoreAnswer:
    type: str
    score: float
    probabilities: Dict[str, float]
    legend: Dict[str, str]
    confidence: float

    @property
    def top_level(self) -> str:
        return max(self.probabilities, key=lambda k: self.probabilities[k])

    @property
    def normalized_score(self) -> float:
        denom = max(1, len(self.legend) - 1)
        return self.score / float(denom)


DecisionAnswer = Union[NoulAnswer, ChoiceAnswer, ScoreAnswer]


@dataclass(frozen=True)
class DecisionResult:
    model: str
    batch_signature: str
    answers: Dict[str, DecisionAnswer]
    usage: Dict[str, Any]
    raw_response: Dict[str, Any]


def parse_decision_response(
    raw: Mapping[str, Any],
    *,
    expected_questions: Mapping[str, Mapping[str, Any]],
    model: str,
) -> DecisionResult:
    """Parse and validate /v1beta/decisions response without enforcing legacy [0.01, 0.99] bounds."""
    if not isinstance(raw, Mapping) or not isinstance(raw.get("answers"), Mapping):
        raise AIDecisionException(E_DECISION_RESPONSE_MALFORMED, "Decisions API response missing 'answers' map.")

    raw_answers = raw["answers"]
    parsed: Dict[str, DecisionAnswer] = {}
    for q_key, q_spec in expected_questions.items():
        if q_key not in raw_answers or not isinstance(raw_answers[q_key], Mapping):
            raise AIDecisionException(E_DECISION_RESPONSE_MALFORMED, f"Response missing answer for question '{q_key}'.")
        ans = raw_answers[q_key]
        a_type = ans.get("type")
        if a_type != q_spec.get("type"):
            raise AIDecisionException(
                E_DECISION_RESPONSE_MALFORMED,
                f"Answer type mismatch for '{q_key}': expected '{q_spec.get('type')}', got '{a_type}'.",
            )
        if a_type == "noul":
            noul_val = float(ans["noul"])
            conf_val = float(ans["confidence"])
            if not (0.0 <= noul_val <= 1.0 and 0.0 <= conf_val <= 1.0):
                raise AIDecisionException(E_DECISION_RESPONSE_MALFORMED, f"noul values out of [0,1] for '{q_key}'.")
            parsed[q_key] = NoulAnswer(type="noul", noul=noul_val, confidence=conf_val)
        elif a_type == "choice":
            probs = {str(k): float(v) for k, v in dict(ans.get("probabilities", {})).items()}
            parsed[q_key] = ChoiceAnswer(
                type="choice",
                choice=str(ans["choice"]),
                probabilities=probs,
                confidence=float(ans["confidence"]),
            )
        elif a_type == "score":
            probs = {str(k): float(v) for k, v in dict(ans.get("probabilities", {})).items()}
            legend = {str(k): str(v) for k, v in dict(ans.get("legend", {})).items()}
            parsed[q_key] = ScoreAnswer(
                type="score",
                score=float(ans["score"]),
                probabilities=probs,
                legend=legend,
                confidence=float(ans["confidence"]),
            )
        else:
            raise AIDecisionException(E_DECISION_RESPONSE_MALFORMED, f"Unknown answer type '{a_type}' for '{q_key}'.")

    usage = dict(raw.get("usage", {})) if isinstance(raw.get("usage"), Mapping) else {}
    return DecisionResult(
        model=model,
        batch_signature=compute_batch_signature(expected_questions),
        answers=parsed,
        usage=usage,
        raw_response=dict(raw),
    )


class AIDecisionsClient:
    """Zero-dependency stdlib HTTPS client for POST /v1beta/decisions reusing AI_Core's JITKeyHandler."""

    def __init__(
        self,
        *,
        jit_key_handler: Optional[JITKeyHandler] = None,
        api_key: Optional[str] = None,
        endpoint_url: str = DEFAULT_DECISIONS_URL,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
        backoff_seconds: float = 0.5,
        opener: Optional[Callable[..., Any]] = None,
        provider: str = DEFAULT_KEY_PROVIDER,
        vault_path: Optional[Path | str] = None,
        explicit_keys: Optional[Sequence[str]] = None,
        allow_process_env: bool = True,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        paid_only: bool = False,
    ) -> None:
        self._jit_key_handler = jit_key_handler
        self._static_api_key = api_key
        self._endpoint_url = endpoint_url
        self._timeout_seconds = float(timeout_seconds)
        self._max_retries = max(1, int(max_retries))
        self._backoff_seconds = float(backoff_seconds)
        self._urlopen = opener or urllib.request.urlopen
        self._provider = str(provider or DEFAULT_KEY_PROVIDER)
        self._vault_path = Path(vault_path) if vault_path else None
        self._explicit_keys = list(explicit_keys) if explicit_keys is not None else None
        self._allow_process_env = bool(allow_process_env)
        self._required_flags = list(required_flags) if required_flags is not None else None
        self._excluded_flags = list(excluded_flags) if excluded_flags is not None else None
        self._paid_only = bool(paid_only)

    def _acquire_api_key(
        self,
        *,
        paid_only: Optional[bool] = None,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        vault_path: Optional[Path | str] = None,
    ) -> str:
        if self._static_api_key:
            return self._static_api_key
        if self._jit_key_handler is not None:
            eff_paid_only = self._paid_only if paid_only is None else bool(paid_only)
            eff_required = list(required_flags) if required_flags is not None else self._required_flags
            eff_excluded = list(excluded_flags) if excluded_flags is not None else self._excluded_flags
            eff_vault = Path(vault_path) if vault_path is not None else self._vault_path

            acquire_fn = self._jit_key_handler.acquire_key
            sig = inspect.signature(acquire_fn)
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            candidate_kwargs: Dict[str, Any] = {
                "provider": self._provider,
                "vault_path": eff_vault,
                "explicit_keys": self._explicit_keys,
                "allow_process_env": self._allow_process_env,
                "required_flags": eff_required,
                "excluded_flags": eff_excluded,
                "paid_only": eff_paid_only,
            }
            if has_var_kw:
                call_kwargs = candidate_kwargs
            else:
                call_kwargs = {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
            try:
                key = acquire_fn(**call_kwargs)
            except AIDecisionException:
                raise
            except Exception as exc:
                raise AIDecisionException(
                    E_DECISION_AUTH_NO_KEYS,
                    f"JITKeyHandler failed to acquire key: {redact_provider_error_text(str(exc))}",
                ) from exc
            if key:
                return key
        raise AIDecisionException(E_DECISION_AUTH_NO_KEYS, "No Gemini API key available from JITKeyHandler or explicit parameter.")

    def create_files_helper(self, **kwargs: Any) -> DecisionsFilesHelper:
        """Build a DecisionsFilesHelper sharing this client's API key provider and HTTP opener."""
        return DecisionsFilesHelper(
            api_key_provider=self._acquire_api_key,
            opener=self._urlopen,
            **kwargs,
        )

    def create(
        self,
        shared_input: Union[str, Mapping[str, Any], Sequence[Mapping[str, Any]]],
        questions: Mapping[str, Mapping[str, Any]],
        *,
        model: str = DEFAULT_DECISION_MODEL,
        paid_only: Optional[bool] = None,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        vault_path: Optional[Path | str] = None,
    ) -> DecisionResult:
        payload = build_decision_payload(shared_input, questions, model=model)
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        last_exc: Optional[Exception] = None
        for attempt in range(self._max_retries):
            api_key = self._acquire_api_key(
                paid_only=paid_only,
                required_flags=required_flags,
                excluded_flags=excluded_flags,
                vault_path=vault_path,
            )
            req = urllib.request.Request(
                self._endpoint_url,
                data=encoded,
                method="POST",
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json",
                },
            )
            try:
                with self._urlopen(req, timeout=self._timeout_seconds) as resp:
                    raw_body = resp.read().decode("utf-8")
                    data = json.loads(raw_body)
                if self._jit_key_handler is not None:
                    self._jit_key_handler.record_success(api_key)
                return parse_decision_response(
                    data,
                    expected_questions=payload["questions"],
                    model=payload["model"],
                )
            except urllib.error.HTTPError as http_err:
                status = int(http_err.code)
                raw_err = ""
                try:
                    raw_err = http_err.read().decode("utf-8", errors="replace")
                except Exception as read_exc:
                    _LOGGER.debug("Unable to read HTTP error body: %s", read_exc)
                safe_err = redact_provider_error_text(raw_err)
                err_code_str: Optional[str] = None
                try:
                    parsed_err = json.loads(raw_err)
                    if isinstance(parsed_err, dict) and isinstance(parsed_err.get("error"), dict):
                        err_code_str = str(parsed_err["error"].get("code") or "")
                except Exception as parse_exc:
                    _LOGGER.debug("HTTP error body is not JSON: %s", parse_exc)

                if status == 400:
                    # Never penalize API key for input safety refusals or caller payload issues
                    if err_code_str and err_code_str.lower() in SAFETY_BLOCK_ERROR_CODES:
                        raise AIDecisionSafetyBlockError(safe_err or "Input blocked by safety filter.", provider_code=err_code_str) from http_err
                    raise AIDecisionBadRequestError(safe_err or "Decisions API rejected payload (HTTP 400).", provider_code=err_code_str) from http_err

                if status in (401, 403):
                    if self._jit_key_handler is not None:
                        self._jit_key_handler.quarantine_key(api_key)
                    last_exc = AIDecisionException(E_DECISION_AUTH_NO_KEYS, f"Auth rejected ({status}): {safe_err}", http_status=status)
                    continue

                if status == 429:
                    if self._jit_key_handler is not None:
                        self._jit_key_handler.mark_rate_limited(api_key)
                    last_exc = AIDecisionException(E_DECISION_RATE_LIMITED, f"Rate limited (429): {safe_err}", http_status=429)
                    if attempt + 1 < self._max_retries:
                        time.sleep(self._backoff_seconds * (2 ** attempt))
                    continue

                if status >= 500:
                    if self._jit_key_handler is not None:
                        self._jit_key_handler.record_error(api_key)
                    last_exc = AIDecisionException(E_DECISION_TRANSPORT_ERROR, f"Server error ({status}): {safe_err}", http_status=status)
                    if attempt + 1 < self._max_retries:
                        time.sleep(self._backoff_seconds * (2 ** attempt))
                    continue

                raise AIDecisionException(E_DECISION_TRANSPORT_ERROR, f"Unexpected HTTP {status}: {safe_err}", http_status=status) from http_err
            except AIDecisionException:
                raise
            except Exception as exc:
                if self._jit_key_handler is not None:
                    self._jit_key_handler.record_error(api_key)
                last_exc = AIDecisionException(E_DECISION_TRANSPORT_ERROR, f"Transport error: {redact_provider_error_text(str(exc))}")
                if attempt + 1 < self._max_retries:
                    time.sleep(self._backoff_seconds * (2 ** attempt))

        assert last_exc is not None
        raise last_exc


AI_Decisions_Client = AIDecisionsClient
Noul_Answer = NoulAnswer
Choice_Answer = ChoiceAnswer
Score_Answer = ScoreAnswer
Decision_Result = DecisionResult
