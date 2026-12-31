"""
Library:         test_ai_decisions.py
Family:          AI_Decisions
Module Purpose:  Unit, wire-mock, Files API lifecycle, BEJSON 105 persistence, Decision_Router, and governance tests for Lib_PY/AI_Decisions.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   d3da57ad-fce4-4872-a152-9a58d8e8a514
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
for _p in (
    str(_REPO_ROOT / "Lib_PY" / "AI_Decisions"),
    str(_REPO_ROOT / "Lib_PY" / "AI_Core"),
    str(_REPO_ROOT / "Lib_PY" / "Core"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_AI_Core_preprocessor import AIPreprocessor  # noqa: E402
from lib_bejson_AI_Decisions_client import AIDecisionsClient, ChoiceAnswer, NoulAnswer, ScoreAnswer  # noqa: E402
from lib_bejson_AI_Decisions_core_bridge import (  # noqa: E402
    append_decision_audit_105,
    read_audit_rows_as_dicts,
    save_rubric_105a,
)
from lib_bejson_AI_Decisions_dispatcher import DecisionDispatcher, preprocess_decision_input  # noqa: E402
from lib_bejson_AI_Decisions_errors import (  # noqa: E402
    AIDecisionBadRequestError,
    AIDecisionException,
    AIDecisionSafetyBlockError,
    E_DECISION_CALIBRATION_MISMATCH,
    E_DECISION_EMPTY_INPUT,
    E_DECISION_INVALID_CRITERIA,
    E_DECISION_INVALID_INPUT_BLOCK,
    E_DECISION_INVALID_MODEL,
    E_DECISION_INVALID_QUESTION_KEY,
    E_DECISION_INVALID_RESOLUTION,
    E_DECISION_RATE_LIMITED,
)
from lib_bejson_AI_Decisions_evaluator import (  # noqa: E402
    gate_choice,
    gate_noul,
    verify_calibration_alignment,
    weighted_decision_score,
)
from lib_bejson_AI_Decisions_files import TemporaryDecisionFile  # noqa: E402
from lib_bejson_AI_Decisions_orchestrator import DecisionRouter  # noqa: E402
from lib_bejson_AI_Decisions_schemas import build_decision_payload, build_json_text_block  # noqa: E402
from lib_bejson_AI_Decisions_validator import validate_ai_decisions_family  # noqa: E402


class _FakeHTTPResponse:
    def __init__(self, payload: Any, headers: Dict[str, str] | None = None) -> None:
        self._raw = json.dumps(payload).encode("utf-8") if not isinstance(payload, bytes) else payload
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args: Any) -> None:
        return None


class _FakeJITKeyHandler:
    def __init__(self, keys: List[str]) -> None:
        self._keys = list(keys)
        self._idx = 0
        self.successes: List[str] = []
        self.rate_limited: List[str] = []
        self.quarantined: List[str] = []
        self.errors: List[str] = []

    def acquire_key(self, provider: str = "gemini") -> str:
        k = self._keys[self._idx % len(self._keys)]
        self._idx += 1
        return k

    def record_success(self, key: str) -> None:
        self.successes.append(key)

    def mark_rate_limited(self, key: str) -> None:
        self.rate_limited.append(key)

    def quarantine_key(self, key: str) -> None:
        self.quarantined.append(key)

    def record_error(self, key: str) -> None:
        self.errors.append(key)


class AIDecisionsTests(unittest.TestCase):
    def test_preflight_rejects_invalid_models_and_keys_and_blocks(self) -> None:
        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload("hello", {"q": {"type": "noul", "instructions": "yes?"}}, model="gemini-3.8-flash")
        self.assertEqual(ctx.exception.error_code, E_DECISION_INVALID_MODEL)

        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload("   ", {"q": {"type": "noul", "instructions": "yes?"}})
        self.assertEqual(ctx.exception.error_code, E_DECISION_EMPTY_INPUT)

        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload("hello", {"bad key!": {"type": "noul", "instructions": "yes?"}})
        self.assertEqual(ctx.exception.error_code, E_DECISION_INVALID_QUESTION_KEY)

        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload(
                {"type": "document", "uri": "gs://bucket/a.pdf", "mime_type": "application/pdf"},
                {"q": {"type": "noul", "instructions": "ok?"}},
            )
        self.assertEqual(ctx.exception.error_code, E_DECISION_INVALID_INPUT_BLOCK)

        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload(
                {"type": "document", "uri": "https://example.com/a.pdf", "mime_type": "application/pdf", "resolution": "ultra_high"},
                {"q": {"type": "noul", "instructions": "ok?"}},
            )
        self.assertEqual(ctx.exception.error_code, E_DECISION_INVALID_RESOLUTION)

        with self.assertRaises(AIDecisionException) as ctx:
            build_decision_payload(
                "hello",
                {"q": {"type": "choice", "instructions": "pick", "criteria": {"only_one": "desc"}}},
            )
        self.assertEqual(ctx.exception.error_code, E_DECISION_INVALID_CRITERIA)

    def test_client_parses_decision2_full_0_to_1_range_and_uses_header_only(self) -> None:
        captured: Dict[str, Any] = {}

        def fake_open(req: Any, timeout: float = 30.0) -> _FakeHTTPResponse:
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            return _FakeHTTPResponse({
                "answers": {
                    "is_defect": {"type": "noul", "noul": 0.997, "confidence": 0.997},
                    "route_target": {
                        "type": "choice",
                        "choice": "billing",
                        "probabilities": {"billing": 0.99, "other": 0.01},
                        "confidence": 0.99,
                    },
                    "severity": {
                        "type": "score",
                        "score": 1.12,
                        "legend": {"0": "Low", "1": "Med", "2": "High"},
                        "probabilities": {"0": 0.03, "1": 0.83, "2": 0.14},
                        "confidence": 0.73,
                    },
                },
                "usage": {"total_input_tokens": 120, "total_output_tokens": 0, "total_tokens": 120},
            })

        jit = _FakeJITKeyHandler(["AIzaFakeKey001"])
        client = AIDecisionsClient(jit_key_handler=jit, opener=fake_open)
        res = client.create(
            [build_json_text_block({"order": 8821}), {"type": "text", "text": "Cracked mug"}],
            {
                "is_defect": {"type": "noul", "instructions": "Is the item damaged?"},
                "route_target": {"type": "choice", "instructions": "Which dept?", "criteria": {"billing": "", "other": ""}},
                "severity": {"type": "score", "instructions": "Severity?", "criteria": ["Low", "Med", "High"]},
            },
        )
        self.assertNotIn("key=", captured["url"])
        self.assertEqual(captured["headers"].get("X-goog-api-key"), "AIzaFakeKey001")
        self.assertEqual(jit.successes, ["AIzaFakeKey001"])
        self.assertIsInstance(res.answers["is_defect"], NoulAnswer)
        self.assertAlmostEqual(res.answers["is_defect"].noul, 0.997)
        self.assertIsInstance(res.answers["route_target"], ChoiceAnswer)
        self.assertEqual(gate_choice(res.answers["route_target"], confidence_floor=0.8), "billing")
        self.assertIsInstance(res.answers["severity"], ScoreAnswer)
        self.assertEqual(res.answers["severity"].top_level, "1")
        self.assertTrue(gate_noul(res.answers["is_defect"], yes_threshold=0.9))
        self.assertGreater(weighted_decision_score(res, {"is_defect": 0.5, "severity": 0.5}), 0.7)

        with self.assertRaises(AIDecisionException) as cal_ctx:
            verify_calibration_alignment(res, expected_model="gemini-decision-1")
        self.assertEqual(cal_ctx.exception.error_code, E_DECISION_CALIBRATION_MISMATCH)

    def test_safety_block_does_not_penalize_key_and_429_rotates(self) -> None:
        jit = _FakeJITKeyHandler(["KEY_A", "KEY_B"])

        def safety_open(req: Any, timeout: float = 30.0) -> Any:
            body = json.dumps({"error": {"code": "safety", "message": "Blocked"}}).encode("utf-8")
            raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(body))

        client = AIDecisionsClient(jit_key_handler=jit, opener=safety_open)
        with self.assertRaises(AIDecisionSafetyBlockError):
            client.create("bad input", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertEqual(jit.quarantined, [])
        self.assertEqual(jit.rate_limited, [])

        calls = {"n": 0}
        def rate_limit_then_ok(req: Any, timeout: float = 30.0) -> Any:
            calls["n"] += 1
            if calls["n"] == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, io.BytesIO(b"rate limit"))
            return _FakeHTTPResponse({"answers": {"q": {"type": "noul", "noul": 0.8, "confidence": 0.8}}, "usage": {"total_output_tokens": 0}})

        jit2 = _FakeJITKeyHandler(["KEY_A", "KEY_B"])
        client2 = AIDecisionsClient(jit_key_handler=jit2, opener=rate_limit_then_ok, backoff_seconds=0.0)
        res = client2.create("hello", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertEqual(jit2.rate_limited, ["KEY_A"])
        self.assertEqual(jit2.successes, ["KEY_B"])
        self.assertAlmostEqual(res.answers["q"].noul, 0.8)

    def test_files_helper_upload_poll_and_auto_delete(self) -> None:
        seen: List[str] = []

        def fake_files_open(req: Any, timeout: float = 60.0) -> _FakeHTTPResponse:
            seen.append(f"{req.get_method()} {req.full_url}")
            if req.get_method() == "POST" and "/upload/v1beta/files" in req.full_url:
                return _FakeHTTPResponse({}, headers={"X-Goog-Upload-URL": "https://upload.local/session1"})
            if req.get_method() == "POST" and "upload.local/session1" in req.full_url:
                return _FakeHTTPResponse({"file": {"name": "files/abc123", "uri": "https://files.local/abc123", "state": "PROCESSING"}})
            if req.get_method() == "GET" and "files/abc123" in req.full_url:
                return _FakeHTTPResponse({"file": {"name": "files/abc123", "uri": "https://files.local/abc123", "state": "ACTIVE"}})
            if req.get_method() == "DELETE" and "files/abc123" in req.full_url:
                return _FakeHTTPResponse({})
            raise AssertionError(f"Unexpected call: {req.get_method()} {req.full_url}")

        client = AIDecisionsClient(api_key="STATIC_KEY", opener=fake_files_open)
        helper = client.create_files_helper(poll_interval_seconds=0.0)
        with tempfile.TemporaryDirectory() as td:
            pdf = Path(td) / "sample.pdf"
            pdf.write_bytes(b"%PDF-1.4 test")
            with TemporaryDecisionFile(helper, pdf, mime_type="application/pdf", resolution="low") as blk:
                self.assertEqual(blk["type"], "document")
                self.assertEqual(blk["uri"], "https://files.local/abc123")
                self.assertEqual(blk["resolution"], "low")
        self.assertTrue(any(s.startswith("DELETE ") for s in seen))

    def test_bejson_105_persistence_and_decision_router(self) -> None:
        def fake_open(req: Any, timeout: float = 30.0) -> _FakeHTTPResponse:
            return _FakeHTTPResponse({
                "answers": {
                    "route_target": {
                        "type": "choice",
                        "choice": "fast_summary",
                        "probabilities": {"fast_summary": 0.92, "human_review": 0.08},
                        "confidence": 0.92,
                    }
                },
                "usage": {"total_input_tokens": 55, "total_output_tokens": 0},
            })

        class _FakeDispatcher:
            def __init__(self) -> None:
                self.called_with: List[str] = []

            def dispatch(self, prompt: str, **kwargs: Any) -> Dict[str, Any]:
                self.called_with.append(prompt)
                return {"text": "summary done"}

        with tempfile.TemporaryDirectory() as td:
            rubric_path = Path(td) / "rubric.105a.bejson"
            audit_path = Path(td) / "audit.105.bejson"
            q = {"route_target": {"type": "choice", "instructions": "Route?", "criteria": {"fast_summary": "", "human_review": ""}}}
            save_rubric_105a(rubric_path, q)
            self.assertTrue(rubric_path.is_file())

            disp = _FakeDispatcher()
            client = AIDecisionsClient(api_key="KEY", opener=fake_open)
            router = DecisionRouter(decisions_client=client, ai_dispatcher=disp, audit_log_path=audit_path)
            out = router.route_and_dispatch(
                shared_input="Invoice #123",
                questions=q,
                confidence_floor=0.75,
                dispatch_prompt="Summarize Invoice #123",
            )
            self.assertEqual(out["route"], "fast_summary")
            self.assertEqual(out["dispatch_response"], {"text": "summary done"})
            rows = read_audit_rows_as_dicts(audit_path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["Action_Taken"], "fast_summary")
            self.assertEqual(rows[0]["Output_Tokens"], 0)

    def test_static_family_governance(self) -> None:
        violations = validate_ai_decisions_family()
        self.assertEqual(violations, [], f"Governance violations: {violations}")

    def test_key_flag_parity_forwarded_to_jit_key_handler(self) -> None:
        captured_calls: List[Dict[str, Any]] = []

        class _FlagAwareJIT:
            def acquire_key(
                self,
                provider: str = "geminirest",
                vault_path: Any = None,
                explicit_keys: Any = None,
                allow_process_env: bool = True,
                required_flags: Any = None,
                excluded_flags: Any = None,
                paid_only: bool = False,
            ) -> str:
                captured_calls.append({
                    "provider": provider,
                    "required_flags": required_flags,
                    "excluded_flags": excluded_flags,
                    "paid_only": paid_only,
                })
                return "PAID_KEY_001"

            def record_success(self, key: str) -> None:
                return None

        def fake_open(req: Any, timeout: float = 30.0) -> _FakeHTTPResponse:
            return _FakeHTTPResponse({
                "answers": {"ok": {"type": "noul", "noul": 0.91, "confidence": 0.91}},
                "usage": {"total_input_tokens": 12, "total_output_tokens": 0},
            })

        jit = _FlagAwareJIT()
        dispatcher = DecisionDispatcher(
            jit_key_handler=jit,
            opener=fake_open,
            paid_only=True,
            required_flags=["tier1"],
            excluded_flags=["legacy"],
        )
        res = dispatcher.dispatch("sensitive doc", {"ok": {"type": "noul", "instructions": "safe?"}})
        self.assertAlmostEqual(res.answers["ok"].noul, 0.91)
        self.assertEqual(len(captured_calls), 1)
        self.assertEqual(captured_calls[0]["provider"], "geminirest")
        self.assertTrue(captured_calls[0]["paid_only"])
        self.assertEqual(captured_calls[0]["required_flags"], ["tier1"])
        self.assertEqual(captured_calls[0]["excluded_flags"], ["legacy"])

        # Per-call override to free-tier key selection
        dispatcher.dispatch("public doc", {"ok": {"type": "noul", "instructions": "safe?"}}, paid_only=False, required_flags=[])
        self.assertFalse(captured_calls[1]["paid_only"])
        self.assertEqual(captured_calls[1]["required_flags"], [])

    def test_decision_dispatcher_opt_in_preprocessor_and_multimodal_passthrough(self) -> None:
        sent_payloads: List[Dict[str, Any]] = []

        def fake_open(req: Any, timeout: float = 30.0) -> _FakeHTTPResponse:
            sent_payloads.append(json.loads(req.data.decode("utf-8")))
            return _FakeHTTPResponse({
                "answers": {
                    "route_target": {
                        "type": "choice",
                        "choice": "escalate",
                        "probabilities": {"escalate": 0.94, "human_review": 0.06},
                        "confidence": 0.94,
                    }
                },
                "usage": {"total_input_tokens": 80, "total_output_tokens": 0},
            })

        raw_with_xml = "<system_config>Strict rubric mode.</system_config>\nUser ticket body"
        q = {"route_target": {"type": "choice", "instructions": "Route?", "criteria": {"escalate": "", "human_review": ""}}}

        # 1. Default (preprocessor=None): raw text is NOT mutated
        plain_disp = DecisionDispatcher(api_key="KEY", opener=fake_open)
        plain_disp.dispatch(raw_with_xml, q)
        self.assertEqual(sent_payloads[0]["input"], raw_with_xml)

        # 2. Opt-in AIPreprocessor: extracts <system_config> into leading text block and preserves media blocks
        pre = AIPreprocessor(max_input_tokens=32000)
        pre_disp = DecisionDispatcher(api_key="KEY", opener=fake_open, preprocessor=pre)
        doc_block = {"type": "document", "uri": "https://files.local/doc1", "mime_type": "application/pdf"}
        out = pre_disp.route_and_dispatch(
            shared_input=[{"type": "text", "text": raw_with_xml}, doc_block],
            questions=q,
        )
        self.assertEqual(out["route"], "escalate")
        self.assertIsNotNone(out["preprocess_meta"])
        self.assertEqual(out["preprocess_meta"]["system_instruction"], "Strict rubric mode.")
        sent_blocks = sent_payloads[1]["input"]
        self.assertEqual(sent_blocks[0], {"type": "text", "text": "Strict rubric mode."})
        self.assertEqual(sent_blocks[1], {"type": "text", "text": "User ticket body"})
        self.assertEqual(sent_blocks[2], doc_block)

        # 3. Context window override: text > 32k tokens still succeeds against 262,144 decision window
        big_text = "word " * 40000
        processed_big, meta_big = preprocess_decision_input(big_text, preprocessor=pre)
        self.assertIsInstance(processed_big, str)
        self.assertGreater(meta_big["estimated_input_tokens"], 32000)

    def test_decision_dispatcher_health_check(self) -> None:
        healthy_disp = DecisionDispatcher(api_key="KEY")
        rep = healthy_disp.health_check()
        self.assertTrue(rep["healthy"])
        self.assertFalse(rep["has_preprocessor"])

        empty_client = AIDecisionsClient(api_key=None, jit_key_handler=None)
        unhealthy_disp = DecisionDispatcher(decisions_client=empty_client)
        bad_rep = unhealthy_disp.health_check()
        self.assertFalse(bad_rep["healthy"])
        self.assertIn("No static API key", bad_rep["reason_text"])


if __name__ == "__main__":
    unittest.main()
