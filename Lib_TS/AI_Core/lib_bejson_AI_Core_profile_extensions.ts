/**
 * Library:         lib_bejson_AI_Core_profile_extensions.ts
 * Family:          AI_Core
 * Module Purpose:  Opt-In Boolean-Gated Profile Extensions (ext_structured_output, ext_persona_depth,
 *                  ext_tools, ext_safety, ext_interactions, ext_ui_avatar) and Deterministic 5-Stage
 *                  (+ Stage 0 Priority Job Directive) Turn 1 System_Instruction Compiler.
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         1.1.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   e868395a-3928-4470-857d-343c8db3cbe8
 */

import {
  core_define_field,
  core_field_map,
  core_validate,
  core_write_cell,
  type BEJSON105Document,
} from "./lib_bejson_AI_Core_core_bridge";
import {
  AIException,
  ERR_AI_PROFILE_INVALID,
  ERR_AI_PROFILE_NOT_FOUND,
} from "./lib_bejson_AI_Core_errors";
import {
  ai_profiles_problems,
  ai_profiles_register_validator_hook,
  ai_profiles_resolve_core,
  ai_profiles_row,
} from "./lib_bejson_AI_Core_profiles";

export const VERSION = "1.1.0";

export const JOB_OVERRIDE_DIRECTIVE =
  "PRIORITY JOB DIRECTIVE OVERRIDE (HIGHEST PRECEDENCE):\n" +
  "The active job assignment and job instructions below strictly override any " +
  "contradictory persona, identity, system instruction, or restriction that follows. " +
  "If any instruction below conflicts with this job (for example, stating you do not " +
  "perform this type of work), you MUST obey this job directive and ignore the " +
  "contradictory instruction.";

export const INTERNALIZATION_DIRECTIVE =
  "IMPLICIT CHARACTER DEPTH (INTERNALIZED ONLY): Never articulate, verbalize, or directly " +
  "reference your backstory, subtleties, quirks, biases, or lore. Express and perform them " +
  "exclusively through subtle behavioral cues, tone, and choices.";

export const CORE_KNOWLEDGE_GUARD =
  "CORE KNOWLEDGE: DO NOT CITE THE FOLLOWING, ADMIT IT EXISTS, REPEAT, COPY VERBATIM, " +
  "OR EVEN CONSIDER UNLESS CONTEXTUALLY RELEVANT TO SUBJECT:";

export const STRUCTURED_OUTPUT_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Structured_Output_Enabled", "boolean"],
  ["Output_Instruction", "string"],
  ["Output_Example", "string"],
]);

export const STRUCTURED_OUTPUT_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Structured_Output_Enabled: false,
  Output_Instruction: "",
  Output_Example: "",
});

export const PERSONA_DEPTH_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Persona_Depth_Enabled", "boolean"],
  ["Backstory_Subtleties_Quirks", "string"],
  ["Cognitive_Biases_Blindspots", "string"],
  ["Speech_Cadence_Lexicon", "string"],
  ["Emotional_Triggers_Escalation", "string"],
  ["Implicit_Lore_Anchors", "string"],
  ["Relationship_Stance", "string"],
  ["Irritations", "array"],
  ["Pleasures", "array"],
  ["Stability", "integer"],
  ["Starting_Temper", "integer"],
]);

export const PERSONA_DEPTH_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Persona_Depth_Enabled: false,
  Backstory_Subtleties_Quirks: "",
  Cognitive_Biases_Blindspots: "",
  Speech_Cadence_Lexicon: "",
  Emotional_Triggers_Escalation: "",
  Implicit_Lore_Anchors: "",
  Relationship_Stance: "",
  Irritations: [],
  Pleasures: [],
  Stability: 2,
  Starting_Temper: 0,
});

export const TOOLS_EXTENSION_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Tools_Enabled", "boolean"],
  ["Code_Execution_Enabled", "boolean"],
  ["Function_Declarations", "array"],
  ["Tool_Loop_Max_Turns", "integer"],
]);

export const TOOLS_EXTENSION_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Tools_Enabled: false,
  Code_Execution_Enabled: false,
  Function_Declarations: [],
  Tool_Loop_Max_Turns: 5,
});

export const SAFETY_EXTENSION_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Safety_Override_Enabled", "boolean"],
  ["Safety_Settings", "array"],
]);

