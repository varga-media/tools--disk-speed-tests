const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function makeApp(raw) {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        localStorage: { getItem: () => raw },
        document: {},
        Date,
        Math,
        Number,
        JSON,
        Array,
        Error,
    });
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`, sandbox);
    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('loadCustomTests replaces array-shaped storage with an empty catalog', () => {
    const app = makeApp('[{"name":"bad entry"}]');
    app.loadCustomTests();
    assert.deepEqual({ ...app.customTests }, {});
});

test('loadCustomTests falls back for empty and non-object storage values', () => {
    for (const raw of [null, '', 'null', '"bad"', '23']) {
        const app = makeApp(raw);
        app.loadCustomTests();
        assert.deepEqual({ ...app.customTests }, {});
    }
});

test('loadCustomTests preserves valid object-shaped catalogs', () => {
    const catalog = { custom_1: { id: 'custom_1', name: 'Valid', params: { duration: 60 } } };
    const app = makeApp(JSON.stringify(catalog));
    app.loadCustomTests();
    assert.deepEqual({ ...app.customTests }, catalog);
});
