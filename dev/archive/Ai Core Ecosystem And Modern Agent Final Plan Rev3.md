> SUPERSEDED (2026-11-30): Archived during Rev 4.1 execution. See remediated_planning_doc.md and roadmap.md.

# Architectural Integration Reassessment: Native BEJSON 105 `Agentic_Cognitive_Core` MFDB with `Lib_PY/AI_Core` and Context Bubble

**Authoring Context:** Clean-Slate Integration Reassessment for Elton Boehnen's `libraries_105` Ecosystem  
**Target Libraries:** `Lib_PY/AI_Core` (v2.0–3.0, Release 301), `Lib_PY/AI_Extensions` (v1.0.0), `Lib_PY/Core/lib_bejson_Core_mfdb_core.py` (v3.1.0, Release 310)  
**Source Schema Cluster:** `Agentic_Cognitive_Core` v2.0.0 (`104a.mfdb.bejson` with `Ref_Integrity: "true"` + 10 Native BEJSON 105 Entity Tables)  
**Primary Integration Surface:** BEJSON 105 Context Bubble Engine (`lib_bejson_AI_Core_context_bubble.py` v3.0.0) & Tier 2 Config-Gated Registries  

---

## 1. Executive Reassessment: What Changes Now That the Schemas Are Native Format 105

Converting all ten entity tables of `Agentic_Cognitive_Core` from Foundational Era BEJSON 104 to **Integrity Era BEJSON 105** (with `Ref_Integrity: "true"` enabled on `104a.mfdb.bejson`, `field_uuid` on every column, index-0 `record_uuid` on every row, and declarative `fk_target_entity` / `fk_on_delete` constraints verified via `validate_mfdb_database(..., strict_fk=True)`) fundamentally simplifies integration with `Lib_PY/AI_Core`.

### 1.1 Architectural Delta: Before (Format 104) vs. After (Format 105 Reassessment)

| Integration Dimension | Prior Assessment (Format 104 Entities) | Reassessed Architecture (Native Format 105 Entities) | Net Engineering Impact |
| :--- | :--- | :--- | :--- |
| **`core_bridge.py` Compatibility** | Incompatible (`core_rows_as_dicts()` assumed `row[0] == record_uuid`, misaligning 104 columns by 1) | **100% Native** — `core_load()` and `core_rows_as_dicts()` decode all 10 entities directly without offset branching | Eliminates dual-era parsing code and index-shift bugs |
| **Referential Integrity (`*_fk`)** | Convention-only string IDs; adapter had to hand-validate FKs and guard orphan deletes | **Engine-Enforced (Phase 6 `Ref_Integrity`)** — `mfdb_core_add/update/delete_entity_record_105()` enforces FK existence on write and cycle-guarded `cascade`/`null`/`restrict` on delete | Deletes ~150 lines of custom FK validation from `AI_Extensions` |
| **Cell-Level Updates** | Required full-row index lookups (`bejson_core_update_field`) | **UUID-Addressed Atomic Cell Writes** via `mfdb_core_update_entity_record_105()` and `core_write_cell(doc, record_uuid, field_name, value)` | Immune to column reordering or row-index shifts |
| **New Requirement: Alias <-> UUID Translation** | Not needed (`agent_id_fk` stored `"AGT-001"` directly) | **Mandatory** — Phase 6 FKs store 36-char `record_uuid`s; prompts and LLM tools must translate `AGT-001 <-> record_uuid` so raw UUIDs never bloat the Context Bubble | Introduces a lightweight in-memory `UUIDAliasIndex` (O(1) bidirectional map) |
| **Core Refactor Footprint** | Zero required in `Lib_PY/AI_Core` | **Still Zero Required in `Lib_PY/AI_Core`** — all logic remains isolated in `Lib_PY/AI_Extensions` | Preserves `AI_Core` freeze manifest (`ERR_AI_FREEZE_MANIFEST_MISMATCH = 226`) |
| **Context Bubble Fit** | 2 composite slots (Slots 7 & 8 under `BUBBLE_MAX_ALLOTMENTS = 8`) | **Unchanged** — 2 composite slots (`cognitive_longterm` + `cognitive_working`) remain optimal; `StateSnapshot` and `AuditLog` stay out-of-band | Zero change to `context_bubble.py` or `bubble_allotments.py` |

### 1.2 Master 105 Cluster Topology & Integration Matrix

| File | Format | `record_uuid` | Declared FKs (`fk_target_entity` / `fk_on_delete`) | Context Bubble Surface | Refresh Cadence |
| :--- | :---: | :---: | :--- | :--- | :--- |
| `104a.mfdb.bejson` | `104a` | N/A (Manifest) | `Ref_Integrity: "true"` header (string) | Registry Only | Cached by `mtime_ns` |
| `data/agent_profile.bejson` | `105` | `row[0]` | None (Root Identity Table) | Slot 7 (`cognitive_longterm`) | `stable` |
| `data/episodic_memory.bejson` | `105` | `row[0]` | `agent_id_fk -> AgentProfile (cascade)` | Slot 7 (`cognitive_longterm`) | `stable` |
| `data/semantic_memory.bejson` | `105` | `row[0]` | `agent_id_fk -> AgentProfile (null)` | Slot 7 (`cognitive_longterm`) | `stable` |
| `data/working_memory.bejson` | `105` | `row[0]` | `agent_id_fk -> AgentProfile (cascade)` | Slot 8 (`cognitive_working`) | `turn` |
| `data/signal_dispatch.bejson` | `105` | `row[0]` | `sender_id_fk -> AgentProfile (restrict)`, `receiver_id_fk -> AgentProfile (null)` | Slot 8 (`cognitive_working`) | `turn` |
| `data/task_queue.bejson` | `105` | `row[0]` | `signal_id_fk -> SignalDispatch (null)`, `assigned_to_fk -> AgentProfile (null)` | Slot 8 (`cognitive_working`) | `turn` |
| `data/state_snapshot.bejson` | `105` | `row[0]` | `agent_id_fk -> AgentProfile (cascade)` | Out-of-Band (Rebirth / Recovery) | Event-Driven |
| `data/feedback_loop.bejson` | `105` | `row[0]` | `memory_id_fk -> EpisodicMemory (cascade)`, `evaluator_id_fk -> AgentProfile (null)` | Slot 7 (Weight Modulator) | `stable` |
| `data/connection_graph.bejson` | `105` | `row[0]` | Polymorphic UUID endpoints (`source_node`, `target_node`) | Slot 7 (1-Hop Graph Expander) | `stable` |
| `data/audit_log.bejson` | `105` | `row[0]` | `agent_id_fk -> AgentProfile (restrict)` | Out-of-Band (Never Injected) | Append-Only + Distill |

---

## 2. `Lib_PY/AI_Core` & `Lib_PY/Core` Runtime Alignment Audit

### 2.1 Why the Root Manifest Remains `104a.mfdb.bejson`

A critical ground-truth rule verified directly in `Lib_PY/Core/lib_bejson_Core_mfdb_core.py` (lines 1037–1051) and `lib_bejson_Core_mfdb_validator.py` (line 453) governs the manifest layer:

