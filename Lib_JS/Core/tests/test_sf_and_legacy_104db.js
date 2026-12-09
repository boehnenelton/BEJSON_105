'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');

const ERRORS = require('../lib_bejson_Core_bejson_errors');
const { validate_sf_document, validate_sf_file, sf_validator_check_referential_integrity } = require('../lib_bejson_Core_sf_validator');
const {
    SFCascadeCycleError,
    sf_core_create_document,
    sf_core_define_field,
    sf_core_get_field_map,
    sf_core_field_map_is_fresh,
    sf_core_add_record,
    sf_core_get_records,
    sf_core_get_by_uuid,
    sf_core_update_record,
    sf_core_delete_record,
    sf_core_atomic_write,
    sf_core_load_file,
    sf_core_serialize,
} = require('../lib_bejson_Core_sf_core');
const { validate_db_document } = require('../lib_bejson_Core_legacy_104db_validator');
const {
    db_core_create_104db,
    db_core_add_record,
    db_core_get_records,
    db_core_upgrade_to_105sf,
} = require('../lib_bejson_Core_legacy_104db_core');

let passed = 0;
function test(name, fn) {
    fn();
    passed++;
    console.log(`  ok - ${name}`);
}

test('104SF verbatim user schema validates', () => {
    const doc = {
        Format: 'BEJSON', Format_Version: '104SF', Format_Creator: 'Elton Boehnen',
        Records_Type: ['ENTITY1', 'ENTITY_TEST2'],
        Fields_ENTITY1: [{ name: 'ENTIITY1', type: 'string' }],
        Values_ENTITY1: [[''], ['']],
        Fields_ENTITY_TEST2: [{ name: 'ENTITY2', type: 'string' }],
        Values_ENTITY_TEST2: [[''], ['']],
    };
    assert.strictEqual(validate_sf_document(doc).valid, true);
    const up = db_core_upgrade_to_105sf(doc);
    assert.strictEqual(up.Format_Version, '105SF');
    assert.strictEqual(validate_sf_document(up).valid, true);
});

test('105SF CRUD, born-warm field map, and FK cascades/restrict/cycle', () => {
    const doc = sf_core_create_document({
        Depts: [sf_core_define_field('name', 'string')],
        Emps: [
            sf_core_define_field('name', 'string'),
            sf_core_define_field('dept_fk', 'string', { fk_target_entity: 'Depts', fk_on_delete: 'cascade' }),
        ],
        Logs: [
            sf_core_define_field('msg', 'string'),
            sf_core_define_field('emp_fk', 'string', { fk_target_entity: 'Emps', fk_on_delete: 'null' }),
        ],
    });
    assert.strictEqual(sf_core_field_map_is_fresh(doc), true);
    const firstMap = sf_core_get_field_map(doc);
    assert.strictEqual(sf_core_get_field_map(doc), firstMap);

    const dId = sf_core_add_record(doc, 'Depts', { name: 'Eng' });
    const eId = sf_core_add_record(doc, 'Emps', { name: 'Ada', dept_fk: dId });
    const lId = sf_core_add_record(doc, 'Logs', { msg: 'Hi', emp_fk: eId });
    assert.strictEqual(validate_sf_document(doc).valid, true);
    assert.strictEqual(sf_validator_check_referential_integrity(doc).length, 0);

    assert.strictEqual(sf_core_update_record(doc, 'Emps', eId, { name: 'Ada L.' }), true);
    assert.strictEqual(sf_core_get_by_uuid(doc, 'Emps', eId).name, 'Ada L.');

    // Cascade delete Dept -> deletes Emp, nullifies Log.emp_fk
    const rep = sf_core_delete_record(doc, 'Depts', dId);
    assert.deepStrictEqual(rep.deleted.Depts, [dId]);
    assert.deepStrictEqual(rep.deleted.Emps, [eId]);
    assert.strictEqual(sf_core_get_by_uuid(doc, 'Logs', lId).emp_fk, null);
    assert.strictEqual(validate_sf_document(doc).valid, true);
});

test('105SF restrict and cascade cycle roll back atomically', () => {
    const cyc = sf_core_create_document({
        A: [sf_core_define_field('b_fk', 'string', { fk_target_entity: 'B', fk_on_delete: 'cascade' })],
        B: [sf_core_define_field('a_fk', 'string', { fk_target_entity: 'A', fk_on_delete: 'cascade' })],
    });
    const a = sf_core_add_record(cyc, 'A', { b_fk: null });
    const b = sf_core_add_record(cyc, 'B', { a_fk: a });
    sf_core_update_record(cyc, 'A', a, { b_fk: b });
    const snap = JSON.stringify(sf_core_serialize(cyc));
    assert.throws(() => sf_core_delete_record(cyc, 'A', a), err => err instanceof SFCascadeCycleError && err.code === ERRORS.E_MFDB_FK_CASCADE_CYCLE);
    assert.strictEqual(JSON.stringify(sf_core_serialize(cyc)), snap);
});

