> SUPERSEDED (2026-11-30): Archived during Rev 4.1 execution. See remediated_planning_doc.md and roadmap.md.

Ecosystem Alignment Plan: Audit and Remediated Plan (Rev 2)
Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Date: 2026-11-29 · Status: pre-execution audit. No code was changed, no version was bumped, and Project_GUID stays GUID_PLACEHOLDER.
Audited against: libraries_105_bk.zip and Modern_Agent.zip, both unpacked and run. Python 3.12.3 in a Linux sandbox (confirm the failing tests on your Termux host).
1. Verdict
The plan's direction is sound: a router, an SPI, a 12-slot bubble and a Gatekeeper-wrapped cognitive tool path. Its inputs and baseline are not what it states, and several blueprints would break or silently misbehave if applied as written. Do not start Phase 1 until Phase 0 below is done.
2. Claims verified true
Claim
Evidence
BUBBLE_MAX_ALLOTMENTS = 8
AI_Core/lib_bejson_AI_Core_context_bubble.py line 64; enforced at lines 183 and 780
Validator skips subdirectories for AI_Core
_family_files() uses "*.py" when family == "AI_Core"
Codes 245 and 249 are unused
AI block 200–249 has gaps only at 245 and 249
All 31 module line counts
Match the plan table exactly
tool_loop_enabled exists and Modern_Agent forces False
Dispatcher lines 273 and 480; transport line 356 plus a startup self-check
Modern_Agent E573, E574 and E563 exist
agent_core/lib_bejson_modern_agent_errors.py
AI_Core and AI_Extensions validate clean today
32 files and 9 files, 0 violations
db/ has no 104a.mfdb.bejson
Only entities/ and shards/ exist
Provider allow-list is {"geminirest"} only
Transport line 38
Only ProfileCompiler2 is imported from AI_Extensions
Modern_Agent context_bubble.py
3. Findings
Critical
F1. The baseline is not green, so "every phase leaves all suites 100% green" is false from day one.
• test_error_governance_and_ledger_parity.py: 1 of 4 fails. Lib_PY/Playwright exists on disk but is not in BEJSON/data/families.bejson. Plan Phase 1 gates on this exact test. Playwright is a real family (errors module, tests, files dated Nov 25, after the Nov 23 ledger), and the test's hard-coded error-source list also lacks it, so registering it touches the ledger and that Core test.
• Lib_PY/AI_Core tests: 110 run, 3 fail.
    ◦ test_config_template_default_matches_constant: the config default is gemini-3.6-flash but the constant and test expect gemini-3.8-flash.
    ◦ test_discovers_shipped_extensions and test_untrusted_directory_refused_and_tampered_module_skipped: all three shipped plugin manifests carry stale SHA-256 pins (the modules were edited after pinning), so discovery returns nothing. I re-ran with tightened permissions, so this is not a sandbox artifact. Re-pin with manifest_tool once you confirm the module edits were intended.
