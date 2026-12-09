// @bejson:mod id=sf_validator deps=bejson_errors
/**
 * Library:        lib_bejson_Core_sf_validator.js
 * Family:         Core
 * Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) structural, UUIDv4,
 *                 and cross-entity FK referential integrity validator (4-way parity with PY/TS/SH).
 * Format_Scope:   104SF | 105SF
 * Version:        1.2.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  b16e0a06-3827-4e77-abb6-c448f766813c
 */
'use strict';

const fs = require('fs');
const ERRORS = require('./lib_bejson_Core_bejson_errors');

const HEADER_KEYS = new Set(['Format', 'Format_Version', 'Format_Creator', 'Records_Type']);
const IN_MEMORY_SF_KEYS = new Set(['_bejson_field_map', '_bejson_field_map_fp', '_bejson_txn_active', '_bejson_txn_dirty']);
const ALLOWED_TYPES = new Set(['string', 'integer', 'number', 'boolean', 'array', 'object']);
const ALLOWED_FK_ACTIONS = new Set(['restrict', 'cascade', 'null']);
const SUPPORTED_SF_VERSIONS = new Set(['104SF', '105SF']);
const ENTITY_NAME_RE = /^[A-Za-z][A-Za-z0-9_]*$/;
const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function _isValidUuid4(value) {
    return typeof value === 'string' && UUID_V4_RE.test(value.toLowerCase());
}

function _matchesType(value, expectedType) {
    if (value === null) return true;
    if (expectedType === 'string') return typeof value === 'string';
    if (expectedType === 'boolean') return typeof value === 'boolean';
    if (expectedType === 'integer') return typeof value === 'number' && Number.isInteger(value);
    if (expectedType === 'number') return typeof value === 'number' && Number.isFinite(value);
    if (expectedType === 'array') return Array.isArray(value);
    if (expectedType === 'object') return typeof value === 'object' && value !== null && !Array.isArray(value);
    return false;
}