- `MFDB_MANIFEST_FILENAME` is strictly `"104a.mfdb.bejson"` with `"Format_Version": "104a"`.
- `mfdb_core_enable_ref_integrity()` stamps `"Ref_Integrity": "true"` (exact string `"true"`, checked via `doc.get("Ref_Integrity") == "true"` at line 1114) as a custom header on `104a.mfdb.bejson`.
- Individual entity files carry `"Format_Version": "105"`, `"Parent_Hierarchy": "../104a.mfdb.bejson"`, `field_uuid` on every field dict, and `record_uuid` at `row[0]`.
- Because `104a.mfdb.bejson` stays `104a`, **never** pass `104a.mfdb.bejson` to `core_bridge.core_rows_as_dicts()` (which assumes Format 105 `+1` offset). Instead, let `lib_bejson_Core_mfdb_core.py` manage the manifest while `core_rows_as_dicts()` or `mfdb_core` reads the Format 105 entity tables.

### 2.2 Exact `AIDispatcher` Pipeline Execution Order (`lib_bejson_AI_Core_dispatcher.py` v2.1.0)

Every request dispatched through `AIDispatcher.dispatch()` executes these 14 deterministic stages:

| Stage | Component | Persistent Gate (`ai_global_config.105a.bejson`) | Cognitive 105 Role |
| :---: | :--- | :--- | :--- |
| 1 | `AIPreprocessor.process()` | Always on | Normalizes request payload |
| 2 | `ParserRegistry.execute_pre_parsers()` | `global_pre_parser_enabled` | **`ContextBubblePreParser` runs here** (compiles Slots 1–8 including Slots 7–8 cognitive builders) |
| 3 | `ExtensionParserRegistry.execute_extension_pre_parsers()` | `extension_parser_enabled` | Optional programmatic host hooks |
| 4 | `PluginRegistry.run_stage("pre", ...)` | `plugins_enabled` | `pre_cognitive_hydrate` (priority 20): agent status `Active`, expired `WorkingMemory` prune, `AuditLog` `READ` |
| 5 | `ToolingRegistry.get_active_system()` | `tooling_enabled` + `tool_loop_enabled=True` | Injects flat `/v1beta/interactions` cognitive tools (`tool_cognitive_ops`) |
| 6 | `AITranslator.to_provider_payload()` | Always on | Builds `/v1beta/interactions` wire JSON |
| 7 | `BaseAIClient.execute_call()` + `JITKeyHandler` | Key rotation / `3.8->3.6` 503 failover | Executes LLM call |
| 8 | Multi-Turn Tool Loop (`max_tool_roundtrips`) | `tooling_enabled` | Executes `cognitive_*` tool calls via `mfdb_core_*_105()` |
| 9 | `ParserRegistry.execute_post_parsers()` | `global_post_parser_enabled` | Core post-parsers |
| 10 | `ExtensionParserRegistry.execute_extension_post_parsers()` | `extension_parser_enabled` | Optional programmatic host hooks |
| 11 | `PluginRegistry.run_stage("post", ...)` | `plugins_enabled` | `post_think_stripper` (priority 50) -> **`post_cognitive_commit` (priority 60)** |
| 12 | `AIPostprocessor.process()` | Always on | Sanitizes & validates output |
| 13 | `RendererRegistry.execute_renderers()` | `renderer_enabled` | Profile / plain-text rendering |
| 14 | `PluginRegistry.run_stage("render", ...)` | `plugins_enabled` | Render plugins |

**Pipeline Ordering Rule (Confirmed):** Because Stage 2 (`ContextBubblePreParser`) runs **before** Stage 4 (`PluginRegistry.run_stage("pre")`), Slots 7 and 8 inside Context Bubble MUST remain self-gated—reading `ctx.config_dir / "cognitive_core_gate.105a.bejson"` directly (identical to `build_policy()` reading `gemini_md_gate.105a.bejson` in `bubble_allotments.py`).

### 2.3 Context Bubble Engine Invariants (`lib_bejson_AI_Core_context_bubble.py` v3.0.0)

- **Hard Ceiling:** `BUBBLE_MAX_ALLOTMENTS = 8`. Built-in `register_builtin_allotments()` occupies 6 slots (`persistent_policy`, `profile`, `attachments`, `context`, `url_context`, `chat_history`), leaving **exactly 2 slots** for cognitive extensions.
- **Spill-Up Allocator (`ai_bubble_allocate()`):** Unused baseline characters from disabled or empty allotments spill evenly across over-budget allotments in `(rank, name)` order. Placing cognitive slots at Rank 7 and Rank 8 guarantees they can **never** starve `persistent_policy`, `profile`, `attachments`, `context`, `url_context`, or `chat_history`.
- **Two-Level Chunked-104a Verification:** `REFRESH_STABLE` allotments trigger full bubble rebuilds on SHA-256 change (resetting `turns_since_rebuild`, default interval `7`). `REFRESH_TURN` allotments re-chunk only their own `bubble/allotments/<rank:02d>_<name>.104a.bejson` file and update `Context_Bubble.104a.bejson` without destroying stable chunks.
- **Self-Healing Fallback:** Any `File_Hash` mismatch raises `BubbleIntegrityError`, triggering one clean rebuild before degrading to `_degraded()` (unchunked live render) and finally `ai_bubble_minimal()` (policy only).

---

## 3. Solving the Format 105 UUID-vs-Prompt Boundary (`UUIDAliasIndex`)

This is the single most important new architectural insight of the 105 reassessment.

In `lib_bejson_Core_mfdb_validator.py` (lines 405–431) and `lib_bejson_Core_mfdb_core.py` (line 1154), Phase 6 `Ref_Integrity` validates every `fk_target_entity` column against **`target_doc`'s `record_uuid` at `row[0]`**—NOT against the human-readable business key (`agent_id`, `memory_id`, `signal_id`, `concept_id`).

### 3.1 Why Raw UUIDs Must Never Enter the Context Bubble or Tool Arguments

1. **Token Waste:** A single UUIDv4 (`343e9594-de72-48b5-93dd-d91537d0c987`) consumes 36 characters (~9–12 tokens). Rendering 15–20 cognitive records with raw UUIDs for `agent_id_fk`, `sender_id_fk`, `receiver_id_fk`, `source_node`, and `target_node` wastes 350–500 tokens per turn on opaque hex noise.
2. **LLM Hallucination Risk:** Models routinely transpose hex characters in 36-character UUIDs when invoking tools (`cognitive_dispatch_signal`, `cognitive_record_feedback`). Passing a mangled UUID to `mfdb_core_add_entity_record_105()` immediately triggers `E_MFDB_FK_UNRESOLVED`.
3. **Human Readability & Debugging:** Operators inspecting `ai_bubble_preview()` expect `AGT-001`, `AGT-002`, `EP-1002`, `SEM-501`, and `SIG-0001`—not opaque UUIDs.

### 3.2 The `UUIDAliasIndex` Bidirectional Resolution Layer

`CognitiveMFDB105Adapter` maintains a lightweight, per-turn (or `mtime`-cached) bidirectional map between each entity's `record_uuid` (`row[0]`) and its human-readable primary key (`manifest.primary_key`):

| Entity | Business Key Field | Storage Form (Format 105 Disk) | Prompt / Tool Form (Context Bubble & LLM) |
| :--- | :--- | :--- | :--- |
| `AgentProfile` | `agent_id` | `record_uuid` (e.g., `343e9594-...`) | `"AGT-001"`, `"AGT-002"` |
| `EpisodicMemory` | `memory_id` | `record_uuid` | `"EP-1001"`, `"EP-1002"` |
| `SemanticMemory` | `concept_id` | `record_uuid` | `"SEM-501"`, `"SEM-502"` |
| `WorkingMemory` | `session_id` | `record_uuid` | `"SESS-999"` |
| `SignalDispatch` | `signal_id` | `record_uuid` | `"SIG-0001"`, `"SIG-0002"` |
| `TaskQueue` | `task_id` | `record_uuid` | `"TSK-801"`, `"TSK-802"` |
| `StateSnapshot` | `snapshot_id` | `record_uuid` | `"SNAP-001"` |
| `FeedbackLoop` | `feedback_id` | `record_uuid` | `"FB-901"` |
| `ConnectionGraph` | `edge_id` | `source_node`/`target_node` = `record_uuid` | Resolved to `"AGT-001"`, `"SEM-501"`, etc. |
| `AuditLog` | `log_id` | `record_uuid` | Never rendered in prompt (`"LOG-001"`) |

