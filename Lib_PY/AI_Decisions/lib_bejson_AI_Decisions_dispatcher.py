"""
Library:         lib_bejson_AI_Decisions_dispatcher.py
Family:          AI_Decisions
Module Purpose:  Peer DecisionDispatcher to AI_Core's AIDispatcher with JITKeyHandler flag parity, opt-in AIPreprocessor binding, calibration gating, BEJSON 105 audit logging, and optional downstream AIDispatcher handoff.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key & Preprocessor Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   c4a9e3b1-58d2-4f76-9e14-31b7d8f20a65
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

_THIS_DIR = Path(__file__).resolve().parent
_AI_CORE_DIR = _THIS_DIR.parent / "AI_Core"
for _p in (str(_THIS_DIR), str(_AI_CORE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_AI_Core_jit_key_handler import JITKeyHandler  # noqa: E402
from lib_bejson_AI_Decisions_client import (  # noqa: E402
    AIDecisionsClient,
    ChoiceAnswer,
    DEFAULT_KEY_PROVIDER,
    DecisionResult,
)
from lib_bejson_AI_Decisions_core_bridge import append_decision_audit_105  # noqa: E402
from lib_bejson_AI_Decisions_evaluator import gate_choice  # noqa: E402
from lib_bejson_AI_Decisions_models import DEFAULT_DECISION_MODEL, resolve_decision_model  # noqa: E402

VERSION = "1.0.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Decisions_dispatcher")

SharedInputType = Union[str, Mapping[str, Any], Sequence[Mapping[str, Any]]]


def preprocess_decision_input(
    shared_input: SharedInputType,
    *,
    preprocessor: Any,
    model: str = DEFAULT_DECISION_MODEL,
    system_instruction: Optional[str] = None,
    max_input_tokens: Optional[int] = None,
    bubble_enabled: Optional[bool] = None,
    bubble_context_dir: Optional[Path | str] = None,
    bubble_config_dir: Optional[Path | str] = None,
) -> Tuple[SharedInputType, Dict[str, Any]]:
    """
    Opt-in adapter binding shared_input to AI_Core's AIPreprocessor.process().

    - Text strings and text blocks pass through AIPreprocessor.process() with
      max_input_tokens defaulting to the decision model's context window (262,144).
    - Non-text media blocks (image, video, audio, document) pass through untouched.
    - Any resulting system_instruction (from default_system_instruction,
      <system_config>, or Context Bubble) is prepended as a leading text block.
    """
    spec = resolve_decision_model(model)
    token_limit = int(max_input_tokens) if max_input_tokens is not None else spec.context_window_tokens

    def _build_req(prompt_text: str, include_sys: bool) -> Dict[str, Any]:
        req: Dict[str, Any] = {
            "prompt": prompt_text,
            "max_input_tokens": token_limit,
        }
        if include_sys and system_instruction:
            req["system_instruction"] = system_instruction
        if bubble_enabled is not None:
            req["bubble_enabled"] = bool(bubble_enabled)
        if bubble_context_dir is not None:
            req["bubble_context_dir"] = str(bubble_context_dir)
        if bubble_config_dir is not None:
            req["bubble_config_dir"] = str(bubble_config_dir)
        return req

    if isinstance(shared_input, str):
        processed = preprocessor.process(_build_req(shared_input, include_sys=True))
        sys_text = str(processed.get("system_instruction", "") or "").strip()
        clean_prompt = str(processed.get("prompt", "") or "").strip()
        meta: Dict[str, Any] = {
            "estimated_input_tokens": processed.get("_estimated_input_tokens", 0),
            "xml_blocks": processed.get("_xml_blocks", {}),
            "system_instruction": sys_text,
        }
        if sys_text:
            blocks: List[Dict[str, Any]] = [{"type": "text", "text": sys_text}]
            if clean_prompt:
                blocks.append({"type": "text", "text": clean_prompt})
            return blocks, meta
        return clean_prompt, meta

    if isinstance(shared_input, Mapping):
        raw_blocks: List[Mapping[str, Any]] = [shared_input]
    else:
        raw_blocks = list(shared_input)

    out_blocks: List[Dict[str, Any]] = []
    collected_sys: List[str] = []
    merged_xml: Dict[str, Any] = {}
    total_estimated_tokens = 0
    saw_text_block = False

    for blk in raw_blocks:
        if isinstance(blk, Mapping) and blk.get("type") == "text":
            saw_text_block = True
            processed = preprocessor.process(_build_req(str(blk.get("text", "")), include_sys=not collected_sys))
            sys_text = str(processed.get("system_instruction", "") or "").strip()
            if sys_text and sys_text not in collected_sys:
                collected_sys.append(sys_text)
            clean_text = str(processed.get("prompt", "") or "").strip()
            if clean_text:
                updated_blk = dict(blk)
                updated_blk["text"] = clean_text
                out_blocks.append(updated_blk)
            total_estimated_tokens += int(processed.get("_estimated_input_tokens", 0) or 0)
            for k, v in dict(processed.get("_xml_blocks", {})).items():
                merged_xml[k] = v
        elif isinstance(blk, Mapping):
            out_blocks.append(dict(blk))

    if not saw_text_block and system_instruction:
        collected_sys.append(str(system_instruction).strip())

    combined_sys = "\n\n".join(s for s in collected_sys if s)
    if combined_sys:
        out_blocks.insert(0, {"type": "text", "text": combined_sys})

    meta = {
        "estimated_input_tokens": total_estimated_tokens,
        "xml_blocks": merged_xml,
        "system_instruction": combined_sys,
    }
    return out_blocks, meta


Preprocess_Decision_Input = preprocess_decision_input


class DecisionDispatcher:
    """
    Peer dispatcher to AI_Core's AIDispatcher for calibrated Gemini Decisions API calls.

    - Reuses AI_Core's JITKeyHandler with full flag-filtering parity (paid_only,
      required_flags, excluded_flags) and error redaction without modifying AI_Core.
    - Supports opt-in AIPreprocessor binding (preprocessor=None by default so pure
      programmatic/multimodal classification stays untouched).
    - Can operate standalone via dispatch(...) or as a zero-output-token triage front
      door via route_and_dispatch(...) with optional handoff to AIDispatcher.
    """

    def __init__(
        self,
        *,
        decisions_client: Optional[AIDecisionsClient] = None,
        jit_key_handler: Optional[JITKeyHandler] = None,
        api_key: Optional[str] = None,
        preprocessor: Optional[Any] = None,
        ai_dispatcher: Optional[Any] = None,
        route_handlers: Optional[Mapping[str, Callable[[DecisionResult], Any]]] = None,
        audit_log_path: Optional[str | Path] = None,
        default_model: str = DEFAULT_DECISION_MODEL,
        provider: str = DEFAULT_KEY_PROVIDER,
        vault_path: Optional[Path | str] = None,
        explicit_keys: Optional[Sequence[str]] = None,
        allow_process_env: bool = True,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        paid_only: bool = False,
        endpoint_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
        backoff_seconds: float = 0.5,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._preprocessor = preprocessor
        self._ai_dispatcher = ai_dispatcher
        self._route_handlers: Dict[str, Callable[[DecisionResult], Any]] = dict(route_handlers or {})
        self._audit_log_path = Path(audit_log_path) if audit_log_path else None
        self._default_model = resolve_decision_model(default_model).model_id
        self._paid_only = bool(paid_only)
        self._required_flags = list(required_flags) if required_flags is not None else None
        self._excluded_flags = list(excluded_flags) if excluded_flags is not None else None
        self._vault_path = Path(vault_path) if vault_path else None

        if decisions_client is not None:
            self._decisions_client = decisions_client
        else:
            effective_jit = jit_key_handler
            if effective_jit is None and not api_key:
                effective_jit = JITKeyHandler()
            client_kwargs: Dict[str, Any] = {
                "jit_key_handler": effective_jit,
                "api_key": api_key,
                "timeout_seconds": timeout_seconds,
                "max_retries": max_retries,
                "backoff_seconds": backoff_seconds,
                "opener": opener,
                "provider": provider,
                "vault_path": self._vault_path,
                "explicit_keys": explicit_keys,
                "allow_process_env": allow_process_env,
                "required_flags": self._required_flags,
                "excluded_flags": self._excluded_flags,
                "paid_only": self._paid_only,
            }
            if endpoint_url is not None:
                client_kwargs["endpoint_url"] = endpoint_url
            self._decisions_client = AIDecisionsClient(**client_kwargs)

    @property
    def client(self) -> AIDecisionsClient:
        return self._decisions_client

    @property
    def preprocessor(self) -> Optional[Any]:
        return self._preprocessor

    def register_route(self, route_name: str, handler: Callable[[DecisionResult], Any]) -> None:
        self._route_handlers[str(route_name)] = handler

    def _prepare_input(
        self,
        shared_input: SharedInputType,
        *,
        model: str,
        use_preprocessor: Optional[bool],
        system_instruction: Optional[str],
        max_input_tokens: Optional[int],
    ) -> Tuple[SharedInputType, Optional[Dict[str, Any]]]:
        should_preprocess = (
            self._preprocessor is not None
            if use_preprocessor is None
            else (bool(use_preprocessor) and self._preprocessor is not None)
        )
        if not should_preprocess:
            return shared_input, None
        return preprocess_decision_input(
            shared_input,
            preprocessor=self._preprocessor,
            model=model,
            system_instruction=system_instruction,
            max_input_tokens=max_input_tokens,
        )

    def dispatch(
        self,
        shared_input: SharedInputType,
        questions: Mapping[str, Mapping[str, Any]],
        *,
        model: Optional[str] = None,
        paid_only: Optional[bool] = None,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        vault_path: Optional[Path | str] = None,
        use_preprocessor: Optional[bool] = None,
        system_instruction: Optional[str] = None,
        max_input_tokens: Optional[int] = None,
        audit_action: Optional[str] = None,
    ) -> DecisionResult:
        """Execute a calibrated decision call with opt-in preprocessing and key-flag parity."""
        active_model = model or self._default_model
        prepared_input, _ = self._prepare_input(
            shared_input,
            model=active_model,
            use_preprocessor=use_preprocessor,
            system_instruction=system_instruction,
            max_input_tokens=max_input_tokens,
        )
        result = self._decisions_client.create(
            prepared_input,
            questions,
            model=active_model,
            paid_only=self._paid_only if paid_only is None else paid_only,
            required_flags=self._required_flags if required_flags is None else required_flags,
            excluded_flags=self._excluded_flags if excluded_flags is None else excluded_flags,
            vault_path=self._vault_path if vault_path is None else vault_path,
        )
        if self._audit_log_path is not None and audit_action is not None:
            append_decision_audit_105(
                self._audit_log_path,
                result,
                action_taken=str(audit_action),
            )
        return result

    def route_and_dispatch(
        self,
        *,
        shared_input: SharedInputType,
        questions: Mapping[str, Mapping[str, Any]],
        route_question_key: str = "route_target",
        confidence_floor: float = 0.75,
        default_fallback: str = "human_review",
        model: Optional[str] = None,
        dispatch_prompt: Optional[str] = None,
        dispatch_kwargs: Optional[Mapping[str, Any]] = None,
        bypass_routes: Sequence[str] = ("human_review",),
        paid_only: Optional[bool] = None,
        required_flags: Optional[Sequence[str]] = None,
        excluded_flags: Optional[Sequence[str]] = None,
        vault_path: Optional[Path | str] = None,
        use_preprocessor: Optional[bool] = None,
        system_instruction: Optional[str] = None,
        max_input_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Score with Decisions API (0 output tokens), gate route, and optionally hand off to AIDispatcher."""
        active_model = model or self._default_model
        prepared_input, preprocess_meta = self._prepare_input(
            shared_input,
            model=active_model,
            use_preprocessor=use_preprocessor,
            system_instruction=system_instruction,
            max_input_tokens=max_input_tokens,
        )
        eff_paid_only = self._paid_only if paid_only is None else paid_only
        eff_required = self._required_flags if required_flags is None else required_flags
        eff_excluded = self._excluded_flags if excluded_flags is None else excluded_flags
        eff_vault = self._vault_path if vault_path is None else vault_path

        decision_result = self._decisions_client.create(
            prepared_input,
            questions,
            model=active_model,
            paid_only=eff_paid_only,
            required_flags=eff_required,
            excluded_flags=eff_excluded,
            vault_path=eff_vault,
        )

        route_answer = decision_result.answers.get(route_question_key)
        if isinstance(route_answer, ChoiceAnswer):
            selected_route = gate_choice(
                route_answer,
                confidence_floor=confidence_floor,
                fallback=default_fallback,
            )
        else:
            selected_route = default_fallback

        dispatch_response: Any = None
        if selected_route in self._route_handlers:
            dispatch_response = self._route_handlers[selected_route](decision_result)
        elif selected_route not in bypass_routes and self._ai_dispatcher is not None and dispatch_prompt:
            kwargs = dict(dispatch_kwargs or {})
            if eff_paid_only and "paid_only" not in kwargs:
                kwargs["paid_only"] = True
            if eff_required is not None and "required_flags" not in kwargs:
                kwargs["required_flags"] = list(eff_required)
            if eff_excluded is not None and "excluded_flags" not in kwargs:
                kwargs["excluded_flags"] = list(eff_excluded)
            dispatch_response = self._ai_dispatcher.dispatch(dispatch_prompt, **kwargs)

        if self._audit_log_path is not None:
            append_decision_audit_105(
                self._audit_log_path,
                decision_result,
                action_taken=selected_route,
            )

        return {
            "route": selected_route,
            "decision_result": decision_result,
            "dispatch_response": dispatch_response,
            "preprocess_meta": preprocess_meta,
        }

    def health_check(self) -> Dict[str, Any]:
        """Non-network health report compatible with AICoreRouter health checks."""
        has_static = bool(getattr(self._decisions_client, "_static_api_key", None))
        has_jit = getattr(self._decisions_client, "_jit_key_handler", None) is not None
        healthy = has_static or has_jit
        reason = "" if healthy else "No static API key or JITKeyHandler configured on DecisionDispatcher."
        if not healthy:
            _LOGGER.warning("DecisionDispatcher health_check failed: %s", reason)
        return {
            "healthy": healthy,
            "reason_text": reason,
            "default_model": self._default_model,
            "has_preprocessor": self._preprocessor is not None,
            "has_ai_dispatcher": self._ai_dispatcher is not None,
        }

    Dispatch = dispatch
    Route_And_Dispatch = route_and_dispatch
    Register_Route = register_route
    Health_Check = health_check


Decision_Dispatcher = DecisionDispatcher
AIDecisionsDispatcher = DecisionDispatcher
