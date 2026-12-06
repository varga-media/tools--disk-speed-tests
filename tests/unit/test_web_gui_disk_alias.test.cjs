const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const persistenceSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-persistence.js'), 'utf8');

function loadApp(initialAliases = {}) {
    const store = {};
    const localStorage = {
        getItem(key) {
            return Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null;
        },
        setItem(key, value) {
            store[key] = String(value);
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: { getElementById: () => null },
        localStorage,
        Date,
        Math,
        Number,
        JSON,
        Error,
        Array,
        navigator: {},
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${persistenceSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.diskAliases = initialAliases;
    return { app, store };
}

test('setDiskAlias does not throw on non-string alias values and clears existing alias', () => {
    const { app } = loadApp({ '/dev/disk2': 'Show SSD' });

    for (const badAlias of [123, true, {}, ['SSD']]) {
        assert.doesNotThrow(() => app.setDiskAlias('/dev/disk2', badAlias));
        assert.equal(app.getDiskAlias('/dev/disk2'), '');
    }
});

test('getDiskAlias ignores prototype keys and non-string stored values', () => {
    const { app } = loadApp({ '/dev/disk3': 42 });

    assert.equal(app.getDiskAlias('toString'), '');
    assert.equal(app.getDiskAlias('constructor'), '');
    assert.equal(app.getDiskAlias('/dev/disk3'), '');
    assert.equal(app.getDiskAlias(null), '');
    assert.equal(app.getDiskAlias(123), '');
});

test('setDiskAlias and getDiskAlias preserve valid string aliases and trimming', () => {
    const { app, store } = loadApp(null);

    app.setDiskAlias('/dev/disk2', '  Show SSD  ');
    assert.equal(app.getDiskAlias('/dev/disk2'), 'Show SSD');
    assert.deepEqual(JSON.parse(store['diskbench:aliases']), { '/dev/disk2': 'Show SSD' });

    app.setDiskAlias('/dev/disk2', '   ');
    assert.equal(app.getDiskAlias('/dev/disk2'), '');
    assert.deepEqual(JSON.parse(store['diskbench:aliases']), {});

    // Non-string or empty devicePath is ignored without mutating aliases
    app.setDiskAlias(null, 'Ignored');
    app.setDiskAlias(123, 'Ignored');
    assert.deepEqual({ ...app.diskAliases }, {});
});