**Resolution Flow:**
- **Inbound (Disk -> Context Bubble):** `adapter.alias_of(uuid_str)` translates every `*_fk` and `ConnectionGraph` endpoint into its compact human-readable alias (`AGT-001`, `SEM-502`, `SIG-0001`). If a nullable FK is `None` (e.g., `TSK-802.signal_id_fk`), it renders cleanly as `direct`.
- **Outbound (LLM / Post-Commit -> Disk):** `adapter.uuid_of(entity_name, alias_or_uuid)` accepts **either** a human-readable alias (`"AGT-002"`) or a raw `record_uuid`, resolves it to the exact `record_uuid`, and passes it to `mfdb_core_add_entity_record_105()` where Phase 6 `Ref_Integrity` validates existence atomically before writing!

---

## 4. Triple-Layer Config-Gated Extension Architecture (105-Native)

Because all 10 entities are now native Format 105, the config gate drops `mfdb_era_mode` completely and adds two 105-specific safety controls (`strict_fk_writes` and `debug_drift_check`).

### 4.1 Layer 1 — Global Gateway Gates (`Lib_PY/AI_Core/config/ai_global_config.105a.bejson`)

Managed by `AIGlobalConfigManager` without touching `DEFAULT_SETTINGS_INITIAL_VALUES`:

| Key in `ai_global_config.105a.bejson` | Required State | Scope |
| :--- | :---: | :--- |
| `cognitive_core_enabled` | `true` (default `false`) | Coarse O(1) master kill-switch for all cognitive builders & plugins |
| `global_pre_parser_enabled` | `true` | Runs `ContextBubblePreParser` (Stage 2) |
| `plugins_enabled` | `true` | Runs `pre_cognitive_hydrate` (Stage 4) and `post_cognitive_commit` (Stage 11) |
| `tooling_enabled` | `true` (optional) | Enables `tool_cognitive_ops` in `InteractionsToolingSystem` (Stage 5 & 8) |

### 4.2 Layer 2 — Dedicated Cognitive Gate (`config/cognitive_core_gate.105a.bejson`)

