# `Lib_PY/AI_Decisions` - Additive Gemini Decisions API Layer (`v1.1.0`)

Zero-dependency Python 3.10+ sibling family for the Gemini Decisions API (`POST /v1beta/decisions`, `gemini-decision-2` / `gemini-decision-1`) with **zero modifications** to `Lib_PY/AI_Core/`. Provides a peer `DecisionDispatcher` alongside `AI_Core`'s `AIDispatcher` for calibrated, zero-output-token scoring and routing.

- **Error Code Block:** `800-819` (reserved `820-829`).
- **Key Reuse & Flag Parity:** Imports `JITKeyHandler` and `redact_provider_error_text` from `Lib_PY/AI_Core/` read-only with full `paid_only`, `required_flags`, and `excluded_flags` parity (default provider `geminirest`); API keys travel exclusively in `x-goog-api-key`.
- **Peer Dispatcher & Opt-In Preprocessor:** `DecisionDispatcher` (`Decision_Dispatcher`, with backwards-compatible `DecisionRouter` alias) supports standalone `dispatch(...)`, zero-output-token triage via `route_and_dispatch(...)`, `health_check()`, and opt-in `AIPreprocessor` binding (`preprocessor=None` by default) via `preprocess_decision_input(...)` using the 262,144-token decision window.
- **Capabilities:** Strict pre-flight validation (`noul`, `choice`, `score`, multimodal blocks, resolution limits, `gs://` rejection), stdlib resumable Files API uploader with `Temporary_Decision_File` auto-cleanup, `[0, 1]` `gemini-decision-2` response parsing, and BEJSON `105a` rubric & `105` audit log persistence.

```bash
python3 -m unittest discover -s Lib_PY/AI_Decisions/tests -v
```

*Author: Elton Boehnen - License: PolyForm Noncommercial 1.0.0*
