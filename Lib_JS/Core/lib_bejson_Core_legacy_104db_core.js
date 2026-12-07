// @bejson:mod id=legacy_104db_core deps=bejson_core,bejson_errors,legacy_104db_validator
/**
 * Library:        lib_bejson_Core_legacy_104db_core.js
 * Family:         Core
 * Description:    Isolated Core engine for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
 * Format_Scope:   104db | 105db (isolated; deprecation-ready)
 * Version:        1.0.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  7d4f1b53-8c6e-4a04-cf5d-4b1e7a9c3d54
 */
'use strict';

const crypto = require('crypto');
const ERRORS = require('./lib_bejson_Core_bejson_errors');
const { SUPPORTED_DB_VERSIONS, db_validator_row_col, validate_db_document } = require('./lib_bejson_Core_legacy_104db_validator');

class DBCoreError extends Error {
    constructor(message, code = ERRORS.E_CORE_INVALID_OPERATION) {
        super(`[${code}] ${message}`);
        this.name = 'DBCoreError';
        this.code = code;
    }
}

function db_core_create_104db(recordTypes, fields, values = []) {
    return {
        Format: 'BEJSON',
        Format_Version: '104db',
        Format_Creator: 'Elton Boehnen',
        Records_Type: [...recordTypes],
        Fields: [...fields],
        Values: [...values],
    };
}

function db_core_get_field_map(doc) {
    const version = doc.Format_Version;
    if (!SUPPORTED_DB_VERSIONS.has(version)) throw new DBCoreError(`Unsupported DB version '${version}'.`, ERRORS.E_INVALID_VERSION);
    const is105 = version === '105db';
    const by_entity_name_row = {};
    for (const ent of doc.Records_Type) by_entity_name_row[ent] = {};
    const by_uuid = {};
    for (let i = 1; i < doc.Fields.length; i++) {
        const f = doc.Fields[i];
        const col = db_validator_row_col(version, i);
        const owners = Array.isArray(f.Record_Type_Parent) ? f.Record_Type_Parent : [f.Record_Type_Parent];
        for (const o of owners) {
            if (by_entity_name_row[o]) by_entity_name_row[o][f.name] = col;
        }
        if (is105 && f.field_uuid) by_uuid[f.field_uuid] = col;
    }
    return { format_version: version, by_entity_name_row, by_uuid, row_width: doc.Fields.length + (is105 ? 1 : 0) };
}

function db_core_add_record(doc, entity, record, opts = {}) {
    const fmap = db_core_get_field_map(doc);
    const cols = fmap.by_entity_name_row[entity];
    if (!cols) throw new DBCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    const row = new Array(fmap.row_width).fill(null);
    row[0] = entity;
    if (fmap.format_version === '105db') row[1] = opts.record_uuid || crypto.randomUUID();
    for (const [k, v] of Object.entries(record)) {
        if (cols[k] === undefined) throw new DBCoreError(`Unknown field '${k}' for '${entity}'.`, ERRORS.E_INVALID_FIELDS);
        row[cols[k]] = v;
    }
    doc.Values.push(row);
    return doc.Values.length - 1;
}

function db_core_get_records(doc, entity, predicate = null) {
    const fmap = db_core_get_field_map(doc);
    const cols = fmap.by_entity_name_row[entity];
    if (!cols) throw new DBCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    const is105 = fmap.format_version === '105db';
    const out = [];
    for (const row of doc.Values) {
        if (!row || row[0] !== entity) continue;
        const item = is105 ? { record_uuid: row[1] } : {};
        for (const [k, col] of Object.entries(cols)) item[k] = row[col];
        if (!predicate || predicate(item)) out.push(item);
    }
    return out;
}

function db_core_upgrade_to_105sf(doc) {
    const { validate_sf_document } = require('./lib_bejson_Core_sf_validator');
    const { sf_core_get_field_map } = require('./lib_bejson_Core_sf_core');
    const ver = doc && doc.Format_Version;
    if (ver === '104SF') {
        const res = validate_sf_document(doc);
        if (!res.valid) throw new DBCoreError('Invalid 104SF source.', ERRORS.E_UPGRADE_VALIDATION_FAILED);
        const out = { Format: 'BEJSON', Format_Version: '105SF', Format_Creator: 'Elton Boehnen', Records_Type: [...doc.Records_Type] };
        for (const ent of doc.Records_Type) {
            out[`Fields_${ent}`] = doc[`Fields_${ent}`].map(f => ({ ...f, field_uuid: crypto.randomUUID() }));
            out[`Values_${ent}`] = doc[`Values_${ent}`].map(r => [crypto.randomUUID(), ...r]);
        }
        sf_core_get_field_map(out);
        return out;
    }
    if (!SUPPORTED_DB_VERSIONS.has(ver)) throw new DBCoreError(`Unsupported source '${ver}'.`, ERRORS.E_FORMAT_UNSUPPORTED);
    const res = validate_db_document(doc);
    if (!res.valid) throw new DBCoreError(`Invalid ${ver} source.`, ERRORS.E_UPGRADE_VALIDATION_FAILED);
    const is105 = ver === '105db';
    const plan = {};
    for (const ent of doc.Records_Type) plan[ent] = [];
    for (let i = 1; i < doc.Fields.length; i++) {
        const f = doc.Fields[i];
        const owner = f.Record_Type_Parent;
        if (typeof owner === 'string' && plan[owner]) {
            const nf = { ...f };
            delete nf.Record_Type_Parent;
            if (!is105 || !nf.field_uuid) nf.field_uuid = crypto.randomUUID();
            plan[owner].push([db_validator_row_col(ver, i), nf]);
        }
    }
    const out = { Format: 'BEJSON', Format_Version: '105SF', Format_Creator: 'Elton Boehnen', Records_Type: [...doc.Records_Type] };
    for (const ent of doc.Records_Type) {
        out[`Fields_${ent}`] = plan[ent].map(([, nf]) => nf);
        out[`Values_${ent}`] = [];
    }
    for (const row of doc.Values) {
        const ent = row[0];
        const ru = is105 ? row[1] : crypto.randomUUID();
        out[`Values_${ent}`].push([ru, ...plan[ent].map(([col]) => row[col])]);
    }
    sf_core_get_field_map(out);
    return out;
}

module.exports = {
    DBCoreError,
    db_core_create_104db,
    db_core_get_field_map,
    db_core_add_record,
    db_core_get_records,
    db_core_upgrade_to_105sf,
};