Pure primitive-only BEJSON 105a (100% POL-002 compliant), mirroring `gemini_md_gate.105a.bejson`:

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "Schema_Name": "CognitiveCoreGateConfig",
  "Schema_Version": "2.0.0",
  "Records_Type": ["CognitiveCoreGate"],
  "Fields": [
    { "name": "setting_name", "type": "string", "field_uuid": "a1050001-0000-4000-8000-000000000001" },
    { "name": "setting_value", "type": "string", "field_uuid": "a1050001-0000-4000-8000-000000000002" },
    { "name": "value_type", "type": "string", "field_uuid": "a1050001-0000-4000-8000-000000000003" }
  ],
  "Values": [
    ["c1050001-0000-4000-8000-000000000001", "enabled", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000002", "manifest_path", "data/cognitive/104a.mfdb.bejson", "str"],
    ["c1050001-0000-4000-8000-000000000003", "active_agent_id", "AGT-001", "str"],
    ["c1050001-0000-4000-8000-000000000004", "strict_fk_writes", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000005", "debug_drift_check", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000006", "read_agent_profile", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000007", "read_episodic_memory", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000008", "write_episodic_memory", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000009", "episodic_top_k", "8", "int"],
    ["c1050001-0000-4000-8000-000000000010", "episodic_min_importance", "0.50", "float"],
    ["c1050001-0000-4000-8000-000000000011", "read_semantic_memory", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000012", "write_semantic_memory", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000013", "semantic_min_confidence", "0.75", "float"],
    ["c1050001-0000-4000-8000-000000000014", "read_working_memory", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000015", "write_working_memory", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000016", "enforce_working_ttl", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000017", "read_signal_dispatch", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000018", "write_signal_dispatch", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000019", "read_task_queue", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000020", "write_task_queue", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000021", "task_queue_max_items", "10", "int"],
    ["c1050001-0000-4000-8000-000000000022", "enable_state_snapshot", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000023", "snapshot_on_rebuild", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000024", "read_feedback_loop", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000025", "write_feedback_loop", "false", "bool"],
    ["c1050001-0000-4000-8000-000000000026", "read_connection_graph", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000027", "graph_max_hops", "1", "int"],
    ["c1050001-0000-4000-8000-000000000028", "graph_min_weight", "0.40", "float"],
    ["c1050001-0000-4000-8000-000000000029", "write_audit_log", "true", "bool"],
    ["c1050001-0000-4000-8000-000000000030", "audit_log_max_rows", "5000", "int"],
    ["c1050001-0000-4000-8000-000000000031", "max_longterm_chars", "12000", "int"],
    ["c1050001-0000-4000-8000-000000000032", "max_working_chars", "8000", "int"]
  ]
}
```

### 4.3 Layer 3 — Context Bubble & SHA-256 Plugin Manifest Gates

- **`config/context_bubble.105a.bejson`:** Runtime toggle and percentage control for `cognitive_longterm` and `cognitive_working` via `ai_bubble_config_update()`.
- **`Lib_PY/AI_Extensions/<plugin>/extension.105a.bejson`:** Per-plugin `enabled_default` (`false` for write plugins), `priority`, and `module_sha256` verified by `PluginRegistry._load_one()`.

### 4.4 Zero-Overhead Short-Circuit Matrix

| Gate State | Behavior | Disk I/O | Token Budget Impact |
| :--- | :--- | :--- | :--- |
| `ai_global_config` `cognitive_core_enabled == false` | Builders return `""`; plugins no-op | Zero MFDB reads/writes | 100% of Slots 7–8 `pct` spills to Slots 1–6 |
| `cognitive_core_gate.105a.bejson` `enabled == false` | Builders return `""`; plugins no-op | Single read of gate file | 100% of Slots 7–8 `pct` spills to Slots 1–6 |
| `context_bubble.105a.bejson` slot `enabled == false` | `_select_active()` drops slot before `_run_builders()` | Zero reads for that slot | Excluded slot `pct` redistributed by `_effective_pcts()` |
| Per-entity `read_<entity> == false` | Entity section skipped | That entity `.bejson` never opened | Remaining entities in slot share full grant |
| Per-entity `write_<entity> == false` | Writeback & tools refuse mutation cleanly | Zero `ResilientPIDLock` acquisitions | None |

---

## 5. Context Bubble Integration Blueprint (8-Slot Compliant)

### 5.1 Two-Slot Composite Topology (Slots 7 & 8)

With 6 built-in allotments already registered by `register_builtin_allotments()`, the 8 prompt-relevant Format 105 entities partition cleanly by volatility into the **2 remaining slots** under `BUBBLE_MAX_ALLOTMENTS = 8`:

| Slot | Allotment Name | Rank | Raw `pct` | `refresh` | `keep` | `group` | Composed Format 105 Entities |
| :---: | :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| **7** | `cognitive_longterm` | `7` | `12.0` | `stable` | `start` | `cognitive` | `AgentProfile`, `SemanticMemory`, `ConnectionGraph` (1-hop), `EpisodicMemory` (weighted by `FeedbackLoop`) |
| **8** | `cognitive_working` | `8` | `8.0` | `turn` | `end` | `cognitive` | `WorkingMemory`, `TaskQueue`, `SignalDispatch` (active inbox) |
| *None* | *Out-of-Band* | — | `0.0` | Event | — | — | `StateSnapshot` (checkpoint/rebirth only), `AuditLog` (write-only side-channel) |

### 5.2 Budget & Spill-Up Walkthrough (`16,000` Tokens, `4` Chars/Token)

With `Normalize_Baselines = True`, adding `12.0%` + `8.0%` to the 100% built-in total (`120.0%` raw) scales smoothly to `100.0%` (`63,962` usable chars after `[CONTEXT BUBBLE]` wrapper):

| Rank | Allotment | Raw `pct` | Normalized Share | Baseline Tokens | When Cognitive Disabled | When `attachments` & `url_context` Are Empty |
| :---: | :--- | :---: | :---: | :---: | :--- | :--- |
| 1 | `persistent_policy` | 15.0% | 12.50% | 1,998 | 2,398 (15.0%) | Guaranteed baseline + Rank-1 spill priority |
| 2 | `profile` | 20.0% | 16.67% | 2,665 | 3,198 (20.0%) | Guaranteed baseline + Rank-2 spill priority |
| 3 | `attachments` | 25.0% | 20.83% | 3,331 | 3,997 (25.0%) | Empty -> **donates 3,331 tokens to spill pool** |
| 4 | `context` | 20.0% | 16.67% | 2,665 | 3,198 (20.0%) | Guaranteed baseline + Rank-4 spill priority |
| 5 | `url_context` | 10.0% | 8.33% | 1,332 | 1,599 (10.0%) | Empty -> **donates 1,332 tokens to spill pool** |
| 6 | `chat_history` | 10.0% | 8.33% | 1,332 | 1,599 (10.0%) | Draws from 4,663-token spill pool first |
| 7 | `cognitive_longterm` | 12.0% | 10.00% | 1,599 | **0 (excluded)** | Draws remaining spill pool (Rank 7) up to demand |
| 8 | `cognitive_working` | 8.0% | 6.67% | 1,066 | **0 (excluded)** | Draws remaining spill pool (Rank 8) up to demand |

### 5.3 Composite Builders Implementation (`lib_bejson_AI_Extensions_cognitive_allotments.py`)

```python
from __future__ import annotations

from typing import Dict, List

from lib_bejson_AI_Core_context_bubble import (
    BubbleContext,
    KEEP_END,
    KEEP_START,
    REFRESH_STABLE,
    REFRESH_TURN,
    ai_bubble_register_allotment,
)
from lib_bejson_AI_Extensions_cognitive_adapter import (
    CognitiveMFDB105Adapter,
    load_cognitive_gate,
)

COGNITIVE_DIRECTIVES: Dict[str, str] = {
    "cognitive_longterm": (
        "COGNITIVE LONG-TERM MEMORY -- verified agent identity, high-confidence semantic facts, "
        "graph-linked context, and feedback-weighted episodic recalls. Use as authoritative state."
    ),
    "cognitive_working": (
        "COGNITIVE WORKING STATE -- active session tags, ephemeral state, priority tasks, and "
        "unread inter-agent signals for this turn. Prioritize PENDING/IN_PROGRESS items by rank."
    ),
}


def build_cognitive_longterm(ctx: BubbleContext) -> str:
    gate = load_cognitive_gate(ctx.config_dir)
    if not gate["enabled"]:
        return ""
    adapter = CognitiveMFDB105Adapter.from_gate(gate, base_dir=ctx.context_dir)
    if adapter is None:
        return ""
    agent_alias = str(ctx.extras.get("agent_id") or gate["active_agent_id"]).strip()
    agent_uuid = adapter.uuid_of("AgentProfile", agent_alias)
    if not agent_uuid:
        return ""

    sections: List[str] = []
    if gate["read_agent_profile"]:
        block = adapter.render_agent_profile(agent_uuid)
        if block:
            sections.append(block)
    if gate["read_semantic_memory"]:
        active_tags = adapter.get_active_context_tags(agent_uuid) if gate["read_working_memory"] else []
        block, seed_concept_uuids = adapter.render_semantic_memory(
            agent_uuid=agent_uuid,
            min_confidence=gate["semantic_min_confidence"],
            context_tags=active_tags,
        )
        if block:
            sections.append(block)
        if gate["read_connection_graph"]:
            graph_block = adapter.render_connection_graph(
                seed_uuids=[agent_uuid, *seed_concept_uuids],
                max_hops=gate["graph_max_hops"],
                min_weight=gate["graph_min_weight"],
            )
            if graph_block:
                sections.append(graph_block)
    if gate["read_episodic_memory"]:
        fb_map = adapter.load_feedback_multipliers() if gate["read_feedback_loop"] else {}
        ep_block = adapter.render_episodic_memory(
            agent_uuid=agent_uuid,
            query_text=ctx.user_msg,
            query_vector=ctx.extras.get("query_embedding"),
            top_k=gate["episodic_top_k"],
            min_importance=gate["episodic_min_importance"],
            feedback_multipliers=fb_map,
        )
        if ep_block:
            sections.append(ep_block)
    return "\n\n".join(sections).strip()[: gate["max_longterm_chars"]]


def build_cognitive_working(ctx: BubbleContext) -> str:
    gate = load_cognitive_gate(ctx.config_dir)
    if not gate["enabled"]:
        return ""
    adapter = CognitiveMFDB105Adapter.from_gate(gate, base_dir=ctx.context_dir)
    if adapter is None:
        return ""
    agent_alias = str(ctx.extras.get("agent_id") or gate["active_agent_id"]).strip()
    agent_uuid = adapter.uuid_of("AgentProfile", agent_alias)
    if not agent_uuid:
        return ""
    session_alias = str(ctx.extras.get("session_id") or "").strip()

    sections: List[str] = []
    if gate["read_working_memory"]:
        wm_block = adapter.render_working_memory(
            agent_uuid=agent_uuid,
            session_id=session_alias,
            enforce_ttl=gate["enforce_working_ttl"],
        )
        if wm_block:
            sections.append(wm_block)
    if gate["read_task_queue"]:
        tq_block = adapter.render_task_queue(
            agent_uuid=agent_uuid,
            max_items=gate["task_queue_max_items"],
        )
        if tq_block:
            sections.append(tq_block)
    if gate["read_signal_dispatch"]:
        sig_block = adapter.render_signal_inbox(agent_uuid=agent_uuid)
        if sig_block:
            sections.append(sig_block)
    return "\n\n".join(sections).strip()[: gate["max_working_chars"]]


def register_cognitive_allotments() -> List[str]:
    registered: List[str] = []
    if ai_bubble_register_allotment(
        "cognitive_longterm",
        build_cognitive_longterm,
        label="Cognitive Long-Term Memory",
        rank=7,
        pct=12.0,
        enabled=True,
        refresh=REFRESH_STABLE,
        keep=KEEP_START,
        directive=COGNITIVE_DIRECTIVES["cognitive_longterm"],
        group="cognitive",
    ):
        registered.append("cognitive_longterm")
    if ai_bubble_register_allotment(
        "cognitive_working",
        build_cognitive_working,
        label="Cognitive Working State",
        rank=8,
        pct=8.0,
        enabled=True,
        refresh=REFRESH_TURN,
        keep=KEEP_END,
        directive=COGNITIVE_DIRECTIVES["cognitive_working"],
        group="cognitive",
    ):
        registered.append("cognitive_working")
    return registered
```

---

## 6. Format 105 Entity-by-Entity Integration Specification (All 11 Files)

Every entity below operates natively on Format 105 (`record_uuid` at `row[0]`, `field_uuid` on every field, and `mfdb_core_add/update/delete_entity_record_105()` for writes). All foreign-key lookups and cascade rules are enforced live by `lib_bejson_Core_mfdb_core.py` (v3.1.0) whenever `104a.mfdb.bejson` carries `"Ref_Integrity": "true"`.

### 6.1 `104a.mfdb.bejson` — Root Manifest (`Ref_Integrity: "true"` + Federation)

- **Format & Header Contract:** Remains `Format_Version: "104a"` with `"Network_Role": "Master"`, `"Ref_Integrity": "true"` (string), and `"Schema_Version": "2.0.0"`.
- **Automatic Maintenance:** `mfdb_core_add_entity_record_105()` and `mfdb_core_delete_entity_record_105()` update `record_count` in `104a.mfdb.bejson` atomically under `ResilientPIDLock`—eliminating manual manifest count syncing.
- **Optional Drift Telemetry (`debug_drift_check == true`):** When enabled in `cognitive_core_gate.105a.bejson`, startup invokes `mfdb_core_detect_schema_drift()` against the `Debug_Mode` snapshot to catch unauthorized column additions/removals before any agent turn runs.
- **Master/Slave Federation:** `AGT-001` (`Master`) pushes updated `SemanticMemory` and `TaskQueue` snapshots to worker `Slave` nodes via `mfdb_federation_push_config()`, while workers distill `AuditLog` overflow back via `mfdb_federation_distill_logs()`.

### 6.2 `data/agent_profile.bejson` — Root Identity Table (`Format 105`)

- **Fields:** `record_uuid` (`row[0]`), `agent_id` (`AGT-001`), `name`, `role`, `status`, `created_at`.
- **FK Role:** Target of 9 foreign keys across the cluster (`EpisodicMemory`, `SemanticMemory`, `WorkingMemory`, `SignalDispatch` sender/receiver, `TaskQueue`, `StateSnapshot`, `FeedbackLoop`, `AuditLog`). Because `AuditLog.agent_id_fk` and `SignalDispatch.sender_id_fk` declare `fk_on_delete: "restrict"`, `mfdb_core_delete_entity_record_105()` automatically blocks accidental deletion of any agent that has audit trails or sent signals (`E_MFDB_FK_RESTRICT_VIOLATION`).
- **Context Bubble (`Slot 7: cognitive_longterm`):** Rendered first under `KEEP_START` with human-readable aliases (`AGT-001`, `AGT-002`)—never raw `record_uuid`s—while `AI_Extensions` Profile 2.0 (`profile_compiler.py`) continues owning Slot 2 (`profile`) behavioral instructions.
- **Cell-Level Status Toggle:** `pre_cognitive_hydrate` flips `status` to `"Active"` via `mfdb_core_update_entity_record_105(manifest, "AgentProfile", agent_uuid, "status", "Active")` without rewriting unrelated fields.

### 6.3 `data/episodic_memory.bejson` — Vector/Feedback-Weighted Recall (`Format 105`)

- **FK Constraint:** `agent_id_fk -> AgentProfile` (`fk_on_delete: "cascade"`).
- **Context Bubble (`Slot 7: cognitive_longterm`):**
  1. Filter rows where `row["agent_id_fk"] == agent_uuid` and `importance_score >= episodic_min_importance`.
  2. Score each row using pure stdlib cosine similarity (falling back to Jaccard lexical overlap when `query_embedding` is absent), importance, recency, and `FeedbackLoop` multiplier keyed by `row["record_uuid"]`:
     $$\text{score}(e) = \Big(0.45 \cdot e.\text{importance\_score} + 0.40 \cdot \max(0, \cos(\vec{q}, e.\text{embedding\_vector})) + 0.15 \cdot \text{recency}(e.\text{timestamp})\Big) \times M_{\text{fb}}(e.\text{record\_uuid})$$
  3. Render top `episodic_top_k` rows as compact text lines—**strictly stripping `embedding_vector`** so float arrays never consume prompt tokens.
- **Post-Turn Commit & Rebirth:** `post_cognitive_commit` writes `<cognitive_episode>` blocks via `mfdb_core_add_entity_record_105()` (passing `agent_uuid`). When `ai_bubble_compress_history()` generates `amnesia_recap.txt` prior to `ai_bubble_rebirth()`, the recap is persisted as a high-importance (`0.90`) episode.

### 6.4 `data/semantic_memory.bejson` — Confidence-Gated Knowledge (`Format 105`)

- **FK Constraint:** `agent_id_fk -> AgentProfile` (`fk_on_delete: "null"`). Shared facts survive agent retirement cleanly by nulling `agent_id_fk`.
- **Context Bubble (`Slot 7: cognitive_longterm`):** Filters rows where `agent_id_fk in (agent_uuid, None)` and `confidence >= semantic_min_confidence` (default `0.75`), boosts rows matching `WorkingMemory.active_context_tags`, and serializes `concept_value` compactly via `json.dumps(..., separators=(",", ":"))`.
- **In-Place UUID Upsert:** When updating an existing `(agent_uuid, concept_key)`, `CognitiveMFDB105Adapter` updates `concept_value`, `confidence`, and `last_updated` via `mfdb_core_update_entity_record_105()` on the existing `record_uuid`. Because `cognitive_longterm` is `REFRESH_STABLE`, any semantic change automatically triggers a SHA-256 diff and clean bubble rebuild on the next turn.

### 6.5 `data/working_memory.bejson` — TTL Buffer & `InteractionsSessionCoordinator` Binding (`Format 105`)

- **FK Constraint:** `agent_id_fk -> AgentProfile` (`fk_on_delete: "cascade"`).
- **Context Bubble (`Slot 8: cognitive_working`, `REFRESH_TURN`):**
  - Matches `agent_id_fk == agent_uuid` (and optional `session_id` alias).
  - Enforces UTC ISO-8601 `expires_at` (`enforce_working_ttl == true`), excluding expired rows before rendering.
  - Shares `active_context_tags` with `build_cognitive_longterm()` for semantic relevance boosting.
- **Persistent Session Chaining:** Stores `interaction_id`, `effective_model`, and `turn_count` inside `ephemeral_state`, allowing `InteractionsSessionCoordinator` (`lib_bejson_AI_Core_interactions_session.py`) to resume Gemini Interactions API `/v1beta/interactions` chains across process restarts while still dropping `previous_interaction_id` whenever `_effective_model` changes (e.g., `gemini-3.8-flash -> gemini-3.6-flash` failover).

### 6.6 `data/signal_dispatch.bejson` — Inter-Agent Inbox/Outbox (`Format 105`)

- **FK Constraints:** `sender_id_fk -> AgentProfile` (`restrict`), `receiver_id_fk -> AgentProfile` (`null`).
- **Context Bubble (`Slot 8: cognitive_working`, `REFRESH_TURN`):**
  - Filters `receiver_id_fk == agent_uuid` and `status in ("PENDING", "DELIVERED")`.
  - Translates `sender_id_fk` through `UUIDAliasIndex.alias_of()` (e.g., `from AGT-001`).
  - Runs payload through `_clean_text()` and strips `<cognitive_*>` / `<file_modification>` tags to neutralize cross-agent prompt injection.
- **Atomic Status Transitions:** `PENDING -> DELIVERED -> PROCESSED` transitions use `mfdb_core_update_entity_record_105(manifest, "SignalDispatch", sig_uuid, "status", "PROCESSED")`.

### 6.7 `data/task_queue.bejson` — Priority Queue & Nullable `signal_id_fk` (`Format 105`)

- **FK Constraints:** `signal_id_fk -> SignalDispatch` (`null`), `assigned_to_fk -> AgentProfile` (`null`).
- **Nullable FK Verification:** `lib_bejson_Core_mfdb_core.py` (line 1143) explicitly permits `None` for nullable FKs, so direct tasks like `TSK-802` (`signal_id_fk: null`) pass `strict_fk=True` cleanly and render as `src=direct`.
- **Context Bubble (`Slot 8: cognitive_working`, `REFRESH_TURN`):** Filters `assigned_to_fk == agent_uuid` and `completion_status in ("PENDING", "IN_PROGRESS", "BLOCKED")`, sorts by `(priority ASC, task_id ASC)`, and caps at `task_queue_max_items`.

### 6.8 `data/state_snapshot.bejson` — Event-Driven Checkpointing (`Format 105`)

- **FK Constraint:** `agent_id_fk -> AgentProfile` (`cascade`).
- **Context Bubble:** **Out-of-Band (Never injected during normal turns).**
- **Triggers (`enable_state_snapshot == true`):** Appends a Format 105 snapshot row via `mfdb_core_add_entity_record_105()` on `SYSTEM_STARTUP`, `BUBBLE_REBUILD` (`_context_bubble["rebuilt"] == True`), `INTEGRITY_RECOVERY` (`reason == "integrity"`), and `AMNESIA_REBIRTH` (alongside `ai_bubble_rebirth()`).

### 6.9 `data/feedback_loop.bejson` — UUID-Keyed Retrieval Weighting (`Format 105`)

- **FK Constraints:** `memory_id_fk -> EpisodicMemory` (`cascade`), `evaluator_id_fk -> AgentProfile` (`null`).
- **Context Bubble (`Slot 7: cognitive_longterm`):** Aggregates `outcome_score` directly by `memory_id_fk` (`record_uuid` of the target episode) into a bounded multiplier $M_{\text{fb}} = 0.5 + \overline{\text{outcome\_score}} \in [0.5, 1.5]$. Because `memory_id_fk` uses `cascade`, deleting an episode automatically cleans up its feedback rows with zero dangling weights.

### 6.10 `data/connection_graph.bejson` — Polymorphic UUID Graph Expansion (`Format 105`)

- **Schema Note:** `source_node` and `target_node` store canonical target `record_uuid`s across both `AgentProfile` (`AGT-001 -> AGT-002`) and `SemanticMemory` (`SEM-501 -> SEM-502`). Because endpoints are polymorphic, they omit a single `fk_target_entity` and resolve through `UUIDAliasIndex`.
- **Context Bubble (`Slot 7: cognitive_longterm`):** Seeds 1-hop BFS from `[agent_uuid, *included_semantic_uuids]` filtered by `weight >= graph_min_weight` (default `0.40`), pulls linked `SemanticMemory` nodes into context, and renders compact alias edges (`AGT-001 --[SUPERVISES (1.00)]--> AGT-002`).

### 6.11 `data/audit_log.bejson` — Side-Channel Security Tracing (`Format 105`)

- **FK Constraint:** `agent_id_fk -> AgentProfile` (`restrict` — guarantees audit trails can never be silently orphaned).
- **Context Bubble:** **Strictly Forbidden.** Appended out-of-band by `pre_cognitive_hydrate` / `post_cognitive_commit` / `tool_cognitive_ops` with `redact_provider_error_text()` scrubbing any `AIza...` tokens, and rotated via `mfdb_federation_distill_logs()` at `audit_log_max_rows`.

---

## 7. Modular `AI_Extensions` Plugin Suite & Tooling System Design

All extension code lives cleanly under `Lib_PY/AI_Extensions/` (0 edits to `Lib_PY/AI_Core`, 0 violations in `validate_family(Path("Lib_PY/AI_Extensions"), "AI_Extensions")`):

```text
Lib_PY/AI_Extensions/
├── cognitive_core_adapter/
│   ├── lib_bejson_AI_Extensions_cognitive_adapter.py     # 105-native adapter + UUIDAliasIndex + gate loader
│   └── lib_bejson_AI_Extensions_cognitive_allotments.py  # Slots 7 & 8 Context Bubble builders
├── pre_cognitive_hydrate/
│   ├── extension.105a.bejson                             # stage="pre", priority=20, SHA-256 pinned
│   └── lib_bejson_AI_Extensions_pre_cognitive_hydrate.py # Agent Active flip, TTL prune, AuditLog READ
├── post_cognitive_commit/
│   ├── extension.105a.bejson                             # stage="post", priority=60, SHA-256 pinned
│   └── lib_bejson_AI_Extensions_post_cognitive_commit.py # XML -> mfdb_core_*_105 writes, snapshots, AuditLog
└── tool_cognitive_ops/
    └── lib_bejson_AI_Extensions_cognitive_tools.py       # InteractionsToolingSystem flat /v1beta/interactions tools
```

### 7.1 Priority Ordering & SHA-256 Pinning

- `pre_cognitive_hydrate` runs at `stage="pre"`, `priority=20` (after `ContextBubblePreParser` in Stage 2, handling agent status & audit logging).
- `post_cognitive_commit` runs at `stage="post"`, `priority=60` — **strictly after** `post_think_stripper` (`priority=50`) so `<think>` scratchpad tags are stripped before scanning for `<cognitive_*>` XML directives, and ships with `enabled_default: false`.
- Both manifests are SHA-256 pinned using `lib_bejson_AI_Extensions_manifest_tool.py` (`ERR_AI_PLUGIN_LOAD_FAILED = 241` on any tamper).

### 7.2 Flat `/v1beta/interactions` Cognitive Tools (`tool_cognitive_ops`)

When `tooling_enabled == true` and `tool_loop_enabled == true`, `InteractionsToolingSystem` exposes five flat function tools (stripped of `additionalProperties`, `$schema`, `$id`, and `examples` via `strip_unsupported_schema_keys()`). Every tool accepts **human-readable aliases** from the model and resolves them through `UUIDAliasIndex` before calling `mfdb_core_*_105()`:

| Tool Name | Gate Required | Model Input (Alias-Based) | 105 Engine Write Call |
| :--- | :--- | :--- | :--- |
| `cognitive_recall_memory` | `read_episodic_memory` / `read_semantic_memory` | `query`, `agent_id`, `top_k` | Read-only via `core_rows_as_dicts()` |
| `cognitive_store_fact` | `write_semantic_memory` | `agent_id`, `concept_key`, `concept_value`, `confidence` | `mfdb_core_add/update_entity_record_105("SemanticMemory", ...)` |
| `cognitive_dispatch_signal` | `write_signal_dispatch` | `from_agent_id`, `to_agent_id`, `signal_type`, `payload` | `mfdb_core_add_entity_record_105("SignalDispatch", ...)` |
| `cognitive_update_task` | `write_task_queue` | `task_id`, `completion_status` (or new task fields + optional `signal_id`) | `mfdb_core_update/add_entity_record_105("TaskQueue", ...)` |
| `cognitive_record_feedback` | `write_feedback_loop` | `memory_id`, `evaluator_id`, `outcome_score`, `notes` | `mfdb_core_add_entity_record_105("FeedbackLoop", ...)` |

### 7.3 Turn-2+ Chained Session Coordination (`InteractionsSessionCoordinator`)

Because `InteractionsSessionCoordinator` sends `system_instruction` (holding `[CONTEXT BUBBLE]`) only on Turn 1 and chains `previous_interaction_id` on Turn 2+:
- **Normal Turn 2+ (`cognitive_working` dirty):** Prepend only the compact `cognitive_working` delta as a `{"type": "text", "text": "[COGNITIVE DELTA]\n..."}` block in `inputs[]` to preserve server-side caching.
- **Full Bubble Rebuild (`rebuilt == True`) or Model Failover (`3.8 -> 3.6`):** Drop `previous_interaction_id` and start a fresh Turn-1 interaction carrying the freshly rebuilt `[CONTEXT BUBBLE]` in `system_instruction`.

---

## 8. Concurrency, Integrity, Security & Error Handling (105-Native)

### 8.1 Lock Ordering Invariant
1. Acquire Context Bubble's in-process `_LOCK` (`threading.RLock`) **before** any `ResilientPIDLock` (`core_lock()`).
2. Read-only builders (`build_cognitive_longterm`, `build_cognitive_working`) perform lock-free atomic snapshot reads (`bejson_core_atomic_write` uses temp-file + `os.replace`), avoiding reader-writer stalls.
3. Multi-entity writes acquire `ResilientPIDLock` inside `mfdb_core_*_105()` strictly one operation at a time in FK dependency order (parent before child).

### 8.2 Prompt-Injection & Secret Hygiene
- `_clean_text()` in `context_bubble.py` escapes `[CONTEXT BUBBLE]` / `[END CONTEXT BUBBLE]` delimiters automatically.
- `SignalDispatch.payload` and `EpisodicMemory.event_description` are stripped of `<cognitive_*>` and `<file_modification>` XML tags prior to rendering.
- All persisted error/state strings pass through `redact_provider_error_text()` to scrub `AIza...` keys.

### 8.3 Error Code Mapping (`AI_Core` `200–249` + `MFDB_Core` Phase 6)

| Failure Condition | Error Code | Handling |
| :--- | :--- | :--- |
| `cognitive_core_gate.105a.bejson` invalid | `ERR_AI_DOCUMENT_INVALID (209)` | Fall back to `enabled=False`; 100% budget spills to Slots 1–6 |
| Plugin SHA-256 mismatch | `ERR_AI_PLUGIN_LOAD_FAILED (241)` | `PluginRegistry` logs warning and skips plugin |
| Unknown alias / dangling FK on write | `E_MFDB_FK_UNRESOLVED` | Tool returns structured error in `function_result`; write aborted atomically |
| Attempted delete of audited `AgentProfile` | `E_MFDB_FK_RESTRICT_VIOLATION` | Blocked by `AuditLog`/`SignalDispatch` `restrict` FK; DB untouched |
| `ResilientPIDLock` timeout | `E_MFDB_CORE_LOCK_FAILED` | Post-commit skips cleanly; user still gets AI reply |
| Corrupted bubble chunk | `BubbleIntegrityError` | One automatic wipe-and-rebuild, then `_degraded()` -> `ai_bubble_minimal()` |

---

## 9. Frictionless 105-Native Implementation Roadmap & Verification Matrix

### 9.1 Zero-Core-Refactor 4-Step Rollout

| Step | Deliverable | Target Path | Core Refactor? |
| :--- | :--- | :--- | :---: |
| **1. Gate & 105 Adapter** | Ship `cognitive_core_gate.105a.bejson` (`enabled: false`, all `write_*`: `false`) + `CognitiveMFDB105Adapter` + `UUIDAliasIndex`. | `Lib_PY/AI_Extensions/cognitive_core_adapter/lib_bejson_AI_Extensions_cognitive_adapter.py`, `config/cognitive_core_gate.105a.bejson` | None |
| **2. Context Bubble Slots 7 & 8** | Register `cognitive_longterm` (`stable`/`start`) and `cognitive_working` (`turn`/`end`) after `register_builtin_allotments()`. | `Lib_PY/AI_Extensions/cognitive_core_adapter/lib_bejson_AI_Extensions_cognitive_allotments.py` | None |
| **3. Post-Turn Writeback & Audit** | Ship `pre_cognitive_hydrate` (priority 20) and `post_cognitive_commit` (priority 60), SHA-256 pinned via `manifest_tool.py`. | `Lib_PY/AI_Extensions/pre_cognitive_hydrate/`, `Lib_PY/AI_Extensions/post_cognitive_commit/` | None |
| **4. Optional Tools & Turn-2+ Deltas** | Add flat `tool_cognitive_ops` functions to `InteractionsToolingSystem`; optionally add `[COGNITIVE DELTA]` hook in `interactions_session.py`. | `Lib_PY/AI_Extensions/tool_cognitive_ops/`, `lib_bejson_AI_Core_interactions_session.py` (optional) | Optional (Turn-2+ only) |

### 9.2 Verification Suite (`Lib_PY/AI_Extensions/tests/test_ai_extensions_cognitive_mfdb_105.py`)

| Test Case | Verification Goal |
| :--- | :--- |
| `test_strict_fk_cluster_validation` | `validate_mfdb_database(manifest, strict_fk=True)` and `validate_bejson()` return 0 errors on all 11 files |
| `test_zero_overhead_when_gated_off` | `enabled=false` performs 0 MFDB reads and spills 100% of Slots 7–8 budget to Slots 1–6 |
| `test_eight_slot_ceiling_and_grouping` | `len(ai_bubble_registered_names()) == 8`; Slots 7–8 grouped under `"cognitive"` |
| `test_uuid_alias_roundtrip_no_uuid_leak` | Prompt text contains `AGT-001`, `EP-1002`, `SIG-0001` and **zero** 36-char UUIDv4s; writes resolve back to exact `record_uuid`s |
| `test_stable_vs_turn_rechunk_isolation` | `WorkingMemory` / `TaskQueue` edits re-chunk only `08_cognitive_working.104a.bejson` (`rebuilt == False`); `SemanticMemory` upsert triggers full rebuild (`rebuilt == True`) |
| `test_ref_integrity_restrict_and_cascade` | Deleting `AGT-001` raises `E_MFDB_FK_RESTRICT_VIOLATION` (`AuditLog`); deleting `EP-1002` cascades `FB-901` (`FeedbackLoop`) |
| `test_working_ttl_and_nullable_task_fk` | Expired `WorkingMemory` excluded; `TSK-802` (`signal_id_fk: null`) renders as `src=direct` |
| `test_audit_log_and_vectors_never_in_bubble` | Neither `LOG-001` nor raw `embedding_vector` floats appear in `bubble["text"]` |
| `test_plugin_sha256_pin_and_xml_order` | Tampered plugin skipped with `ERR_AI_PLUGIN_LOAD_FAILED (241)`; `<think>` stripped at priority 50 before commit at priority 60 |

---

## 10. Reference Appendix: 105-Native `CognitiveMFDB105Adapter` & `UUIDAliasIndex`

Because all 10 entities are native Format 105, the adapter drops all 104-era offset logic, reads directly via `core_load()` / `core_rows_as_dicts()`, writes via `mfdb_core_add/update_entity_record_105()`, and translates human-readable aliases transparently:

```python
from __future__ import annotations

import json
import logging
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from lib_bejson_AI_Core_core_bridge import core_directory, core_load, core_load_json, core_rows_as_dicts

_CORE_DIR = core_directory()
if str(_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_DIR))

from lib_bejson_Core_mfdb_core import (  # noqa: E402
    _get_entity_path,
    mfdb_core_add_entity_record_105,
    mfdb_core_update_entity_record_105,
)

VERSION = "2.0.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Extensions_cognitive_adapter")

COGNITIVE_GATE_FILENAMES: Tuple[str, ...] = (
    "cognitive_core_gate.105a.bejson",
    "cognitive_core_gate.104a.bejson",
)

ENTITY_ALIAS_FIELDS: Dict[str, str] = {
    "AgentProfile": "agent_id",
    "EpisodicMemory": "memory_id",
    "SemanticMemory": "concept_id",
    "WorkingMemory": "session_id",
    "SignalDispatch": "signal_id",
    "TaskQueue": "task_id",
    "StateSnapshot": "snapshot_id",
    "FeedbackLoop": "feedback_id",
    "ConnectionGraph": "edge_id",
    "AuditLog": "log_id",
}

COGNITIVE_GATE_DEFAULTS: Dict[str, Any] = {
    "enabled": False,
    "manifest_path": "data/cognitive/104a.mfdb.bejson",
    "active_agent_id": "AGT-001",
    "strict_fk_writes": True,
    "debug_drift_check": False,
    "read_agent_profile": True,
    "read_episodic_memory": True,
    "write_episodic_memory": False,
    "episodic_top_k": 8,
    "episodic_min_importance": 0.50,
    "read_semantic_memory": True,
    "write_semantic_memory": False,
    "semantic_min_confidence": 0.75,
    "read_working_memory": True,
    "write_working_memory": True,
    "enforce_working_ttl": True,
    "read_signal_dispatch": True,
    "write_signal_dispatch": False,
    "read_task_queue": True,
    "write_task_queue": False,
    "task_queue_max_items": 10,
    "enable_state_snapshot": False,
    "snapshot_on_rebuild": True,
    "read_feedback_loop": True,
    "write_feedback_loop": False,
    "read_connection_graph": True,
    "graph_max_hops": 1,
    "graph_min_weight": 0.40,
    "write_audit_log": True,
    "audit_log_max_rows": 5000,
    "max_longterm_chars": 12000,
    "max_working_chars": 8000,
}


def load_cognitive_gate(config_dir: Path | str) -> Dict[str, Any]:
    """Load cognitive_core_gate.105a.bejson with strict type coercion and fail-closed defaults."""
    gate = dict(COGNITIVE_GATE_DEFAULTS)
    cfg_root = Path(config_dir)
    doc = None
    for fname in COGNITIVE_GATE_FILENAMES:
        candidate = cfg_root / fname
        if candidate.is_file():
            doc = core_load_json(candidate)
            if isinstance(doc, dict):
                break
    if not isinstance(doc, dict):
        return gate
    try:
        offset = 1 if str(doc.get("Format_Version", "")).startswith("105") else 0
        fmap = {str(f.get("name", "")).strip(): i + offset for i, f in enumerate(doc.get("Fields", []))}
        i_name, i_val = fmap["setting_name"], fmap["setting_value"]
        for row in doc.get("Values", []):
            key = str(row[i_name]).strip()
            if key not in gate:
                continue
            raw, default = row[i_val], gate[key]
            if isinstance(default, bool):
                gate[key] = raw if isinstance(raw, bool) else str(raw).strip().lower() in ("true", "1", "yes", "on")
            elif isinstance(default, int):
                gate[key] = max(0, int(raw))
            elif isinstance(default, float):
                val = float(raw)
                if math.isfinite(val):
                    gate[key] = val
            elif isinstance(raw, str) and raw.strip():
                gate[key] = raw.strip()
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        _LOGGER.warning("[CognitiveGate] Unreadable config (%s); falling back to disabled.", exc)
        gate["enabled"] = False
    return gate


class UUIDAliasIndex:
    """Bidirectional O(1) map between Format 105 record_uuids and human-readable aliases."""

    def __init__(self) -> None:
        self._uuid_to_alias: Dict[str, str] = {}
        self._alias_to_uuid: Dict[Tuple[str, str], str] = {}

    def index_entity(self, entity_name: str, rows: List[Dict[str, Any]]) -> None:
        pk_field = ENTITY_ALIAS_FIELDS.get(entity_name)
        if not pk_field:
            return
        for row in rows:
            rec_uuid = str(row.get("record_uuid") or "").strip()
            alias = str(row.get(pk_field) or "").strip()
            if rec_uuid and alias:
                self._uuid_to_alias[rec_uuid] = alias
                self._alias_to_uuid[(entity_name, alias)] = rec_uuid

    def alias_of(self, record_uuid: Optional[str], fallback: str = "direct") -> str:
        if not record_uuid:
            return fallback
        return self._uuid_to_alias.get(str(record_uuid), str(record_uuid))

    def uuid_of(self, entity_name: str, alias_or_uuid: Optional[str]) -> Optional[str]:
        if not alias_or_uuid:
            return None
        token = str(alias_or_uuid).strip()
        if token in self._uuid_to_alias:
            return token
        return self._alias_to_uuid.get((entity_name, token))


class CognitiveMFDB105Adapter:
    """Native BEJSON 105 MFDB adapter using core_rows_as_dicts() and Phase 6 Ref_Integrity writes."""

    def __init__(self, manifest_path: Path) -> None:
        self.manifest_path = Path(manifest_path).resolve()
        self.aliases = UUIDAliasIndex()

    @classmethod
    def from_gate(cls, gate: Dict[str, Any], base_dir: Optional[Path] = None) -> Optional["CognitiveMFDB105Adapter"]:
        raw = Path(str(gate.get("manifest_path") or ""))
        if not raw.is_absolute() and base_dir is not None:
            raw = (Path(base_dir) / raw).resolve()
        if not raw.is_file():
            _LOGGER.warning("[CognitiveMFDB105] Manifest not found: %s", raw)
            return None
        return cls(raw)

    def read_entity_105(self, entity_name: str) -> List[Dict[str, Any]]:
        try:
            entity_path = Path(_get_entity_path(str(self.manifest_path), entity_name))
            doc = core_load(entity_path, validate=False)
            rows = core_rows_as_dicts(doc)
            self.aliases.index_entity(entity_name, rows)
            return rows
        except Exception as exc:
            _LOGGER.warning("[CognitiveMFDB105] Failed reading '%s': %s", entity_name, exc)
            return []

    def uuid_of(self, entity_name: str, alias_or_uuid: Optional[str]) -> Optional[str]:
        found = self.aliases.uuid_of(entity_name, alias_or_uuid)
        if found is None and alias_or_uuid:
            self.read_entity_105(entity_name)
            found = self.aliases.uuid_of(entity_name, alias_or_uuid)
        return found

    def add_record_105(self, entity_name: str, ordered_values: List[Any]) -> str:
        doc = mfdb_core_add_entity_record_105(str(self.manifest_path), entity_name, ordered_values)
        return str(doc["Values"][-1][0]) if isinstance(doc, dict) else str(doc)

    def update_cell_105(self, entity_name: str, record_uuid: str, field_name: str, value: Any) -> None:
        mfdb_core_update_entity_record_105(str(self.manifest_path), entity_name, record_uuid, field_name, value)

    @staticmethod
    def is_expired_utc(iso_ts: Optional[str]) -> bool:
        if not iso_ts:
            return False
        try:
            dt = datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
            return datetime.now(timezone.utc) >= dt
        except ValueError:
            return False
```
