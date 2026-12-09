#!/usr/bin/env node
'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const {
    bejson_path_guard_is_within_root,
    bejson_path_guard_resolve_confined,
} = require('../lib_bejson_Core_bejson_path_guard');
const {
    bejson_upgrade_104_to_105,
    bejson_upgrade_to_105sf,
} = require('../lib_bejson_Core_bejson_upgrade');
const { validate_bejson } = require('../lib_bejson_Core_bejson_validator');

let passed = 0;
function test(name, fn) {
    fn();
    passed++;
    console.log(`  ok - ${name}`);
}

test('path_guard allows confined paths and rejects traversal/null-byte/absolute escapes', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bejson_pg_js_'));
    try {
        assert.strictEqual(bejson_path_guard_is_within_root('data/entity.bejson', tmp), true);
        assert.strictEqual(bejson_path_guard_is_within_root('../escape.bejson', tmp), false);
        assert.strictEqual(bejson_path_guard_is_within_root('/etc/passwd', tmp), false);
        assert.strictEqual(bejson_path_guard_is_within_root('data/bad\0.bejson', tmp), false);
        const resolved = bejson_path_guard_resolve_confined('data/entity.bejson', tmp);
        assert.ok(resolved.startsWith(fs.realpathSync(tmp)));
        assert.throws(() => bejson_path_guard_resolve_confined('../escape.bejson', tmp), /E_PATH_ESCAPE/);
    } finally {
        fs.rmSync(tmp, { recursive: true, force: true });
    }
});

test('path_guard blocks symlink escape outside root', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bejson_pg_sym_'));
    const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'bejson_pg_out_'));
    try {
        const target = path.join(outside, 'secret.txt');
        fs.writeFileSync(target, 'secret', 'utf8');
        const link = path.join(tmp, 'link.txt');
        fs.symlinkSync(target, link);
        assert.strictEqual(bejson_path_guard_is_within_root('link.txt', tmp), false);
        assert.throws(() => bejson_path_guard_resolve_confined('link.txt', tmp), /E_PATH_ESCAPE/);
    } finally {
        fs.rmSync(tmp, { recursive: true, force: true });
        fs.rmSync(outside, { recursive: true, force: true });
    }
});

test('bejson_upgrade_104_to_105 preserves 105db col-1 record_uuid and upgrades 104->105', () => {
    const doc104 = {
        Format: 'BEJSON', Format_Version: '104', Format_Creator: 'Elton Boehnen',
        Records_Type: ['Item'],
        Fields: [{ name: 'title', type: 'string' }],
        Values: [['Alpha']],
    };
    const u105 = bejson_upgrade_104_to_105(doc104);
    assert.strictEqual(u105.Format_Version, '105');
    assert.strictEqual(validate_bejson(u105, false).valid, true);

    const doc104db = {
        Format: 'BEJSON', Format_Version: '104db', Format_Creator: 'Elton Boehnen',
        Records_Type: ['Meta', 'Item'],
        Fields: [
            { name: 'Record_Type_Parent', type: 'string' },
            { name: 'title', type: 'string', Record_Type_Parent: 'Meta' },
            { name: 'count', type: 'integer', Record_Type_Parent: 'Item' },
        ],
        Values: [['Meta', 'App', null], ['Item', null, 7]],
    };
    const u105db = bejson_upgrade_104_to_105(doc104db);
    assert.strictEqual(u105db.Format_Version, '105db');
    assert.strictEqual(u105db.Values[0][0], 'Meta');
    assert.strictEqual(u105db.Values[1][0], 'Item');
    assert.strictEqual(validate_bejson(u105db, false).valid, true);

    const u105sf = bejson_upgrade_to_105sf(doc104db);
    assert.strictEqual(u105sf.Format_Version, '105SF');
    assert.strictEqual(validate_bejson(u105sf, false).valid, true);
    assert.strictEqual(u105sf.Values_Item[0][1], 7);
});

console.log(`JS path_guard & upgrade tests: ${passed} passed, 0 failed`);