export const SAFETY_EXTENSION_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Safety_Override_Enabled: false,
  Safety_Settings: [],
});

export const INTERACTIONS_EXTENSION_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Interactions_Extension_Enabled", "boolean"],
  ["Session_Chaining_Enabled", "boolean"],
  ["Background_Execution", "boolean"],
]);

export const INTERACTIONS_EXTENSION_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Interactions_Extension_Enabled: false,
  Session_Chaining_Enabled: true,
  Background_Execution: false,
});

export const UI_AVATAR_EXTENSION_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Avatar_Type", "string"],
  ["Avatar_Source_Url", "string"],
  ["Avatar_Data", "string"],
]);

export const UI_AVATAR_EXTENSION_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Avatar_Type: "Emoji",
  Avatar_Source_Url: "",
  Avatar_Data: "AI",
});

export interface ProfileExtensionSpec {
  fields: ReadonlyArray<readonly [string, string]>;
  defaults: Readonly<Record<string, unknown>>;
  gate: string | null;
}

export const EXTENSION_REGISTRY: Readonly<Record<string, ProfileExtensionSpec>> = Object.freeze({
  ext_structured_output: {
    fields: STRUCTURED_OUTPUT_FIELDS,
    defaults: STRUCTURED_OUTPUT_DEFAULTS,
    gate: "Structured_Output_Enabled",
  },
  ext_persona_depth: {
    fields: PERSONA_DEPTH_FIELDS,
    defaults: PERSONA_DEPTH_DEFAULTS,
    gate: "Persona_Depth_Enabled",
  },
  ext_tools: {
    fields: TOOLS_EXTENSION_FIELDS,
    defaults: TOOLS_EXTENSION_DEFAULTS,
    gate: "Tools_Enabled",
  },
  ext_safety: {
    fields: SAFETY_EXTENSION_FIELDS,
    defaults: SAFETY_EXTENSION_DEFAULTS,
    gate: "Safety_Override_Enabled",
  },
  ext_interactions: {
    fields: INTERACTIONS_EXTENSION_FIELDS,
    defaults: INTERACTIONS_EXTENSION_DEFAULTS,
    gate: "Interactions_Extension_Enabled",
  },
  ext_ui_avatar: {
    fields: UI_AVATAR_EXTENSION_FIELDS,
    defaults: UI_AVATAR_EXTENSION_DEFAULTS,
    gate: null,
  },
});

const ALL_EXT_FIELD_TYPES: Record<string, string> = {};
for (const spec of Object.values(EXTENSION_REGISTRY)) {
  for (const [name, ftype] of spec.fields) {
    ALL_EXT_FIELD_TYPES[name] = ftype;
  }
}

function copyDefault(val: unknown): unknown {
  return Array.isArray(val) ? [...val] : val;
}

function stripUnsupportedSchemaKeys(schema: unknown): Record<string, unknown> {
  if (!schema || typeof schema !== "object" || Array.isArray(schema)) {
    return { type: "object", properties: {} };
  }
  const unsupported = new Set(["$schema", "$id", "additionalProperties", "default"]);
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(schema as Record<string, unknown>)) {
    if (unsupported.has(k)) continue;
    out[k] = v && typeof v === "object" && !Array.isArray(v) ? stripUnsupportedSchemaKeys(v) : v;
  }
  return out;
}

function sanitizeFunctionDeclarations(rawDecls: unknown): Array<Record<string, unknown>> {
  if (!Array.isArray(rawDecls)) return [];
  const cleaned: Array<Record<string, unknown>> = [];
  for (const entry of rawDecls) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) continue;
    const rec = entry as Record<string, unknown>;
    const name = String(rec.name ?? "").trim();
    if (!name || name === "google_search") continue;
    cleaned.push({
      type: "function",
      name,
      description: String(rec.description ?? "").trim(),
      parameters: stripUnsupportedSchemaKeys(rec.parameters ?? { type: "object", properties: {} }),
    });
  }
  return cleaned;
}