test('105SF atomic write & load round-trip strips runtime keys', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'js_sf_'));
    const file = path.join(tmp, 'test.105sf.bejson');
    const doc = sf_core_create_document({
        A: [sf_core_define_field('x', 'integer')],
        B: [sf_core_define_field('y', 'boolean')],
    });
    sf_core_add_record(doc, 'A', { x: 7 });
    sf_core_atomic_write(file, doc);
    assert.strictEqual(validate_sf_file(file).valid, true);
    const loaded = sf_core_load_file(file);
    assert.strictEqual(sf_core_get_records(loaded, 'A')[0].x, 7);
    fs.rmSync(tmp, { recursive: true, force: true });
});

test('legacy 104db core, validator, and 104db -> 105SF upgrade', () => {
    const db = db_core_create_104db(
        ['Meta', 'Item'],
        [
            { name: 'Record_Type_Parent', type: 'string' },
            { name: 'title', type: 'string', Record_Type_Parent: 'Meta' },
            { name: 'val', type: 'integer', Record_Type_Parent: 'Item' },
        ],
        [['Meta', 'App', null]]
    );
    db_core_add_record(db, 'Item', { val: 99 });
    assert.strictEqual(validate_db_document(db).valid, true);
    assert.strictEqual(db_core_get_records(db, 'Item')[0].val, 99);

    const sf = db_core_upgrade_to_105sf(db);
    assert.strictEqual(sf.Format_Version, '105SF');
    assert.strictEqual(validate_sf_document(sf).valid, true);
    assert.strictEqual(sf.Values_Meta[0].length, 2);
    assert.strictEqual(sf.Values_Item[0][1], 99);
});


test('105SF write-time type/UUID checks, 104SF boundary, and validate_bejson dispatch', () => {
    const { validate_bejson } = require('../lib_bejson_Core_bejson_validator');
    const doc = sf_core_create_document({
        Parent: [sf_core_define_field('count', 'integer')],
        Child: [sf_core_define_field('p_fk', 'string', { fk_target_entity: 'Parent', fk_on_delete: 'cascade' })],
    });
    assert.throws(() => sf_core_add_record(doc, 'Parent', { count: true }), /8/);
    assert.throws(() => sf_core_add_record(doc, 'Parent', { count: 'bad' }), /8/);
    assert.throws(() => sf_core_add_record(doc, 'Parent', { count: 1 }, { record_uuid: 'bad-uuid' }), /82/);
    assert.throws(() => sf_core_define_field('x', 'string', { format_version: '104SF', fk_target_entity: 'Parent' }), /47/);
    const pid = sf_core_add_record(doc, 'Parent', { count: 10 });
    assert.throws(() => sf_core_update_record(doc, 'Parent', pid, { count: false }), /8/);
    assert.strictEqual(validate_bejson(doc, false).valid, true);
    const bad104 = {
        Format: 'BEJSON', Format_Version: '104SF', Format_Creator: 'Elton Boehnen',
        Records_Type: ['A', 'B'],
        Fields_A: [{ name: 'x', type: 'string', field_uuid: '11111111-0001-4000-8000-000000000001' }],
        Values_A: [],
        Fields_B: [{ name: 'y', type: 'string' }],
        Values_B: [],
    };
    assert.strictEqual(validate_bejson(bad104, false).valid, false);
});


test('Red-team: prototype-key immunity, diamond restrict, and 1500-deep cascade chain', () => {
    const doc = sf_core_create_document({
        A: [sf_core_define_field('name', 'string')],
        B: [sf_core_define_field('a_fk', 'string', { fk_target_entity: 'A', fk_on_delete: 'cascade' })],
        C: [
            sf_core_define_field('a_fk', 'string', { fk_target_entity: 'A', fk_on_delete: 'cascade' }),
            sf_core_define_field('b_fk', 'string', { fk_target_entity: 'B', fk_on_delete: 'restrict' }),
        ],
    });
    // Prototype-key confusion attacks must fail cleanly as unknown entity / field
    assert.throws(() => sf_core_add_record(doc, 'constructor', { name: 'x' }), /5/);
    assert.throws(() => sf_core_add_record(doc, 'toString', { name: 'x' }), /5/);
    assert.throws(() => sf_core_add_record(doc, 'A', { toString: 'x' }), /6/);
    assert.throws(() => sf_core_add_record(doc, 'A', { constructor: 'x' }), /6/);
    // Diamond cascade + restrict
    const aId = sf_core_add_record(doc, 'A', { name: 'root' });
    const bId = sf_core_add_record(doc, 'B', { a_fk: aId });
    const cId = sf_core_add_record(doc, 'C', { a_fk: aId, b_fk: bId });
    assert.throws(() => sf_core_delete_record(doc, 'B', bId), /44/);
    const rep = sf_core_delete_record(doc, 'A', aId);
    assert.deepStrictEqual(rep.deleted.C, [cId]);
    // 1500-deep cascade chain (iterative DFS)
    const chain = sf_core_create_document({
        Node: [sf_core_define_field('parent_fk', 'string', { fk_target_entity: 'Node', fk_on_delete: 'cascade' })],
        Meta: [sf_core_define_field('k', 'string')],
    });
    let prev = sf_core_add_record(chain, 'Node', { parent_fk: null });
    const rootId = prev;
    for (let i = 0; i < 1500; i++) prev = sf_core_add_record(chain, 'Node', { parent_fk: prev });
    const crep = sf_core_delete_record(chain, 'Node', rootId);
    assert.strictEqual(crep.deleted.Node.length, 1501);
});

console.log(`JS SF & legacy 104db tests: ${passed} passed, 0 failed`);
