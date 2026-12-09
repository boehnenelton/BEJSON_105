// @bejson:mod id=sf_core deps=bejson_core,bejson_errors,sf_validator
/**
 * Library:        lib_bejson_Core_sf_core.js
 * Family:         Core
 * Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) relational engine for JavaScript.
 *                 Self-maintaining in-memory _bejson_field_map cache, live FK checks, and atomic
 *                 in-memory FK cascades (restrict / cascade / null) with cycle breaking.
 * Format_Scope:   104SF | 105SF
 * Version:        1.2.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  cd718a06-ad1e-412f-80a4-f0bd60fcb803
 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const ERRORS = require('./lib_bejson_Core_bejson_errors');
const {
    ALLOWED_TYPES,
    ALLOWED_FK_ACTIONS,
    SUPPORTED_SF_VERSIONS,
    ENTITY_NAME_RE,
    _isValidUuid4,
    _matchesType,
    validate_sf_document,
} = require('./lib_bejson_Core_sf_validator');

const SF_FIELD_MAP_CACHE_KEY = '_bejson_field_map';

class SFCoreError extends Error {
    constructor(message, code = ERRORS.E_CORE_INVALID_OPERATION) {
        super(`[${code}] ${message}`);
        this.name = 'SFCoreError';
        this.code = code;
    }
}

class SFCascadeCycleError extends SFCoreError {
    constructor(message) {
        super(message, ERRORS.E_MFDB_FK_CASCADE_CYCLE);
        this.name = 'SFCascadeCycleError';
    }
}

function _uuid4() {
    return crypto.randomUUID();
}

function sf_core_serialize(doc) {
    const out = {};
    for (const [k, v] of Object.entries(doc)) {
        if (!k.startsWith('_') && !k.startsWith('*')) out[k] = v;
    }
    return out;
}

function _sfFieldsFingerprint(doc) {
    const entities = Array.isArray(doc.Records_Type) ? doc.Records_Type : [];
    const parts = [doc.Format_Version || ''];
    for (const ent of entities) {
        const fields = Array.isArray(doc[`Fields_${ent}`]) ? doc[`Fields_${ent}`] : [];
        const sig = fields.map(f => `${f && f.name}|${f && f.field_uuid}|${f && f.fk_target_entity}|${f && f.fk_on_delete}`).join(',');
        parts.push(`${ent}:${sig}`);
    }
    return parts.join(';');
}

function _isValidCache(cached) {
    return Boolean(cached && typeof cached === 'object' && cached.by_entity && cached.by_uuid && cached.reverse_fks && typeof cached.fingerprint === 'string');
}

function _buildFieldMap(doc) {
    const version = doc.Format_Version;
    if (!SUPPORTED_SF_VERSIONS.has(version)) {
        throw new SFCoreError(`Expected 104SF or 105SF, got '${version}'.`, ERRORS.E_INVALID_VERSION);
    }
    const is105 = version === '105SF';
    const rowOffset = is105 ? 1 : 0;
    const entities = doc.Records_Type;

    const by_entity = Object.create(null);
    const by_uuid = Object.create(null);
    const reverse_fks = Object.create(null);
    for (const ent of entities) reverse_fks[ent] = [];

    for (const ent of entities) {
        const fields = doc[`Fields_${ent}`];
        const by_name_row = Object.create(null);
        const by_col_type = Object.create(null);
        const ent_by_uuid = Object.create(null);
        const fk_fields = Object.create(null);
        for (let idx = 0; idx < fields.length; idx++) {
            const fDef = fields[idx];
            const rowCol = idx + rowOffset;
            by_name_row[fDef.name] = rowCol;
            by_col_type[rowCol] = fDef.type;
            if (is105) {
                ent_by_uuid[fDef.field_uuid] = rowCol;
                by_uuid[fDef.field_uuid] = [ent, rowCol];
                if (fDef.fk_target_entity !== undefined && fDef.fk_target_entity !== null) {
                    fk_fields[rowCol] = [fDef.fk_target_entity, fDef.fk_on_delete];
                    if (!reverse_fks[fDef.fk_target_entity]) reverse_fks[fDef.fk_target_entity] = [];
                    reverse_fks[fDef.fk_target_entity].push([ent, rowCol, fDef.fk_on_delete, fDef.name]);
                }
            }
        }
        by_entity[ent] = { by_name_row, by_col_type, by_uuid: ent_by_uuid, row_width: fields.length + rowOffset, fk_fields };
    }
    return { format_version: version, by_entity, by_uuid, reverse_fks, fingerprint: _sfFieldsFingerprint(doc) };
}

function sf_core_get_field_map(doc) {
    const cached = doc[SF_FIELD_MAP_CACHE_KEY];
    if (_isValidCache(cached) && cached.fingerprint === _sfFieldsFingerprint(doc)) {
        return cached;
    }
    const rebuilt = _buildFieldMap(doc);
    doc[SF_FIELD_MAP_CACHE_KEY] = rebuilt;
    return rebuilt;
}

function sf_core_field_map_is_fresh(doc, fieldMap = null) {
    const target = fieldMap || doc[SF_FIELD_MAP_CACHE_KEY];
    return _isValidCache(target) && target.fingerprint === _sfFieldsFingerprint(doc);
}

function sf_core_define_field(name, fieldType, opts = {}) {
    const fmt = opts.format_version || '105SF';
    if (!SUPPORTED_SF_VERSIONS.has(fmt)) throw new SFCoreError(`Unsupported SF version '${fmt}'.`, ERRORS.E_INVALID_VERSION);
    if (!name || name.startsWith('_') || (fmt === '105SF' && name === 'record_uuid')) {
        throw new SFCoreError(`Invalid or reserved field name '${name}'.`, ERRORS.E_RESERVED_KEY_COLLISION);
    }
    if (!ALLOWED_TYPES.has(fieldType)) throw new SFCoreError(`Unsupported field type '${fieldType}'.`, ERRORS.E_INVALID_FIELDS);
    const spec = { name, type: fieldType };
    if (fmt === '104SF') {
        if (opts.field_uuid !== undefined && opts.field_uuid !== null) {
            throw new SFCoreError("104SF fields forbid 'field_uuid'.", ERRORS.E_INVALID_FIELDS);
        }
        if ((opts.fk_target_entity !== undefined && opts.fk_target_entity !== null) || (opts.fk_on_delete !== undefined && opts.fk_on_delete !== null)) {
            throw new SFCoreError("104SF fields forbid FK metadata.", ERRORS.E_MFDB_FK_INVALID_ON_DELETE);
        }
        return spec;
    }
    if (opts.field_uuid !== undefined && opts.field_uuid !== null && !_isValidUuid4(opts.field_uuid)) {
        throw new SFCoreError(`Invalid UUIDv4 field_uuid '${opts.field_uuid}'.`, ERRORS.E_FIELD_INTEGRITY_MISMATCH);
    }
    spec.field_uuid = opts.field_uuid || _uuid4();
    if (opts.fk_target_entity !== undefined && opts.fk_target_entity !== null) {
        if (fieldType !== 'string') throw new SFCoreError(`FK field '${name}' must have type 'string'.`, ERRORS.E_MFDB_FK_INVALID_ON_DELETE);
        const action = opts.fk_on_delete || 'restrict';
        if (!ALLOWED_FK_ACTIONS.has(action)) throw new SFCoreError(`Invalid fk_on_delete '${action}'.`, ERRORS.E_MFDB_FK_INVALID_ON_DELETE);
        spec.fk_target_entity = opts.fk_target_entity;
        spec.fk_on_delete = action;
    } else if (opts.fk_on_delete !== undefined && opts.fk_on_delete !== null) {
        throw new SFCoreError(`Field '${name}' declares fk_on_delete without fk_target_entity.`, ERRORS.E_MFDB_FK_INVALID_ON_DELETE);
    }
    return spec;
}

function sf_core_create_document(entities, opts = {}) {
    const fmt = opts.format_version || '105SF';
    const validate = opts.validate !== undefined ? Boolean(opts.validate) : true;
    const entityNames = Object.keys(entities);
    if (!SUPPORTED_SF_VERSIONS.has(fmt)) throw new SFCoreError(`Unsupported SF version '${fmt}'.`, ERRORS.E_INVALID_VERSION);
    if (entityNames.length < 2) throw new SFCoreError(`${fmt} requires at least 2 entities.`, ERRORS.E_INVALID_RECORDS_TYPE);
    for (const ent of entityNames) {
        if (!ENTITY_NAME_RE.test(ent)) throw new SFCoreError(`Invalid entity identifier '${ent}'.`, ERRORS.E_SF_INVALID_ENTITY_NAME);
    }
    const doc = { Format: 'BEJSON', Format_Version: fmt, Format_Creator: 'Elton Boehnen', Records_Type: entityNames };
    for (const ent of entityNames) {
        doc[`Fields_${ent}`] = entities[ent].map(f => (f && typeof f === 'object' ? { ...f } : f));
        doc[`Values_${ent}`] = [];
    }
    if (validate) {
        const res = validate_sf_document(doc);
        if (!res.valid) throw new SFCoreError(`Invalid ${fmt} document: ${res.errors.map(e => e.message).join('; ')}`, res.errors[0].code);
    }
    sf_core_get_field_map(doc); // born warm
    return doc;
}

function _getUuidIndex(doc, fmap) {
    const entities = doc.Records_Type;
    const countsKey = entities.map(e => doc[`Values_${e}`].length).join(',');
    const idx = fmap._uuid_index;
    if (idx && idx.countsKey === countsKey) return idx;
    const byEntity = Object.create(null);
    const allUuids = new Set();
    for (const ent of entities) {
        const s = new Set();
        for (const r of doc[`Values_${ent}`]) {
            if (r && r.length) {
                s.add(r[0]);
                allUuids.add(r[0]);
            }
        }
        byEntity[ent] = s;
    }
    const built = { countsKey, byEntity, allUuids };
    fmap._uuid_index = built;
    return built;
}

function _entityUuidSet(doc, entity, fmap = null) {
    if (fmap && fmap.format_version === '105SF') return _getUuidIndex(doc, fmap).byEntity[entity] || new Set();
    return new Set(doc[`Values_${entity}`].filter(r => r && r.length).map(r => r[0]));
}

function sf_core_add_record(doc, entity, record, opts = {}) {
    const fmap = sf_core_get_field_map(doc);
    const entMeta = fmap.by_entity[entity];
    if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    const enforceFk = opts.enforce_fk !== undefined ? Boolean(opts.enforce_fk) : true;

    for (const k of Object.keys(record)) {
        if (entMeta.by_name_row[k] === undefined) throw new SFCoreError(`Unknown field '${k}' for '${entity}'.`, ERRORS.E_INVALID_FIELDS);
    }
    const is105 = fmap.format_version === '105SF';
    const row = new Array(entMeta.row_width).fill(null);
    let recId = null;
    let uuidIdx = null;
    if (is105) {
        if (opts.record_uuid !== undefined && opts.record_uuid !== null && !_isValidUuid4(opts.record_uuid)) {
            throw new SFCoreError(`Invalid UUIDv4 record_uuid '${opts.record_uuid}'.`, ERRORS.E_RECORD_NOT_FOUND);
        }
        recId = opts.record_uuid || _uuid4();
        uuidIdx = _getUuidIndex(doc, fmap);
        if (uuidIdx.allUuids.has(recId)) throw new SFCoreError(`Duplicate document-wide record_uuid '${recId}'.`, ERRORS.E_SF_DUPLICATE_RECORD_UUID);
        row[0] = recId;
    }
    for (const [k, v] of Object.entries(record)) {
        const colIdx = entMeta.by_name_row[k];
        const expectedType = entMeta.by_col_type[colIdx];
        if (!_matchesType(v, expectedType)) {
            throw new SFCoreError(`Type mismatch on '${entity}.${k}': expected ${expectedType}.`, ERRORS.E_TYPE_MISMATCH);
        }
        if (is105 && enforceFk && entMeta.fk_fields[colIdx] && v !== null) {
            const [targetEnt] = entMeta.fk_fields[colIdx];
            if (!(uuidIdx.byEntity[targetEnt] && uuidIdx.byEntity[targetEnt].has(v))) {
                throw new SFCoreError(`Dangling FK on '${entity}.${k}': '${v}' not found in '${targetEnt}'.`, ERRORS.E_MFDB_FK_UNRESOLVED);
            }
        }
        row[colIdx] = v;
    }
    doc[`Values_${entity}`].push(row);
    if (is105 && uuidIdx && recId) {
        uuidIdx.allUuids.add(recId);
        uuidIdx.byEntity[entity].add(recId);
        uuidIdx.countsKey = doc.Records_Type.map(e => doc[`Values_${e}`].length).join(',');
    }
    return is105 ? recId : doc[`Values_${entity}`].length - 1;
}

function sf_core_get_records(doc, entity, predicate = null) {
    const fmap = sf_core_get_field_map(doc);
    const entMeta = fmap.by_entity[entity];
    if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    const is105 = fmap.format_version === '105SF';
    const out = [];
    for (const row of doc[`Values_${entity}`]) {
        const item = is105 ? { record_uuid: row[0] } : {};
        for (const [colName, colIdx] of Object.entries(entMeta.by_name_row)) item[colName] = row[colIdx];
        if (!predicate || predicate(item)) out.push(item);
    }
    return out;
}

function sf_core_get_by_uuid(doc, entity, recordUuid) {
    const fmap = sf_core_get_field_map(doc);
    if (fmap.format_version !== '105SF') throw new SFCoreError("sf_core_get_by_uuid requires '105SF'.", ERRORS.E_INVALID_VERSION);
    const entMeta = fmap.by_entity[entity];
    if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    for (const row of doc[`Values_${entity}`]) {
        if (row[0] === recordUuid) {
            const item = { record_uuid: row[0] };
            for (const [colName, colIdx] of Object.entries(entMeta.by_name_row)) item[colName] = row[colIdx];
            return item;
        }
    }
    return null;
}

function sf_core_update_record(doc, entity, recordUuid, updates, opts = {}) {
    const fmap = sf_core_get_field_map(doc);
    if (fmap.format_version !== '105SF') throw new SFCoreError("sf_core_update_record requires '105SF'.", ERRORS.E_INVALID_VERSION);
    const entMeta = fmap.by_entity[entity];
    if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    const enforceFk = opts.enforce_fk !== undefined ? Boolean(opts.enforce_fk) : true;

    const uuidIdx = enforceFk ? _getUuidIndex(doc, fmap) : null;
    for (const [k, v] of Object.entries(updates)) {
        const colIdx = entMeta.by_name_row[k];
        if (colIdx === undefined) throw new SFCoreError(`Unknown field '${k}' for '${entity}'.`, ERRORS.E_INVALID_FIELDS);
        const expectedType = entMeta.by_col_type[colIdx];
        if (!_matchesType(v, expectedType)) {
            throw new SFCoreError(`Type mismatch on '${entity}.${k}': expected ${expectedType}.`, ERRORS.E_TYPE_MISMATCH);
        }
        if (enforceFk && entMeta.fk_fields[colIdx] && v !== null) {
            const [targetEnt] = entMeta.fk_fields[colIdx];
            if (!(uuidIdx.byEntity[targetEnt] && uuidIdx.byEntity[targetEnt].has(v))) {
                throw new SFCoreError(`Dangling FK on '${entity}.${k}': '${v}' not found in '${targetEnt}'.`, ERRORS.E_MFDB_FK_UNRESOLVED);
            }
        }
    }
    for (const row of doc[`Values_${entity}`]) {
        if (row[0] === recordUuid) {
            for (const [k, v] of Object.entries(updates)) row[entMeta.by_name_row[k]] = v;
            return true;
        }
    }
    return false;
}

function sf_core_delete_record(doc, entity, recordUuid) {
    const fmap = sf_core_get_field_map(doc);
    if (fmap.format_version !== '105SF') throw new SFCoreError("sf_core_delete_record requires '105SF'.", ERRORS.E_INVALID_VERSION);
    if (!fmap.by_entity[entity]) throw new SFCoreError(`Unknown entity '${entity}'.`, ERRORS.E_INVALID_RECORDS_TYPE);
    if (!_entityUuidSet(doc, entity, fmap).has(recordUuid)) throw new SFCoreError(`Record '${recordUuid}' not found in '${entity}'.`, ERRORS.E_RECORD_NOT_FOUND);

    const keyOf = (e, u) => `${e}\u0000${u}`;
    const toDelete = new Map();
    const toNullify = [];
    const pendingRestricts = [];
    const visiting = new Set();

    // Build reverse FK lookup index for O(1) child lookup
    const revRowsByEdge = new Map();
    for (const edges of Object.values(fmap.reverse_fks)) {
        for (const [childEnt, colIdx] of edges) {
            const edgeKey = `${childEnt}\u0000${colIdx}`;
            if (!revRowsByEdge.has(edgeKey)) {
                const idxMap = new Map();
                for (const crow of doc[`Values_${childEnt}`]) {
                    const fkVal = crow[colIdx];
                    if (fkVal !== null && fkVal !== undefined) {
                        if (!idxMap.has(fkVal)) idxMap.set(fkVal, []);
                        idxMap.get(fkVal).push(crow[0]);
                    }
                }
                revRowsByEdge.set(edgeKey, idxMap);
            }
        }
    }

    // Iterative DFS with ENTER(0) / EXIT(1) frames
    const stack = [[0, entity, recordUuid]];
    while (stack.length > 0) {
        const [phase, curEnt, curUuid] = stack.pop();
        const k = keyOf(curEnt, curUuid);
        if (phase === 1) {
            visiting.delete(k);
            continue;
        }
        if (visiting.has(k)) throw new SFCascadeCycleError(`FK cascade cycle detected involving (${curEnt}, ${curUuid}).`);
        if (toDelete.has(k)) continue;
        visiting.add(k);
        toDelete.set(k, [curEnt, curUuid]);
        stack.push([1, curEnt, curUuid]);

        const cascadeChildren = [];
        for (const [childEnt, colIdx, action, fName] of (fmap.reverse_fks[curEnt] || [])) {
            const idxMap = revRowsByEdge.get(`${childEnt}\u0000${colIdx}`);
            const childUuids = idxMap ? (idxMap.get(curUuid) || []) : [];
            for (const childUuid of childUuids) {
                if (action === 'restrict') {
                    pendingRestricts.push([childEnt, childUuid, fName, curEnt, curUuid]);
                } else if (action === 'cascade') {
                    cascadeChildren.push([childEnt, childUuid]);
                } else if (action === 'null') {
                    toNullify.push([childEnt, childUuid, colIdx, fName]);
                }
            }
        }
        for (let i = cascadeChildren.length - 1; i >= 0; i--) {
            stack.push([0, cascadeChildren[i][0], cascadeChildren[i][1]]);
        }
    }

    // Pass 2: Check restrict constraints after full cascade closure
    for (const [childEnt, childUuid, fName, curEnt, curUuid] of pendingRestricts) {
        if (!toDelete.has(keyOf(childEnt, childUuid))) {
            throw new SFCoreError(`FK restrict violation: '${childEnt}.${fName}' references '${curEnt}' '${curUuid}'.`, ERRORS.E_MFDB_FK_RESTRICT_VIOLATION);
        }
    }

    // Phase 2: Commit atomically in memory
    const deletedByEntity = Object.create(null);
    for (const [delEnt, delUuid] of toDelete.values()) {
        if (!deletedByEntity[delEnt]) deletedByEntity[delEnt] = new Set();
        deletedByEntity[delEnt].add(delUuid);
    }
    const nullIndex = new Map();
    for (const [childEnt, childUuid, colIdx, fName] of toNullify) {
        const ck = keyOf(childEnt, childUuid);
        if (!toDelete.has(ck)) {
            if (!nullIndex.has(ck)) nullIndex.set(ck, []);
            nullIndex.get(ck).push([colIdx, fName]);
        }
    }
    const appliedNulls = [];
    for (const ent of doc.Records_Type) {
        const delSet = deletedByEntity[ent];
        const kept = [];
        for (const row of doc[`Values_${ent}`]) {
            if (delSet && delSet.has(row[0])) continue;
            const nCols = nullIndex.get(keyOf(ent, row[0]));
            if (nCols) {
                for (const [colIdx, fName] of nCols) {
                    row[colIdx] = null;
                    appliedNulls.push([ent, row[0], fName]);
                }
            }
            kept.push(row);
        }
        doc[`Values_${ent}`] = kept;
    }

    const deletedSummary = {};
    for (const [ent, set] of Object.entries(deletedByEntity)) deletedSummary[ent] = [...set].sort();
    delete fmap._uuid_index;
    return { deleted: deletedSummary, nullified: appliedNulls };
}

function sf_core_load_file(filePath, opts = {}) {
    const validate = opts.validate !== undefined ? Boolean(opts.validate) : true;
    const doc = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    if (validate) {
        const res = validate_sf_document(doc, { persisted: true });
        if (!res.valid) throw new SFCoreError(`Validation failed: ${res.errors.map(e => e.message).join('; ')}`, res.errors[0].code);
    }
    sf_core_get_field_map(doc); // born warm
    return doc;
}

function sf_core_atomic_write(filePath, doc, opts = {}) {
    const validate = opts.validate !== undefined ? Boolean(opts.validate) : true;
    if (validate) {
        const res = validate_sf_document(doc);
        if (!res.valid) throw new SFCoreError(`Refusing to write invalid SF document: ${res.errors.map(e => e.message).join('; ')}`, res.errors[0].code);
    }
    const target = path.resolve(filePath);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    const tmp = `${target}.${crypto.randomBytes(8).toString('hex')}.tmp`;
    try {
        fs.writeFileSync(tmp, JSON.stringify(sf_core_serialize(doc), null, 2) + '\n', 'utf8');
        fs.renameSync(tmp, target);
    } catch (err) {
        try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (_) {}
        throw err;
    }
}

module.exports = {
    SFCoreError,
    SFCascadeCycleError,
    sf_core_serialize,
    sf_core_get_field_map,
    sf_core_field_map_is_fresh,
    sf_core_define_field,
    sf_core_create_document,
    sf_core_add_record,
    sf_core_get_records,
    sf_core_get_by_uuid,
    sf_core_update_record,
    sf_core_delete_record,
    sf_core_load_file,
    sf_core_atomic_write,
};