F2. The uploaded Modern_Agent is not the V10108-PKG112 the plan targets.
Plan assumes
Upload contains
V10108-PKG112
Manifest V10107-PKG110. README says V10106-PKG109, run_agent.py says V10106-PKG106, and Archive_Filename says V10106-PKG108
171 tests / 17 suites
161 tests / 15 files, all passing
25 engines in engines/<subsystem>/
7 flat *_components.py files plus ai_core_transport
EngineSwitchCoordinator, EngineLifecycleMixin, StateMachineInterface, AuditTrailInterface
None exist. Only a legacy ComponentRouter
Plan sections 7, 13, 14 and Phases 5 and 6 depend on a tree that was not supplied. The upload also has internal version drift (manifest 10107, doc 10106) that needs reconciling first. The bundled git history agrees: four commits, the latest stating 161/161 tests passing, and nothing from V10108.
F3 (partly resolved). Agentic_Cognitive_Core was not supplied. CognitiveMFDB105Adapter, UUIDAliasIndex, load_cognitive_gate, update_cell_105, from_gate could not be checked. Update: the manifest and all 10 entity tables have since been uploaded and validate under strict_fk (see F14); the adapter code and the gate file are still missing. AI_Extensions today contains no cognitive code. Treat the adapter, gate and wrapper code in sections 5.3, 6 and 13 as unverified design.
F4. The subpackage move breaks the import model.
• Every AI_Core module inserts its own directory into sys.path and imports siblings by flat name (verified in the dispatcher, bubble, allotments, clients and context_files). Moved modules would insert the wrong directory.
• The router blueprint uses from core.lib_bejson_AI_Core_errors import .... A top-level package named core is collision-prone, and it needs AI_Core itself as the package root.
• Modern_Agent loads AI_Core by flat name (import lib_bejson_AI_Core_dispatcher).
• The plan offers two contradictory shim designs (literals at root, or core/ as source). If both define AIException, you get two module objects and except AIException can miss. The root errors.py must stay the single source of truth (the parity test reads that exact path).
High
F5. Bubble table does not match the code.
• Existing built-ins are ranks 1–6 with pct 15/20/25/20/10/10 (persistent_policy, profile, attachments, context, url_context, chat_history).
• Modern_Agent registers core_necessity_instructions at rank 1, pct 15, and re-registers profile (replacing it, so 7 slots total). Rank 1 is then shared by persistent_policy and core_necessity_instructions, a tie the plan does not address.
• The plan's section 5.2 invents different ranks and percentages (12/15/10/20/12/5/10), and section 1 calls core_necessity "Slot 7" while the table says Rank 1.
• Re-weighting existing slots changes prompts and cache hashes and risks test_ai_context_bubble_105.
• Only the cap change (8 → 12) is justified. Keep existing ranks and percentages and take new slot percentages from config.
F6. Router blueprint defects.
• The allow-list prefixes (engines., lib_bejson_AI_Core_engine_) match nothing on the current tree, so the router is unusable until files are renamed.
• resolve() catches only AIException around engine_cls(**init_kwargs). A primary engine that raises anything else aborts the cascade instead of falling back.
• The _instances dict has no lock, while the bubble uses an RLock.
• The header carries Release_Version: 310, but AI_Core is Release 301 (310 is Core). The RELATIONAL_ID must be freshly generated.
F7. Config rows in section 9.1 deviate from the file's conventions (downgraded after re-check).
• Existing str values are JSON-encoded ("\"geminirest\""). The plan's string rows are bare, but the loader falls back to the raw string, so they load; they are only inconsistent.
• The row UUIDs start with g, which is not hex, so they are invalid UUIDs. core_load tolerated one in my test, but generate real UUIDv4s.
F8. The CognitiveToolExecutorWrapper returns false successes. cognitive_store_fact, cognitive_dispatch_signal and cognitive_record_feedback fall through to {"ok": True} without writing anything. cognitive_recall_memory returns counts, never content. Consuming the Gatekeeper decision in the wrapper is correct (the stock executor does the same at line 80), but the write paths are stubs.
F9. AiCoreInteractionsTransportEngine cannot function as drafted.
• It only adds chain-state helpers and never overrides the completion path, so interactions are never called.
• The parent rejects any provider other than geminirest.
• It stores chain state in an in-memory dict, while the plan says WorkingMemory.ephemeral_state. That makes a transport depend on the optional cognitive core. Persist chain state in Modern_Agent's own session store instead.
Medium
F10. Error block exhaustion. Claiming 245 and 249 uses the last free codes in 200–249 (250 starts Standards). Any later AI_Core code needs a new range allocation. Record this in errors.bejson.
F11. Modern_Agent/db/104a.mfdb.bejson. The gap is real, but the blueprint's Records_Type and fields were not compared with the working BEJSON/104a.mfdb.bejson (2.5 KB, FK-validated). Copy that structure instead of inventing one, then run validate_mfdb_database(strict_fk=True).
F11 update (tested). The section 15.2 manifest is rejected by validate_mfdb_database: a manifest must be 104a with Records_Type ["mfdb"]. The real shape (as in the uploaded cognitive manifest) has columns entity_name, file_path, description, record_count (integer), schema_version, primary_key, plus MFDB_Version, DB_Name and Ref_Integrity. Entity files also need Parent_Hierarchy (error 36); the two existing Modern_Agent entities lack it. shard_index already declares shard_session_uuid_fk to session_registry with restrict, not the session_uuid_fk with cascade the plan states, and the live tables hold 19 and 31 rows, not 0. With the real manifest shape and Parent_Hierarchy added, validation passes under strict_fk.
F12. Process.
• The plan is not a dev/checklist-<timestamp>.md.
• The casing-transform sync tool is untested. Diff Lib_PY/Modern_Agent against agent_core after the transform before adopting it.
F13. The section 6.3 manifest template does not match the shipped schema. Shipped extension.105a.bejson files use module_file, entry_class and requires_plugin_api, plus plugin_name, plugin_version, description, author and config_json, and plugin_schema marks module_file required. The plan's template uses module_filename, class_name and min_ai_core_version and omits the rest, so it would fail manifest validation.
F14. The uploaded cognitive tables against the plan.
• Confirmed: the manifest plus 10 tables validate under strict_fk with the libraries_105 validator. All tables are Format 105. Business keys match the plan's examples (AGT-001, EP-1002, SEM-501, SIG-0001, TSK-801). AuditLog and SignalDispatch.sender restrict deletes of an agent, as the plan says.
• Type mismatch: concept_value and payload are object, and ephemeral_state is object, but the plan's tool declarations take them as string.
• Name mismatch: the tools use from_agent_id, to_agent_id, memory_id, evaluator_id and notes. The columns are sender_id_fk, receiver_id_fk, memory_id_fk, evaluator_id_fk and adjustment_notes, so alias translation must map them.
• Unprotected edges: ConnectionGraph.source_node and target_node hold raw UUIDs with no declared foreign key, so deleting an agent or fact leaves dangling edges that Ref_Integrity does not catch. Alias rendering also needs a lookup across every entity table.
• Layout: each entity file carries Parent_Hierarchy: ../104a.mfdb.bejson and the manifest paths start with data/, so the files must sit one level below the manifest.
• Data: the rows are sample data dated 2026-05-13, not live state.
4. Remediated phase plan
Phase
Scope
Exit gate
0 (new): restore baseline and inputs
Decide Playwright family registration and ledger entry. Decide default model (3.6 or 3.8) and fix the template or constant. Re-pin the three stale plugin hashes. Reconcile Modern_Agent version strings. Supply Modern_Agent V10108-PKG112 and Agentic_Cognitive_Core.
Parity test 4/4. AI_Core tests 110/110. Modern_Agent 161/161
1: ledger, validator, cap
Add ERR_AI_ENGINE_SWITCH_FAILED=245 and ERR_AI_NO_HEALTHY_ENGINE=249 literals in the root errors.py, plus both ledger rows via the Core API, in one commit. Change BUBBLE_MAX_ALLOTMENTS to 12. Update validator to **/*.py, excluding tests/ and templates/, with relative POSIX freeze keys.
Parity test and AI_Core suite green. validate_family 0 violations
2: additive, no file moves
Add the consolidated interfaces module with *_base aliases, config_manager (extracted AIGlobalConfigManager, re-exported), and the router. Router allow-list accepts the current lib_bejson_AI_Core_ names. Catch all construction errors in the fallback cascade. Add a lock. Add a test that a raising primary falls back.
All suites green. Existing subclasses pass issubclass
3: decision gate
Physical move into spi/ core/ registry/ engines/ only after choosing one import scheme: a single AI_Core package root, no top-level core name, per-module sys.path logic replaced. Recommendation: defer, since Phase 2 delivers the router and SPI without moving files.
Written decision before any git mv
4: cognitive adapter in AI_Extensions
Only after Agentic_Cognitive_Core is supplied (data tables now received; adapter and gate code still needed). Build against its real API and the schema in F14. Pin hashes with manifest_tool.
validate_family 0 violations. strict_fk=True passes
5: Modern_Agent alignment (on V10108+)
Complete the wrapper write paths (no stub success). Make the interactions engine override the completion path, widen the provider allow-list, and persist chain state in session storage. Add db/104a.mfdb.bejson copied from the uploaded cognitive manifest, with integer record counts and Parent_Hierarchy added to both entity files (tested, see F11). Keep AST test that every dispatch passes tool_loop_enabled=False.
Baseline plus new tests green
6: Lib_PY/Modern_Agent mirror
Sync tool dry-run diff first, then apply.
run_tests.sh green across families
7: shim retirement and freeze
Only after one release with no shim warnings.
verify_or_raise() clean
5. Corrections after a hostile re-audit of this audit
• Plugin failures: confirmed real. All three manifest hashes differ from the module files. Earlier wording ("stale or tampered") and "two hashes" were imprecise.
• Playwright: it is a real, populated family, not an empty folder. My question to you was weaker than the evidence.
• F2 corroborated: I had skipped the bundled .git. Its history ends at V10107 with 161/161 passing.
• F7 downgraded: the config loader tolerates bare strings, and core_load accepted a non-hex UUID. Neither breaks loading.
• F5 refined: Modern_Agent replaces profile rather than adding a slot, and rank 1 is a tie.
• F13 added: manifest field-name mismatch.
• Checked and held up: all 31 line counts, the 8-slot cap, free codes 245 and 249, validator glob, tool_loop_enabled, and the router's except AIException gap.
• Still unverified: Agentic_Cognitive_Core's adapter code and gate file (the data tables are now checked); behavior on your Termux host; I read the router, wrapper and engine blueprints but did not execute them.
6. Decisions needed from you
1.  Please supply Modern_Agent V10108-PKG112 and Agentic_Cognitive_Core (the adapter code and gate file; the data tables arrived), or confirm they do not exist as archives.
2.  Is Lib_PY/Playwright meant to be a registered family (it looks like one), and should it be added to families.bejson?
3.  Default model: gemini-3.6-flash (config) or gemini-3.8-flash (constant and test)?
4.  Flat layout with additive modules (recommended) or the full subpackage move?
Standing by.