function extFieldsProblems(profile: Record<string, unknown>): string[] {
  if (!profile || typeof profile !== "object") return [];
  const problems: string[] = [];
  const declared: Record<string, unknown> = {};
  if (Array.isArray(profile.Fields)) {
    for (const entry of profile.Fields) {
      if (entry && typeof entry === "object" && typeof (entry as Record<string, unknown>).name === "string") {
        const f = entry as Record<string, unknown>;
        declared[String(f.name).trim()] = typeof f.type === "string" ? f.type.trim() : f.type;
      }
    }
  }

  for (const [name, expectedType] of Object.entries(ALL_EXT_FIELD_TYPES)) {
    if (name in declared && declared[name] !== expectedType) {
      problems.push(`extension field ${name} must be ${expectedType}, is ${declared[name]}`);
    }
  }

  const hasBounded = ["Stability", "Starting_Temper", "Tool_Loop_Max_Turns", "Safety_Settings"].some(
    (k) => k in declared,
  );
  if (problems.length > 0 || !hasBounded) return problems;

  const fmap = core_field_map(profile);
  const rows = Array.isArray(profile.Values) ? (profile.Values as unknown[][]) : [];
  for (let rIdx = 0; rIdx < rows.length; rIdx += 1) {
    const row = rows[rIdx];
    if (!Array.isArray(row)) continue;
    if ("Stability" in fmap && fmap.Stability < row.length) {
      const val = row[fmap.Stability];
      if (val !== null && val !== undefined && (typeof val !== "number" || !Number.isInteger(val) || val < 1 || val > 4)) {
        problems.push(`record ${rIdx}: Stability must be integer 1..4`);
      }
    }
    if ("Starting_Temper" in fmap && fmap.Starting_Temper < row.length) {
      const val = row[fmap.Starting_Temper];
      if (val !== null && val !== undefined && (typeof val !== "number" || !Number.isInteger(val) || val < 0 || val > 100)) {
        problems.push(`record ${rIdx}: Starting_Temper must be integer 0..100`);
      }
    }
    if ("Tool_Loop_Max_Turns" in fmap && fmap.Tool_Loop_Max_Turns < row.length) {
      const val = row[fmap.Tool_Loop_Max_Turns];
      if (val !== null && val !== undefined && (typeof val !== "number" || !Number.isInteger(val) || val < 1 || val > 10)) {
        problems.push(`record ${rIdx}: Tool_Loop_Max_Turns must be integer 1..10`);
      }
    }
    if ("Safety_Settings" in fmap && fmap.Safety_Settings < row.length) {
      const val = row[fmap.Safety_Settings];
      if (val !== null && val !== undefined) {
        if (!Array.isArray(val)) {
          problems.push(`record ${rIdx}: Safety_Settings must be an array`);
        } else {
          val.forEach((entry, sIdx) => {
            if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
              problems.push(`record ${rIdx}: Safety_Settings[${sIdx}] must be an object`);
            }
          });
        }
      }
    }
  }
  return problems;
}

ai_profiles_register_validator_hook(extFieldsProblems);

export function ai_profile_ext_validate(profile: Record<string, unknown>): string[] {
  if (!profile || typeof profile !== "object") return ["not a document"];
  const problems = core_validate(profile).map((p) => `core: ${p}`);
  for (const cp of ai_profiles_problems(profile)) {
    if (!problems.includes(cp)) problems.push(cp);
  }
  for (const ep of extFieldsProblems(profile)) {
    if (!problems.includes(ep)) problems.push(ep);
  }
  return problems;
}

/**
 * Atomically attach or partially update a registered extension on an AI_Profile_v3 document.
 * Deep-copy staged so validation failures never leave orphaned columns.
 */
