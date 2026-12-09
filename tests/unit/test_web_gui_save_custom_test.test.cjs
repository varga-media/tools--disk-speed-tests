const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createSaveContext(initialCustomTests, fieldValues = {}, options = {}) {
    const storage = new Map();
    const alerts = [];
    const errors = [];
    let closeModalCalls = 0;
    let loadTestsCalls = 0;

    const defaults = {
        customTestName: 'My Custom Test',
        customBlockSize: '1M',
        customDuration: '60',
        customRwMix: '70',
        customNumJobs: '4',
        customIoDepth: '16',
        customTargetRate: '500M',
        ...fieldValues,
    };

    const sandbox = vm.createContext({
        console: {
            ...console,
            error(...args) {
                errors.push(args);
            },
        },
        alert(msg) {
            alerts.push(msg);
        },
        document: {
            getElementById(id) {
                return { value: defaults[id] ?? '' };
            },
        },
        localStorage: {
            setItem(key, value) {
                if (options.throwOnSetItem) {
                    throw options.throwOnSetItem;
                }
                storage.set(key, value);
            },
            getItem(key) {
                return storage.has(key) ? storage.get(key) : null;
            },
        },
        Date: { now: () => 1700000000000 },
        JSON,
        Object,
        Array,
        parseInt,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.customTests = initialCustomTests;
    app.closeCustomTestModal = () => {
        closeModalCalls += 1;
    };
    app.loadTests = () => {
        loadTestsCalls += 1;
    };

    return {
        app,
        storage,
        alerts,
        errors,
        getCloseModalCalls: () => closeModalCalls,
        getLoadTestsCalls: () => loadTestsCalls,
    };
}

test('saveCustomTest initializes customTests when null, undefined, array, or non-object', () => {
    for (const invalidStore of [null, undefined, [], 'corrupt']) {
        const { app, storage, getCloseModalCalls, getLoadTestsCalls } = createSaveContext(invalidStore);
        assert.doesNotThrow(() => app.saveCustomTest());
        assert.equal(getCloseModalCalls(), 1);
        assert.equal(getLoadTestsCalls(), 1);

        const saved = JSON.parse(storage.get('qlab_custom_tests'));
        assert.equal(typeof saved, 'object');
        assert.equal(Array.isArray(saved), false);
        assert.equal(saved.custom_1700000000000.name, 'My Custom Test');
        assert.deepEqual(saved.custom_1700000000000.params, {
            name: 'My Custom Test',
            block_size: '1M',
            duration: 60,
            rw_mix: 70,
            numjobs: 4,
            iodepth: 16,
            target_rate: '500M',
        });
    }
});

test('saveCustomTest preserves existing customTests entries and persists new entry', () => {
    const existing = {
        custom_1: { id: 'custom_1', name: 'Existing', params: { duration: 30 } },
    };
    const { app, storage, alerts, getCloseModalCalls, getLoadTestsCalls } = createSaveContext(existing);

    app.saveCustomTest();

    assert.equal(alerts.length, 0);
    assert.equal(getCloseModalCalls(), 1);
    assert.equal(getLoadTestsCalls(), 1);
    const saved = JSON.parse(storage.get('qlab_custom_tests'));
    assert.deepEqual(Object.keys(saved), ['custom_1', 'custom_1700000000000']);
    assert.equal(saved.custom_1.name, 'Existing');
    assert.equal(saved.custom_1700000000000.name, 'My Custom Test');
});

test('saveCustomTest does not crash when localStorage.setItem throws', () => {
    const quotaError = new Error('QuotaExceededError');
    const { app, errors, getCloseModalCalls, getLoadTestsCalls } = createSaveContext(
        {},
        {},
        { throwOnSetItem: quotaError },
    );

    assert.doesNotThrow(() => app.saveCustomTest());
    assert.equal(app.customTests.custom_1700000000000.name, 'My Custom Test');
    assert.equal(getCloseModalCalls(), 1);
    assert.equal(getLoadTestsCalls(), 1);
    assert.equal(errors.length, 1);
});
