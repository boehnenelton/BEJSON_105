"""
Library:         lib_bejson_AI_Decisions_schemas.py
Family:          AI_Decisions
Module Purpose:  Typed builders and strict pre-flight validators for Decisions API multimodal inputs and noul/choice/score questions.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   5681826f-288e-47fb-b997-45f5ab9f24af
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from lib_bejson_AI_Decisions_errors import (
    AIDecisionException,
    E_DECISION_EMPTY_INPUT,
    E_DECISION_INVALID_CRITERIA,
    E_DECISION_INVALID_INPUT_BLOCK,
    E_DECISION_INVALID_QUESTION_KEY,
    E_DECISION_INVALID_QUESTION_TYPE,
    E_DECISION_INVALID_RESOLUTION,
    E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
)
from lib_bejson_AI_Decisions_models import DEFAULT_DECISION_MODEL, resolve_decision_model

VERSION = "1.0.0"

QUESTION_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_QUESTIONS = 1000
MIN_OPTIONS_OR_LEVELS = 2
MAX_OPTIONS_OR_LEVELS = 255
MAX_OPTION_KEY_CHARS = 128
MAX_OPTION_KEY_UTF8_BYTES = 512
MAX_JSON_NESTING_DEPTH = 100
MAX_INLINE_REQUEST_BYTES = 100 * 1024 * 1024
MAX_INLINE_PDF_BYTES = 50 * 1024 * 1024

ALLOWED_QUESTION_TYPES = frozenset({"noul", "choice", "score"})
ALLOWED_BLOCK_TYPES = frozenset({"text", "image", "audio", "video", "document"})
FORBIDDEN_BLOCK_TYPES = frozenset({"thought", "tool_call", "tool_result", "function_call", "function_response"})

IMAGE_RESOLUTIONS = frozenset({"low", "medium", "high", "ultra_high"})
VIDEO_PDF_RESOLUTIONS = frozenset({"low", "medium", "high"})

SUPPORTED_MIME_BY_BLOCK: Dict[str, frozenset[str]] = {
    "image": frozenset({
        "image/png", "image/jpeg", "image/webp", "image/heic", "image/heif",
        "image/gif", "image/bmp", "image/tiff",
    }),
    "audio": frozenset({
        "audio/wav", "audio/mp3", "audio/mpeg", "audio/aiff", "audio/aac",
        "audio/ogg", "audio/flac", "audio/m4a", "audio/opus", "audio/webm",
        "audio/l16", "audio/alaw", "audio/mulaw",
    }),
    "video": frozenset({
        "video/mp4", "video/mpeg", "video/mov", "video/avi", "video/webm",
        "video/wmv", "video/x-flv", "video/3gpp",
    }),
    "document": frozenset({"application/pdf"}),
}


def compute_batch_signature(questions: Mapping[str, Any]) -> str:
    """Deterministic SHA-256 signature of sorted question keys for Gemini Decision 2 batch calibration tracking."""
    canonical = json.dumps(sorted(str(k) for k in questions.keys()), separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _check_nesting_depth(obj: Any, current: int = 0) -> None:
    if current > MAX_JSON_NESTING_DEPTH:
        raise AIDecisionException(
            E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
            f"JSON nesting depth exceeds maximum allowed ({MAX_JSON_NESTING_DEPTH}).",
        )
    if isinstance(obj, Mapping):
        for v in obj.values():
            _check_nesting_depth(v, current + 1)
    elif isinstance(obj, list):
        for item in obj:
            _check_nesting_depth(item, current + 1)


def _estimate_b64_bytes(b64_text: str) -> int:
    clean = b64_text.strip()
    padding = 2 if clean.endswith("==") else (1 if clean.endswith("=") else 0)
    return max(0, (len(clean) * 3) // 4 - padding)


def _validate_option_key(key: Any) -> str:
    if not isinstance(key, str) or not key:
        raise AIDecisionException(E_DECISION_INVALID_CRITERIA, "Choice option key must be a non-empty string.")
    if len(key) > MAX_OPTION_KEY_CHARS:
        raise AIDecisionException(
            E_DECISION_INVALID_CRITERIA,
            f"Choice option key '{key[:32]}...' exceeds {MAX_OPTION_KEY_CHARS} characters.",
        )
    if len(key.encode("utf-8")) > MAX_OPTION_KEY_UTF8_BYTES:
        raise AIDecisionException(
            E_DECISION_INVALID_CRITERIA,
            f"Choice option key '{key[:32]}...' exceeds {MAX_OPTION_KEY_UTF8_BYTES} UTF-8 bytes.",
        )
    if key != key.strip():
        raise AIDecisionException(
            E_DECISION_INVALID_CRITERIA,
            f"Choice option key {key!r} must not have leading or trailing spaces.",
        )
    for ch in key:
        code = ord(ch)
        if code < 32 or code == 127:
            raise AIDecisionException(
                E_DECISION_INVALID_CRITERIA,
                f"Choice option key {key!r} contains disallowed control characters.",
            )
        if ch.isspace() and ch != " ":
            raise AIDecisionException(
                E_DECISION_INVALID_CRITERIA,
                f"Choice option key {key!r} contains disallowed non-ASCII or non-space whitespace.",
            )
    return key


def _validate_instructions(q_key: str, instructions: Any) -> Any:
    if isinstance(instructions, str):
        if not instructions.strip():
            raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"Question '{q_key}' instructions cannot be empty.")
        return instructions
    if isinstance(instructions, Mapping):
        if instructions.get("type") != "text" or not isinstance(instructions.get("text"), str) or not instructions["text"].strip():
            raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"Question '{q_key}' instructions must be text-only.")
        return {"type": "text", "text": instructions["text"]}
    if isinstance(instructions, list) and instructions:
        normalized = []
        for idx, blk in enumerate(instructions):
            if not isinstance(blk, Mapping) or blk.get("type") != "text" or not isinstance(blk.get("text"), str):
                raise AIDecisionException(
                    E_DECISION_INVALID_CRITERIA,
                    f"Question '{q_key}' instructions[{idx}] must be a text block (media inside instructions is unsupported).",
                )
            normalized.append({"type": "text", "text": blk["text"]})
        return normalized
    raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"Question '{q_key}' requires non-empty text instructions.")


def validate_question(q_key: str, question: Mapping[str, Any]) -> Dict[str, Any]:
    if not isinstance(q_key, str) or not QUESTION_KEY_RE.match(q_key):
        raise AIDecisionException(
            E_DECISION_INVALID_QUESTION_KEY,
            f"Question key {q_key!r} must be 1-64 ASCII characters matching [A-Za-z0-9_-]+.",
        )
    if not isinstance(question, Mapping):
        raise AIDecisionException(E_DECISION_INVALID_QUESTION_TYPE, f"Question '{q_key}' must be a mapping.")

    q_type = question.get("type")
    if q_type not in ALLOWED_QUESTION_TYPES:
        raise AIDecisionException(
            E_DECISION_INVALID_QUESTION_TYPE,
            f"Question '{q_key}' has unsupported type {q_type!r}. Allowed: noul, choice, score.",
        )

    instructions = _validate_instructions(q_key, question.get("instructions"))
    out: Dict[str, Any] = {"type": q_type, "instructions": instructions}

    criteria = question.get("criteria")
    if q_type == "noul":
        if criteria is not None:
            if not isinstance(criteria, Mapping):
                raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"noul question '{q_key}' criteria must be a mapping.")
            clean_crit: Dict[str, str] = {}
            for k in ("true_description", "false_description"):
                if k in criteria and criteria[k] is not None:
                    if not isinstance(criteria[k], str):
                        raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"noul '{q_key}' {k} must be a string.")
                    clean_crit[k] = criteria[k]
            if clean_crit:
                out["criteria"] = clean_crit
    elif q_type == "choice":
        if not isinstance(criteria, Mapping):
            raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"choice question '{q_key}' requires a criteria mapping.")
        if not (MIN_OPTIONS_OR_LEVELS <= len(criteria) <= MAX_OPTIONS_OR_LEVELS):
            raise AIDecisionException(
                E_DECISION_INVALID_CRITERIA,
                f"choice question '{q_key}' must define between {MIN_OPTIONS_OR_LEVELS} and {MAX_OPTIONS_OR_LEVELS} options.",
            )
        clean_choice: Dict[str, str] = {}
        for opt_k, opt_desc in criteria.items():
            valid_k = _validate_option_key(opt_k)
            if not isinstance(opt_desc, str):
                raise AIDecisionException(
                    E_DECISION_INVALID_CRITERIA,
                    f"choice question '{q_key}' option '{valid_k}' description must be a string (use '' if self-explanatory).",
                )
            clean_choice[valid_k] = opt_desc
        out["criteria"] = clean_choice
    elif q_type == "score":
        if not isinstance(criteria, list):
            raise AIDecisionException(E_DECISION_INVALID_CRITERIA, f"score question '{q_key}' requires a criteria list of strings.")
        if not (MIN_OPTIONS_OR_LEVELS <= len(criteria) <= MAX_OPTIONS_OR_LEVELS):
            raise AIDecisionException(
                E_DECISION_INVALID_CRITERIA,
                f"score question '{q_key}' must define between {MIN_OPTIONS_OR_LEVELS} and {MAX_OPTIONS_OR_LEVELS} levels.",
            )
        clean_levels: List[str] = []
        for idx, desc in enumerate(criteria):
            if not isinstance(desc, str) or not desc.strip():
                raise AIDecisionException(
                    E_DECISION_INVALID_CRITERIA,
                    f"score question '{q_key}' level {idx} must be a non-empty string.",
                )
            clean_levels.append(desc)
        out["criteria"] = clean_levels

    return out


def validate_input_block(block: Mapping[str, Any]) -> tuple[Dict[str, Any], int]:
    if not isinstance(block, Mapping):
        raise AIDecisionException(E_DECISION_INVALID_INPUT_BLOCK, "Each input content block must be a mapping.")
    b_type = block.get("type")
    if b_type in FORBIDDEN_BLOCK_TYPES:
        raise AIDecisionException(
            E_DECISION_INVALID_INPUT_BLOCK,
            f"Input block type '{b_type}' is not supported by the Decisions API.",
        )
    if b_type not in ALLOWED_BLOCK_TYPES:
        raise AIDecisionException(
            E_DECISION_INVALID_INPUT_BLOCK,
            f"Unknown input block type {b_type!r}. Allowed: text, image, audio, video, document.",
        )

    if b_type == "text":
        text_val = block.get("text")
        if not isinstance(text_val, str) or not text_val:
            raise AIDecisionException(E_DECISION_EMPTY_INPUT, "Text input block requires a non-empty 'text' string.")
        return {"type": "text", "text": text_val}, 0

    has_data = isinstance(block.get("data"), str) and bool(block.get("data"))
    has_uri = isinstance(block.get("uri"), str) and bool(block.get("uri"))
    if has_data == has_uri:
        raise AIDecisionException(
            E_DECISION_INVALID_INPUT_BLOCK,
            f"Block '{b_type}' must provide exactly one of 'data' (base64) or 'uri'.",
        )

    mime_type = block.get("mime_type")
    if not isinstance(mime_type, str) or mime_type not in SUPPORTED_MIME_BY_BLOCK[b_type]:
        raise AIDecisionException(
            E_DECISION_INVALID_INPUT_BLOCK,
            f"Unsupported mime_type {mime_type!r} for '{b_type}' block.",
        )

    out: Dict[str, Any] = {"type": b_type, "mime_type": mime_type}
    inline_bytes = 0
    if has_data:
        b64_str = str(block["data"])
        inline_bytes = _estimate_b64_bytes(b64_str)
        if b_type == "document" and inline_bytes > MAX_INLINE_PDF_BYTES:
            raise AIDecisionException(
                E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
                f"Inline PDF exceeds 50 MB limit ({inline_bytes} bytes). Use Files API helper instead.",
            )
        out["data"] = b64_str
    else:
        uri_str = str(block["uri"]).strip()
        if uri_str.lower().startswith("gs://"):
            raise AIDecisionException(
                E_DECISION_INVALID_INPUT_BLOCK,
                "Direct Cloud Storage (gs://) URIs are not supported by the Decisions API.",
            )
        if not (uri_str.startswith("https://") or uri_str.startswith("http://")):
            raise AIDecisionException(
                E_DECISION_INVALID_INPUT_BLOCK,
                f"Input URI must be a Files API or HTTPS URL, got: {uri_str[:40]!r}.",
            )
        out["uri"] = uri_str

    if "resolution" in block and block["resolution"] is not None:
        res = block["resolution"]
        if b_type == "audio":
            raise AIDecisionException(
                E_DECISION_INVALID_RESOLUTION,
                "Resolution settings are not supported on audio input blocks.",
            )
        allowed_res = IMAGE_RESOLUTIONS if b_type == "image" else VIDEO_PDF_RESOLUTIONS
        if res not in allowed_res:
            raise AIDecisionException(
                E_DECISION_INVALID_RESOLUTION,
                f"Unsupported resolution {res!r} for '{b_type}' block. Allowed: {sorted(allowed_res)}.",
            )
        out["resolution"] = res

    if b_type == "document" and "processing" in block and block["processing"] is not None:
        if not isinstance(block["processing"], Mapping):
            raise AIDecisionException(E_DECISION_INVALID_INPUT_BLOCK, "Document 'processing' must be a mapping.")
        out["processing"] = dict(block["processing"])

    return out, inline_bytes


def build_text_block(text: str) -> Dict[str, str]:
    if not isinstance(text, str) or not text:
        raise AIDecisionException(E_DECISION_EMPTY_INPUT, "Text block requires a non-empty string.")
    return {"type": "text", "text": text}


def build_json_text_block(data: Any, *, trailing_newline: bool = True) -> Dict[str, str]:
    """Serialize structured JSON data as a plain text block (prevents key collision with content blocks)."""
    serialized = json.dumps(data, ensure_ascii=False)
    if trailing_newline:
        serialized += "\n"
    return {"type": "text", "text": serialized}


def build_inline_media_block(
    block_type: str,
    raw_bytes: bytes,
    mime_type: str,
    *,
    resolution: Optional[str] = None,
    processing: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    blk: Dict[str, Any] = {
        "type": block_type,
        "data": base64.b64encode(raw_bytes).decode("ascii"),
        "mime_type": mime_type,
    }
    if resolution is not None:
        blk["resolution"] = resolution
    if processing is not None:
        blk["processing"] = dict(processing)
    validated, _ = validate_input_block(blk)
    return validated


def build_decision_payload(
    shared_input: Union[str, Mapping[str, Any], Sequence[Mapping[str, Any]]],
    questions: Mapping[str, Mapping[str, Any]],
    *,
    model: str = DEFAULT_DECISION_MODEL,
) -> Dict[str, Any]:
    """Validate and construct a wire-ready /v1beta/decisions JSON payload."""
    spec = resolve_decision_model(model)

    if not isinstance(questions, Mapping) or not questions:
        raise AIDecisionException(E_DECISION_INVALID_CRITERIA, "At least 1 question is required.")
    if len(questions) > MAX_QUESTIONS:
        raise AIDecisionException(
            E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
            f"Too many questions ({len(questions)}); maximum is {MAX_QUESTIONS}.",
        )

    validated_questions = {k: validate_question(k, q) for k, q in questions.items()}

    total_inline_bytes = 0
    if isinstance(shared_input, str):
        if not shared_input.strip():
            raise AIDecisionException(E_DECISION_EMPTY_INPUT, "Shared input string cannot be empty.")
        normalized_input: Any = shared_input
    elif isinstance(shared_input, Mapping):
        normalized_input, total_inline_bytes = validate_input_block(shared_input)
    elif isinstance(shared_input, Sequence):
        if not shared_input:
            raise AIDecisionException(E_DECISION_EMPTY_INPUT, "Shared input block list cannot be empty.")
        blocks: List[Dict[str, Any]] = []
        for blk in shared_input:
            v_blk, b_len = validate_input_block(blk)
            blocks.append(v_blk)
            total_inline_bytes += b_len
        normalized_input = blocks
    else:
        raise AIDecisionException(E_DECISION_INVALID_INPUT_BLOCK, "Shared input must be a string, Content block, or list of blocks.")

    if total_inline_bytes > MAX_INLINE_REQUEST_BYTES:
        raise AIDecisionException(
            E_DECISION_PAYLOAD_LIMIT_EXCEEDED,
            f"Total inline media bytes ({total_inline_bytes}) exceeds 100 MB request limit.",
        )

    payload = {
        "model": spec.model_id,
        "input": normalized_input,
        "questions": validated_questions,
    }
    _check_nesting_depth(payload)
    return payload


Build_Decision_Payload = build_decision_payload
Compute_Batch_Signature = compute_batch_signature
