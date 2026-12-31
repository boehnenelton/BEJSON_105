// @bejson:mod id=bejson_errors deps=bejson_types
/**
 * Library:         lib_bejson_Core_bejson_errors.ts
 * Family:          Core
 * Description:     Standalone BEJSON Core 81-code error registry for TypeScript (4-way parity with PY/JS/SH).
 * Version:         1.1.0
 * Release_Version: 350
 * Date:            2026-12-06
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   b0d74e5f-bb19-494e-9991-5cd3355e6c06
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Standalone BEJSON Core 81-code error registry for TypeScript (4-way parity with PY/JS/SH).
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
export * from "./lib_bejson_Core_bejson_types";

// Flat canonical E_* error code constants (100% 4-way parity with PY/JS/SH Core)
export const E_INVALID_JSON = 1;
export const E_MISSING_MANDATORY_KEY = 2;
export const E_INVALID_FORMAT = 3;
export const E_INVALID_VERSION = 4;
export const E_INVALID_RECORDS_TYPE = 5;
export const E_INVALID_FIELDS = 6;
export const E_INVALID_VALUES = 7;
export const E_TYPE_MISMATCH = 8;
export const E_RECORD_LENGTH_MISMATCH = 9;
export const E_RESERVED_KEY_COLLISION = 10;
export const E_INVALID_RECORD_TYPE_PARENT = 11;
export const E_NULL_VIOLATION = 12;
export const E_FILE_NOT_FOUND = 13;
export const E_PERMISSION_DENIED = 14;
export const E_ATOMIC_WRITE_FAILED = 15;
export const E_INVALID_FORMAT_CREATOR = 16;
export const E_CORE_PARSE_ERROR = 17;
export const E_CORE_SERIALIZATION_ERROR = 18;
export const E_CORE_NULL_DOCUMENT = 19;
export const E_CORE_INVALID_VERSION = 20;
export const E_CORE_INVALID_OPERATION = 21;
export const E_CORE_INDEX_OUT_OF_BOUNDS = 22;
export const E_CORE_FIELD_NOT_FOUND = 23;
export const E_CORE_TYPE_CONVERSION_FAILED = 24;
export const E_CORE_BACKUP_FAILED = 25;
export const E_CORE_WRITE_FAILED = 26;
export const E_CORE_QUERY_FAILED = 27;
export const E_CORE_ENCRYPTION_FAILED = 28;
export const E_CORE_DECRYPTION_FAILED = 29;
export const E_MFDB_NOT_MANIFEST = 30;
export const E_MFDB_NOT_ENTITY_FILE = 31;
export const E_MFDB_MANIFEST_RECORDS_TYPE = 32;
export const E_MFDB_ENTITY_NOT_FOUND = 33;
export const E_MFDB_ENTITY_NAME_MISMATCH = 34;
export const E_MFDB_DUPLICATE_ENTRY = 35;
export const E_MFDB_NO_PARENT_HIERARCHY = 36;
export const E_MFDB_MANIFEST_NOT_FOUND = 37;
export const E_MFDB_BIDIRECTIONAL_FAIL = 38;
export const E_MFDB_FK_UNRESOLVED = 39;
export const E_MFDB_MISSING_REQUIRED_FIELD = 40;
export const E_MFDB_NULL_REQUIRED = 41;
export const E_MFDB_INVALID_ARCHIVE = 42;
export const E_MFDB_FK_TARGET_ENTITY_UNKNOWN = 43;
export const E_MFDB_FK_RESTRICT_VIOLATION = 44;
export const E_MFDB_FK_CASCADE_CYCLE = 45;
export const E_MFDB_FK_ENTITY_STILL_REFERENCED = 46;
export const E_MFDB_FK_INVALID_ON_DELETE = 47;
export const E_MFDB_CORE_MANIFEST_NOT_FOUND = 50;
export const E_MFDB_CORE_ENTITY_NOT_FOUND = 51;
export const E_MFDB_CORE_WRITE_FAILED = 52;
export const E_MFDB_CORE_LOCK_FAILED = 53;
export const E_MFDB_CORE_INVALID_OPERATION = 54;
export const E_MFDB_CORE_INDEX_OUT_OF_BOUNDS = 55;
export const E_MFDB_CORE_JOIN_FAILED = 56;
export const E_MFDB_CORE_DUPLICATE_ENTITY_NAME = 57;
export const E_MFDB_CORE_RECORD_COUNT_SYNC_FAILED = 58;
export const E_MFDB_CORE_NULL_MANIFEST = 59;
export const E_MFDB_CORE_ENTITY_NOT_IN_MANIFEST = 60;
export const E_MFDB_CORE_ARCHIVE_ERROR = 70;
export const E_MFDB_CORE_MOUNT_CONFLICT = 71;
export const E_MFDB_CORE_CREATE_FAILED = 72;
export const E_FIELD_INTEGRITY_MISMATCH = 80;
export const E_FORMAT_UNSUPPORTED = 81;
export const E_RECORD_NOT_FOUND = 82;
export const E_UPGRADE_VALIDATION_FAILED = 83;
export const E_DUPLICATE_FIELD_NAME = 84;
export const E_DUPLICATE_FIELD_UUID = 85;
export const E_NESTING_INVALID_CELL = 130;
export const E_NESTING_NOT_BEJSON = 131;
export const E_NESTING_DEPTH_EXCEEDED = 132;
export const E_NESTING_CACHE_MISS = 133;
export const E_NESTING_SCHEMA_MISMATCH = 134;
export const E_NESTING_CIRCULAR_REF = 135;
export const E_NESTING_VALIDATION_FAILED = 136;
export const E_NESTING_FIELD_MAP_FAILED = 137;
export const E_NESTING_QUERY_INVALID_PATH = 138;
export const E_NESTING_QUERY_EMPTY_PATH = 139;

export const E_SF_ENTITY_KEY_MISMATCH = 86;
export const E_SF_INVALID_ENTITY_NAME = 87;
export const E_SF_DUPLICATE_RECORD_UUID = 88;
export const E_SF_DEPRECATED_DB_REDIRECT = 89;
