const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const persistenceSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-persistence.js'), 'utf8');

function loadAppWithStorage(initialStore = {}) {
    const store = { ...initialStore };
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

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    return { app, store };
}

test('loadPersistedState falls back to safe defaults for non-object JSON values', () => {
    for (const raw of ['null', '[]', '123', '"corrupt"', 'true']) {
        const { app, store } = loadAppWithStorage({
            'diskbench:aliases': raw,
            'diskbench:lastRun': raw,
        });

        app.loadPersistedState();

        assert.equal(typeof app.diskAliases, 'object', `diskAliases should be an object for ${raw}`);
        assert.notEqual(app.diskAliases, null, `diskAliases should not be null for ${raw}`);
        assert.equal(Array.isArray(app.diskAliases), false, `diskAliases should not be an array for ${raw}`);
        assert.deepEqual({ ...app.diskAliases }, {}, `diskAliases should reset to {} for ${raw}`);
        assert.equal(app.lastRunParams, null, `lastRunParams should reset to null for ${raw}`);

        app.setDiskAlias('/dev/disk2', 'Show SSD');
        assert.equal(app.getDiskAlias('/dev/disk2'), 'Show SSD');
        assert.deepEqual(JSON.parse(store['diskbench:aliases']), { '/dev/disk2': 'Show SSD' });
    }
});

test('loadPersistedState handles missing and malformed JSON gracefully', () => {
    const { app: emptyApp } = loadAppWithStorage({});
    emptyApp.loadPersistedState();
    assert.deepEqual({ ...emptyApp.diskAliases }, {});
    assert.equal(emptyApp.lastRunParams, null);

    const { app: badApp } = loadAppWithStorage({
        'diskbench:aliases': '{invalid json',
        'diskbench:lastRun': '{invalid json',
    });
    badApp.loadPersistedState();
    assert.deepEqual({ ...badApp.diskAliases }, {});
    assert.equal(badApp.lastRunParams, null);
});

test('loadPersistedState preserves valid persisted plain objects', () => {
    const aliases = { '/Volumes/NVMe': 'Studio NVMe' };
    const lastRun = { disk: '/Volumes/NVMe', testType: 'quick_max_speed', sizeGb: 10 };
    const { app } = loadAppWithStorage({
        'diskbench:aliases': JSON.stringify(aliases),
        'diskbench:lastRun': JSON.stringify(lastRun),
    });

    app.loadPersistedState();

    assert.deepEqual({ ...app.diskAliases }, aliases);
    assert.deepEqual({ ...app.lastRunParams }, lastRun);
    assert.equal(app.getDiskAlias('/Volumes/NVMe'), 'Studio NVMe');
});
