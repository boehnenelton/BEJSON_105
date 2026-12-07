// @bejson:mod id=legacy_104db_validator deps=bejson_errors,bejson_validator
/**
 * Library:        lib_bejson_Core_legacy_104db_validator.js
 * Family:         Core
 * Description:    Isolated validator for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
 * Format_Scope:   104db | 105db (isolated; deprecation-ready)
 * Version:        1.0.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  6c3e0a42-7b5d-4f93-be4c-3a0d6f8b2c43
 */
'use strict';

const fs = require('fs');
const ERRORS = require('./lib_bejson_Core_bejson_errors');

const MANDATORY_KEYS = new Set(['Format', 'Format_Version', 'Format_Creator', 'Records_Type', 'Fields', 'Values']);
const ALLOWED_TYPES = new Set(['string', 'integer', 'number', 'boolean', 'array', 'object']);
const SUPPORTED_DB_VERSIONS = new Set(['104db', '105db']);

function db_validator_row_col(version, fieldIdx) {
    if (version === '105db') return fieldIdx === 0 ? 0 : fieldIdx + 1;
    return fieldIdx;
}

function _matchesType(val, fType) {
    if (val === null) return true;
    if (fType === 'string') return typeof val === 'string';
    if (fType === 'boolean') return typeof val === 'boolean';
    if (fType === 'integer') return typeof val === 'number' && Number.isInteger(val);
    if (fType === 'number') return typeof val === 'number' && Number.isFinite(val);
    if (fType === 'array') return Array.isArray(val);
    if (fType === 'object') return typeof val === 'object' && val !== null && !Array.isArray(val);
    return false;
}

function validate_db_document(doc, opts = {}) {
    const errors = [];
    const addErr = (code, message) => errors.push({ code, message });
    if (typeof doc !== 'object' || doc === null || Array.isArray(doc)) {
        addErr(ERRORS.E_INVALID_JSON, 'Root document must be a JSON object.');
        return { valid: false, is_valid: false, format_version: null, errors };
    }
    const version = doc.Format_Version;
    if (!SUPPORTED_DB_VERSIONS.has(version)) {
        addErr(ERRORS.E_INVALID_VERSION, `DB validator only supports 104db/105db, got '${version}'.`);
        return { valid: false, is_valid: false, format_version: version || null, errors };
    }
    if (doc.Format !== 'BEJSON') addErr(ERRORS.E_INVALID_FORMAT, "Format must equal 'BEJSON'.");
    if (doc.Format_Creator !== 'Elton Boehnen') addErr(ERRORS.E_INVALID_FORMAT_CREATOR, "Format_Creator must equal 'Elton Boehnen'.");

    for (const k of MANDATORY_KEYS) {
        if (!(k in doc)) addErr(ERRORS.E_MISSING_MANDATORY_KEY, `Missing mandatory key '${k}'.`);
    }
    for (const k of Object.keys(doc)) {
        if (!MANDATORY_KEYS.has(k) && k !== 'Parent_Hierarchy' && !k.startsWith('_')) {
            addErr(ERRORS.E_RESERVED_KEY_COLLISION, `Custom key '${k}' forbidden in ${version}.`);
        }
    }
    if (!Array.isArray(doc.Records_Type) || doc.Records_Type.length < 2) {
        addErr(ERRORS.E_INVALID_RECORDS_TYPE, `${version} requires 2+ Records_Type.`);
        return { valid: false, is_valid: false, format_version: version, errors };
    }
    const entitySet = new Set(doc.Records_Type);
    const is105 = version === '105db';
    const fields = doc.Fields;
    if (!Array.isArray(fields) || fields.length === 0 || fields[0].name !== 'Record_Type_Parent') {
        addErr(ERRORS.E_INVALID_RECORD_TYPE_PARENT, `${version} Fields[0] must be 'Record_Type_Parent'.`);
        return { valid: false, is_valid: false, format_version: version, errors };
    }

    const seenNames = new Set();
    const seenFieldUuids = new Set();
    for (let i = 0; i < fields.length; i++) {
        const f = fields[i];
        if (!f || typeof f.name !== 'string' || !f.name) {
            addErr(ERRORS.E_INVALID_FIELDS, `Invalid field at index ${i}.`);
            continue;
        }
        if (seenNames.has(f.name)) addErr(is105 ? ERRORS.E_DUPLICATE_FIELD_NAME : ERRORS.E_INVALID_FIELDS, `Duplicate field '${f.name}'.`);
        seenNames.add(f.name);
        if (!ALLOWED_TYPES.has(f.type)) addErr(ERRORS.E_INVALID_FIELDS, `Invalid type '${f.type}' on '${f.name}'.`);
        if (i > 0) {
            const p = f.Record_Type_Parent;
            const ok = (typeof p === 'string' && entitySet.has(p)) || (Array.isArray(p) && p.length > 0 && p.every(x => entitySet.has(x)));
            if (!ok) addErr(ERRORS.E_INVALID_RECORD_TYPE_PARENT, `Field '${f.name}' invalid Record_Type_Parent.`);
        }
        if (is105) {
            if (typeof f.field_uuid !== 'string' || !f.field_uuid) addErr(ERRORS.E_FIELD_INTEGRITY_MISMATCH, `Missing field_uuid on '${f.name}'.`);
            else if (seenFieldUuids.has(f.field_uuid)) addErr(ERRORS.E_DUPLICATE_FIELD_UUID, `Duplicate field_uuid '${f.field_uuid}'.`);
            else seenFieldUuids.add(f.field_uuid);
        }
    }

    const expectedLen = fields.length + (is105 ? 1 : 0);
    const seenRecUuids = new Set();
    for (let r = 0; r < (doc.Values || []).length; r++) {
        const row = doc.Values[r];
        if (!Array.isArray(row) || row.length !== expectedLen) {
            addErr(ERRORS.E_RECORD_LENGTH_MISMATCH, `Row ${r} length mismatch.`);
            continue;
        }
        if (!entitySet.has(row[0])) addErr(ERRORS.E_INVALID_RECORD_TYPE_PARENT, `Row ${r} invalid discriminator '${row[0]}'.`);
        if (is105) {
            if (typeof row[1] !== 'string' || !row[1]) addErr(ERRORS.E_RECORD_NOT_FOUND, `Row ${r} missing record_uuid.`);
            else if (seenRecUuids.has(row[1])) addErr(ERRORS.E_INVALID_VALUES, `Row ${r} duplicate record_uuid.`);
            else seenRecUuids.add(row[1]);
        }
        for (let fi = 0; fi < fields.length; fi++) {
            const col = db_validator_row_col(version, fi);
            if (!_matchesType(row[col], fields[fi].type)) addErr(ERRORS.E_TYPE_MISMATCH, `Row ${r} col ${col} type mismatch.`);
        }
    }

    return { valid: errors.length === 0, is_valid: errors.length === 0, format_version: version, errors };
}

function validate_db_file(filePath) {
    try {
        return validate_db_document(JSON.parse(fs.readFileSync(filePath, 'utf8')));
    } catch (err) {
        return { valid: false, is_valid: false, format_version: null, errors: [{ code: ERRORS.E_INVALID_JSON, message: err.message }] };
    }
}

module.exports = {
    SUPPORTED_DB_VERSIONS,
    db_validator_row_col,
    validate_db_document,
    validate_db_file,
};
