/**
 * Library:        index.ts
 * Family:         Core
 * Description:    Main entry point for TypeScript Core library family. Corrected paths (v2.0.3): removed self-referential ./Core/ prefix.
 * Version:        2.0.7
 * Date:           2026-10-03
 * Author:         Elton Boehnen
 * Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  d0e2e5be-74e6-4c4e-aad5-04c5ab0be3be
 * Release_Version: 320
 *
 * Changelog:
 *   2.0.6 - Removed check105SchemaConstraints from the validators export list
 *           (function deleted in validators 2.2.0).
 *   2.0.5 - BUG FIX (architecture): removed 7 `export * from "../Gaming/..."`
 *           lines. Core is a leaf dependency -- every other family imports
 *           FROM Core, Core must never import from a feature family like
 *           Gaming. This inversion meant Core/index.ts could not be used
 *           standalone (broke the moment Gaming wasn't present alongside
 *           it) and carried real circular-dependency risk. Predates this
 *           session's Phase 2.7 work entirely -- present since at least
 *           v2.0.3. Checked: this was the only file in either Lib_TS/Core
 *           or Lib_PY/Core with an outbound import to a non-Core family;
 *           Python Core is and was clean. Anyone who needs Gaming's
 *           exports imports lib_bejson_Gaming_* directly -- that's the
 *           correct direction (Gaming depends on Core, not the reverse).
 *   2.0.4 - Phase 2.7 TS parity: export lib_bejson_Core_bejson_core_105.ts
 *           and the two new 105-series check functions from the validator.
 */

// Types & error classes
export * from "./lib_bejson_Core_bejson_errors";

// Core operations (parse, serialize, record CRUD)
export * from "./lib_bejson_Core_bejson_core";
export * from "./lib_bejson_Core_bejson_field_map";

// Format 105 ("Integrity Era") -- Phase 2.7 TS parity port
export * from "./lib_bejson_Core_bejson_core_105";

// BEJSON validators (105, 105a, 105SF)
export {
  validateDocument,
  validate104,
  validate105a,
  validate105SF,
  assertValid,
  isValid,
  check105StrictIntegrity,
  validateSFDocument,
  validateSFFile,
  sfValidatorCheckReferentialIntegrity,
} from "./lib_bejson_Core_bejson_validators";

// MFDB validators
export {
  discoverRole,
  validateManifest,
  validateEntityFile,
  validateDatabase,
  decodeManifestRecords,
  decodeDatabaseMeta,
} from "./lib_bejson_Core_mfdb_validators";

// MFDB core
export {
  createManifest,
  registerEntity,
  unregisterEntity,
  checkReferentialIntegrityAt,
  syncRecordCount,
  enableRefIntegrity,
  disableRefIntegrity,
  isRefIntegrityEnabled,
  checkFKWrite,
  checkEntityDroppable,
  resolveDeleteDependents,
  addRecord105WithIntegrity,
  deleteRecord105WithIntegrity,
} from "./lib_bejson_Core_mfdb_core";

export type { EntityValidationOptions, DatabaseValidationOptions } from "./lib_bejson_Core_mfdb_validators";
export type { CreateManifestOptions as MFDBCreateManifestOptions } from "./lib_bejson_Core_mfdb_core";

// Schema management
export * from "./lib_bejson_Core_bejson_schema";

// Legacy 104db (DEPRECATED) & Moved Nested_Core
export * from "./lib_bejson_Core_legacy_validator";
export * from "./lib_bejson_Core_legacy_core";

export { bejson_path_guard_is_within_root, bejson_path_guard_resolve_confined } from "./lib_bejson_Core_bejson_path_guard";
export { secure_zip_validate } from "./lib_bejson_Core_bejson_secure_zip";
export { checkReferentialIntegrity } from "./lib_bejson_Core_mfdb_validators";