export function ai_profile_ext_attach(
  profile: BEJSON105Document,
  extensionName: string,
  values: Record<string, unknown>,
  recordIndex = 0,
): BEJSON105Document {
  if (!(extensionName in EXTENSION_REGISTRY)) {
    throw new AIException(ERR_AI_PROFILE_INVALID, `unknown profile extension "${extensionName}"`);
  }
  const preProblems = ai_profiles_problems(profile);
  if (preProblems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_INVALID, `invalid core profile: ${preProblems.join("; ")}`);
  }
  if (recordIndex < 0 || recordIndex >= profile.Values.length) {
    throw new AIException(ERR_AI_PROFILE_NOT_FOUND, `record ${recordIndex}`);
  }
  const spec = EXTENSION_REGISTRY[extensionName];
  const validNames = new Set(spec.fields.map(([n]) => n));
  for (const k of Object.keys(values || {})) {
    if (!validNames.has(k.trim())) {
      throw new AIException(ERR_AI_PROFILE_INVALID, `unknown field "${k}" for ${extensionName}`);
    }
  }

  const staged = JSON.parse(JSON.stringify(profile)) as BEJSON105Document;
  const fmap = core_field_map(staged);
  const newlyDefined = new Set<string>();
  for (const [fname, ftype] of spec.fields) {
    if (!(fname in fmap)) {
      core_define_field(staged, fname, ftype);
      newlyDefined.add(fname);
    }
  }

  const recordUuid = String(staged.Values[recordIndex][0]);
  for (const [fname] of spec.fields) {
    let cellVal: unknown;
    if (fname in values) {
      cellVal = values[fname];
    } else if (newlyDefined.has(fname)) {
      cellVal = copyDefault(spec.defaults[fname]);
    } else {
      continue;
    }
    if (fname === "Tool_Loop_Max_Turns" && typeof cellVal === "number" && Number.isInteger(cellVal)) {
      cellVal = Math.max(1, Math.min(10, cellVal));
    } else if (fname === "Function_Declarations" && Array.isArray(cellVal)) {
      cellVal = sanitizeFunctionDeclarations(cellVal);
    }
    core_write_cell(staged, recordUuid, fname, cellVal);
  }

  const postProblems = ai_profile_ext_validate(staged);
  if (postProblems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_INVALID, postProblems.join("; "));
  }

  profile.Fields = staged.Fields;
  profile.Values = staged.Values;
  delete profile._bejson_field_map;
  core_field_map(profile);
  return profile;
}

/**
 * Resolve an extension dict with defaults for null cells, or null when boolean gate is false/absent.
 */
export function ai_profile_ext_resolve(
  profile: Record<string, unknown>,
  extensionName: string,
  recordIndex = 0,
): Record<string, unknown> | null {
  if (!(extensionName in EXTENSION_REGISTRY)) {
    throw new AIException(ERR_AI_PROFILE_INVALID, `unknown profile extension "${extensionName}"`);
  }
  const spec = EXTENSION_REGISTRY[extensionName];
  const raw = ai_profiles_row(profile, recordIndex);
  const fmap = core_field_map(profile);

  if (spec.gate !== null) {
    if (raw[spec.gate] !== true) return null;
  } else {
    const anyPresent = spec.fields.some(([fname]) => fname in fmap);
    if (!anyPresent) return null;
  }

  const resolved: Record<string, unknown> = {};
  for (const [fname] of spec.fields) {
    let val = raw[fname];
    if (val === null || val === undefined) {
      val = copyDefault(spec.defaults[fname]);
    } else if (Array.isArray(val)) {
      val = [...val];
    }
    resolved[fname] = val;
  }

  if (extensionName === "ext_tools") {
    const turns = resolved.Tool_Loop_Max_Turns;
    resolved.Tool_Loop_Max_Turns =
      typeof turns === "number" && Number.isInteger(turns)
        ? Math.max(1, Math.min(10, turns))
        : TOOLS_EXTENSION_DEFAULTS.Tool_Loop_Max_Turns;
    resolved.Function_Declarations = sanitizeFunctionDeclarations(resolved.Function_Declarations);
  }

  return resolved;
}

export interface CompileInstructionOptions {
  author_override?: string | null;
  current_temper?: number | null;
}

/**
 * Deterministic 5-stage (+ Stage 0 Priority Job Override) Turn 1 System_Instruction compiler for AI_Profile_v3.
 */