function validate_sf_document(doc, opts = {}) {
    const persisted = Boolean(opts.persisted);
    const strict_fk = opts.strict_fk !== undefined ? Boolean(opts.strict_fk) : true;
    const errors = [];
    const addErr = (code, message, extra = {}) => errors.push({ code, message, ...extra });

    if (typeof doc !== 'object' || doc === null || Array.isArray(doc)) {
        addErr(ERRORS.E_INVALID_JSON, 'Root document must be a JSON object.');
        return { valid: false, is_valid: false, format_version: null, errors };
    }

    if (doc.Format !== 'BEJSON') addErr(ERRORS.E_INVALID_FORMAT, "Format must strictly equal 'BEJSON'.");
    if (doc.Format_Creator !== 'Elton Boehnen') addErr(ERRORS.E_INVALID_FORMAT_CREATOR, "Format_Creator must strictly equal 'Elton Boehnen'.");

    const version = doc.Format_Version;
    if (!SUPPORTED_SF_VERSIONS.has(version)) {
        addErr(ERRORS.E_INVALID_VERSION, `SF validator requires Format_Version 104SF or 105SF, got '${version}'.`);
        return { valid: false, is_valid: false, format_version: version || null, errors };
    }
    const is105 = version === '105SF';

    const recordsType = doc.Records_Type;
    if (!Array.isArray(recordsType) || recordsType.length < 2) {
        addErr(ERRORS.E_INVALID_RECORDS_TYPE, `${version} Records_Type must list at least 2 entities.`);
        return { valid: false, is_valid: false, format_version: version, errors };
    }

    const seenEntities = new Set();
    for (const ent of recordsType) {
        if (typeof ent !== 'string' || !ENTITY_NAME_RE.test(ent)) {
            addErr(ERRORS.E_SF_INVALID_ENTITY_NAME, `Invalid entity identifier '${ent}' in Records_Type.`);
        } else if (seenEntities.has(ent)) {
            addErr(ERRORS.E_SF_INVALID_ENTITY_NAME, `Duplicate entity '${ent}' in Records_Type.`);
        } else {
            seenEntities.add(ent);
        }
    }
    if (errors.length > 0) return { valid: false, is_valid: false, format_version: version, errors };

    // Exact 4 + 2N top-level key contract
    const expectedKeys = new Set(HEADER_KEYS);
    for (const ent of recordsType) {
        expectedKeys.add(`Fields_${ent}`);
        expectedKeys.add(`Values_${ent}`);
    }
    const actualKeys = new Set(Object.keys(doc).filter(k => persisted || !IN_MEMORY_SF_KEYS.has(k)));
    const missing = [...expectedKeys].filter(k => !actualKeys.has(k)).sort();
    const extra = [...actualKeys].filter(k => !expectedKeys.has(k)).sort();
    if (missing.length) addErr(ERRORS.E_SF_ENTITY_KEY_MISMATCH, `Missing required keys: ${missing.join(', ')}`);
    if (extra.length) addErr(ERRORS.E_SF_ENTITY_KEY_MISMATCH, `Unexpected top-level keys forbidden in ${version}: ${extra.join(', ')}`);
    if (missing.length) return { valid: false, is_valid: false, format_version: version, errors };

    // Validate Fields_<ENTITY>
    const seenFieldUuids = new Set();
    const entitySpecs = Object.create(null);
    for (const ent of recordsType) {
        const rawFields = doc[`Fields_${ent}`];
        if (!Array.isArray(rawFields) || rawFields.length === 0) {
            addErr(ERRORS.E_INVALID_FIELDS, `Fields_${ent} must be a non-empty list.`, { entity: ent });
            continue;
        }
        const seenNames = new Set();
        const specs = [];
        for (let idx = 0; idx < rawFields.length; idx++) {
            const fDef = rawFields[idx];
            if (typeof fDef !== 'object' || fDef === null || Array.isArray(fDef)) {
                addErr(ERRORS.E_INVALID_FIELDS, `Fields_${ent}[${idx}] must be an object.`, { entity: ent });
                continue;
            }
            const fName = fDef.name;
            const fType = fDef.type;
            if (typeof fName !== 'string' || !fName || fName.startsWith('_')) {
                addErr(ERRORS.E_RESERVED_KEY_COLLISION, `Invalid or reserved '_' field name at Fields_${ent}[${idx}].`, { entity: ent, field_name: String(fName) });
                continue;
            }
            if (is105 && fName === 'record_uuid') {
                addErr(ERRORS.E_RESERVED_KEY_COLLISION, `Field 'record_uuid' is implicit at row[0] and forbidden in Fields_${ent}.`, { entity: ent, field_name: fName });
                continue;
            }
            if (seenNames.has(fName)) {
                addErr(is105 ? ERRORS.E_DUPLICATE_FIELD_NAME : ERRORS.E_INVALID_FIELDS, `Duplicate field '${fName}' in Fields_${ent}.`, { entity: ent, field_name: fName });
            } else {
                seenNames.add(fName);
            }
            if (!ALLOWED_TYPES.has(fType)) {
                addErr(ERRORS.E_INVALID_FIELDS, `Unsupported type '${fType}' on '${ent}.${fName}'.`, { entity: ent, field_name: fName });
            }

            let fkTarget = null;
            if (!is105) {
                if (fDef.field_uuid !== undefined && fDef.field_uuid !== null) {
                    addErr(ERRORS.E_INVALID_FIELDS, `104SF field '${ent}.${fName}' forbids 105SF-only 'field_uuid'.`, { entity: ent, field_name: fName });
                }
                if ((fDef.fk_target_entity !== undefined && fDef.fk_target_entity !== null) || (fDef.fk_on_delete !== undefined && fDef.fk_on_delete !== null)) {
                    addErr(ERRORS.E_MFDB_FK_INVALID_ON_DELETE, `104SF field '${ent}.${fName}' forbids 105SF-only FK metadata.`, { entity: ent, field_name: fName });
                }
            }
            if (is105) {
                const fUuid = fDef.field_uuid;
                if (!_isValidUuid4(fUuid)) {
                    addErr(ERRORS.E_FIELD_INTEGRITY_MISMATCH, `Field '${ent}.${fName}' missing valid UUIDv4 field_uuid.`, { entity: ent, field_name: fName });
                } else if (seenFieldUuids.has(fUuid)) {
                    addErr(ERRORS.E_DUPLICATE_FIELD_UUID, `Duplicate document-wide field_uuid '${fUuid}' on '${ent}.${fName}'.`, { entity: ent, field_name: fName });
                } else {
                    seenFieldUuids.add(fUuid);
                }

                fkTarget = fDef.fk_target_entity !== undefined ? fDef.fk_target_entity : null;
                const fkAction = fDef.fk_on_delete !== undefined ? fDef.fk_on_delete : null;
                if (fkTarget !== null) {
                    if (!seenEntities.has(fkTarget)) {
                        addErr(ERRORS.E_MFDB_FK_TARGET_ENTITY_UNKNOWN, `FK target '${fkTarget}' on '${ent}.${fName}' not in Records_Type.`, { entity: ent, field_name: fName });
                    }
                    if (fType !== 'string') {
                        addErr(ERRORS.E_MFDB_FK_INVALID_ON_DELETE, `FK field '${ent}.${fName}' must have type 'string'.`, { entity: ent, field_name: fName });
                    }
                    if (!ALLOWED_FK_ACTIONS.has(fkAction)) {
                        addErr(ERRORS.E_MFDB_FK_INVALID_ON_DELETE, `FK field '${ent}.${fName}' invalid fk_on_delete '${fkAction}'.`, { entity: ent, field_name: fName });
                    }
                } else if (fkAction !== null) {
                    addErr(ERRORS.E_MFDB_FK_INVALID_ON_DELETE, `Field '${ent}.${fName}' declares fk_on_delete without fk_target_entity.`, { entity: ent, field_name: fName });
                }
            }
            specs.push([fName, String(fType), fkTarget]);
        }
        entitySpecs[ent] = specs;
    }

    // Validate Values_<ENTITY>
    const seenRecordUuids = new Set();
    const recordUuidsByEntity = Object.create(null);
    for (const ent of recordsType) recordUuidsByEntity[ent] = new Set();
    const fkChecks = [];
    const rowOffset = is105 ? 1 : 0;

    for (const ent of recordsType) {
        const rawValues = doc[`Values_${ent}`];
        if (!Array.isArray(rawValues)) {
            addErr(ERRORS.E_INVALID_VALUES, `Values_${ent} must be a 2D list.`, { entity: ent });
            continue;
        }
        const specs = entitySpecs[ent] || [];
        const expectedWidth = specs.length + rowOffset;

        for (let rowIdx = 0; rowIdx < rawValues.length; rowIdx++) {
            const row = rawValues[rowIdx];
            if (!Array.isArray(row)) {
                addErr(ERRORS.E_INVALID_VALUES, `Values_${ent}[${rowIdx}] must be a list.`, { entity: ent, row: rowIdx });
                continue;
            }
            if (row.length !== expectedWidth) {
                addErr(ERRORS.E_RECORD_LENGTH_MISMATCH, `Values_${ent}[${rowIdx}] length ${row.length} != expected ${expectedWidth}.`, { entity: ent, row: rowIdx });
                continue;
            }
            if (is105) {
                const recUuid = row[0];
                if (!_isValidUuid4(recUuid)) {
                    addErr(ERRORS.E_RECORD_NOT_FOUND, `Values_${ent}[${rowIdx}][0] invalid UUIDv4 record_uuid.`, { entity: ent, row: rowIdx });
                } else if (seenRecordUuids.has(recUuid)) {
                    addErr(ERRORS.E_SF_DUPLICATE_RECORD_UUID, `Duplicate document-wide record_uuid '${recUuid}' at Values_${ent}[${rowIdx}].`, { entity: ent, row: rowIdx });
                } else {
                    seenRecordUuids.add(recUuid);
                    recordUuidsByEntity[ent].add(recUuid);
                }
            }
            for (let colOffset = 0; colOffset < specs.length; colOffset++) {
                const [fName, fType, fkTarget] = specs[colOffset];
                const cell = row[colOffset + rowOffset];
                if (!_matchesType(cell, fType)) {
                    addErr(ERRORS.E_TYPE_MISMATCH, `Values_${ent}[${rowIdx}] field '${fName}' expected ${fType}.`, { entity: ent, row: rowIdx, field_name: fName });
                } else if (is105 && strict_fk && fkTarget !== null && cell !== null) {
                    fkChecks.push([ent, rowIdx, fName, fkTarget, cell]);
                }
            }
        }
    }

    if (is105 && strict_fk) {
        for (const [ent, rowIdx, fName, targetEnt, targetUuid] of fkChecks) {
            if (recordUuidsByEntity[targetEnt] && !recordUuidsByEntity[targetEnt].has(targetUuid)) {
                addErr(ERRORS.E_MFDB_FK_UNRESOLVED, `Dangling FK at Values_${ent}[${rowIdx}].${fName}: '${targetUuid}' not found in '${targetEnt}'.`, { entity: ent, row: rowIdx, field_name: fName });
            }
        }
    }

    return { valid: errors.length === 0, is_valid: errors.length === 0, format_version: version, errors };
}