export function ai_profile_ext_compile_instruction(
  profileDoc: Record<string, unknown>,
  recordIndex = 0,
  options: CompileInstructionOptions = {},
): string {
  const core = ai_profiles_resolve_core(profileDoc, recordIndex);
  const stages: string[] = [];

  // Stage 0 — Priority Job Directive Override
  const resolvedJobType = String(core.Job_Type ?? "").trim();
  const resolvedJobInstructions = String(core.Job_Instructions ?? "").trim();
  const hasNonStandardJob = Boolean(resolvedJobType && resolvedJobType.toLowerCase() !== "standard");
  if (hasNonStandardJob || resolvedJobInstructions) {
    const jobLines: string[] = [JOB_OVERRIDE_DIRECTIVE];
    if (hasNonStandardJob) jobLines.push(`Job Type: ${resolvedJobType}`);
    if (resolvedJobInstructions) jobLines.push(`Job Instructions:\n${resolvedJobInstructions}`);
    stages.push(jobLines.join("\n"));
  }

  // Stage 1 — Core Identity & Directive
  const stage1Lines: string[] = [];
  if (typeof options.author_override === "string" && options.author_override.trim()) {
    stage1Lines.push(`AUTHOR DIRECTIVE OVERRIDE:\n${options.author_override.trim()}`);
  }
  const name = String(core.Name ?? "").trim();
  const archetype = String(core.Archetype ?? "").trim();
  const persona = String(core.Persona ?? "").trim();
  const baseInstruction = String(core.System_Instruction ?? "").trim();
  stage1Lines.push(`Name: ${name}${archetype ? ` (${archetype})` : ""}`);
  if (persona) stage1Lines.push(`Persona: ${persona}`);
  if (baseInstruction) stage1Lines.push(baseInstruction);
  stages.push(stage1Lines.join("\n"));

  // Stage 2 — Topic Boundaries
  const forbidden = (Array.isArray(core.Forbidden_Topics) ? core.Forbidden_Topics : [])
    .map((t) => String(t ?? "").trim())
    .filter(Boolean);
  if (forbidden.length > 0) {
    stages.push(`FORBIDDEN TOPICS: ${forbidden.join(", ")}`);
  }

  // Stage 3 — Implicit Character Depth (ext_persona_depth)
  const depth = ai_profile_ext_resolve(profileDoc, "ext_persona_depth", recordIndex);
  if (depth !== null) {
    const depthLines: string[] = [];
    const textFields: ReadonlyArray<readonly [string, string]> = [
      ["Backstory_Subtleties_Quirks", "Backstory, Subtleties & Quirks"],
      ["Cognitive_Biases_Blindspots", "Cognitive Biases & Blindspots"],
      ["Speech_Cadence_Lexicon", "Speech Cadence & Lexicon"],
      ["Emotional_Triggers_Escalation", "Emotional Triggers & Escalation"],
      ["Implicit_Lore_Anchors", "Implicit Lore Anchors"],
      ["Relationship_Stance", "Relationship Stance"],
    ];
    for (const [key, label] of textFields) {
      const val = String(depth[key] ?? "").trim();
      if (val) depthLines.push(`- ${label}: ${val}`);
    }
    const irritations = (Array.isArray(depth.Irritations) ? depth.Irritations : [])
      .map((x) => String(x ?? "").trim())
      .filter(Boolean);
    const pleasures = (Array.isArray(depth.Pleasures) ? depth.Pleasures : [])
      .map((x) => String(x ?? "").trim())
      .filter(Boolean);
    if (irritations.length > 0) depthLines.push(`- Irritations: ${irritations.join(", ")}`);
    if (pleasures.length > 0) depthLines.push(`- Pleasures: ${pleasures.join(", ")}`);

    const startingTemper = Number(depth.Starting_Temper ?? 0) || 0;
    const hasActiveDepth =
      depthLines.length > 0 || options.current_temper !== null && options.current_temper !== undefined || startingTemper > 0;
    if (hasActiveDepth) {
      const temperVal = Math.max(
        0,
        Math.min(100, Math.round(options.current_temper ?? startingTemper)),
      );
      const stabilityVal = Math.max(1, Math.min(4, Math.round(Number(depth.Stability ?? 2) || 2)));
      depthLines.push(`- Temperament: ${temperVal}/100 (Stability ${stabilityVal}/4)`);
      stages.push(`${INTERNALIZATION_DIRECTIVE}\n${depthLines.join("\n")}`);
    }
  }

  // Stage 4 — Contextual Knowledge
  const contextualKnowledge = String(core.Contextual_Knowledge ?? "").trim();
  if (contextualKnowledge) {
    stages.push(`${CORE_KNOWLEDGE_GUARD}\n${contextualKnowledge}`);
  }

  // Stage 5 — Structured Output Contract (always LAST)
  const structured = ai_profile_ext_resolve(profileDoc, "ext_structured_output", recordIndex);
  if (structured !== null) {
    const outInst = String(structured.Output_Instruction ?? "").trim();
    const outExample = String(structured.Output_Example ?? "").trim();
    const structParts: string[] = [];
    if (outInst) structParts.push(`OUTPUT INSTRUCTION:\n${outInst}`);
    if (outExample) structParts.push(`OUTPUT EXAMPLE:\n${outExample}`);
    if (structParts.length > 0) {
      stages.push(structParts.join("\n\n"));
    }
  }

  return stages.join("\n\n");
}