function validate_sf_file(filePath, opts = {}) {
    let doc;
    try {
        doc = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    } catch (err) {
        return { valid: false, is_valid: false, format_version: null, errors: [{ code: ERRORS.E_INVALID_JSON, message: `Read/parse error: ${err.message}` }] };
    }
    return validate_sf_document(doc, { ...opts, persisted: true });
}

function sf_validator_check_referential_integrity(doc) {
    if (!doc || typeof doc !== 'object' || doc.Format_Version !== '105SF') return [];
    const res = validate_sf_document(doc, { strict_fk: true });
    const fkCodes = new Set([ERRORS.E_MFDB_FK_TARGET_ENTITY_UNKNOWN, ERRORS.E_MFDB_FK_INVALID_ON_DELETE, ERRORS.E_MFDB_FK_UNRESOLVED]);
    return res.errors.filter(e => fkCodes.has(e.code));
}

module.exports = {
    HEADER_KEYS,
    IN_MEMORY_SF_KEYS,
    ALLOWED_TYPES,
    ALLOWED_FK_ACTIONS,
    SUPPORTED_SF_VERSIONS,
    ENTITY_NAME_RE,
    _isValidUuid4,
    _matchesType,
    validate_sf_document,
    validate_sf_file,
    sf_validator_check_referential_integrity,
    sf_validator_validate_document: validate_sf_document,
    sf_validator_validate_file: validate_sf_file,
};
