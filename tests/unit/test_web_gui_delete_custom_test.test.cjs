const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createDeleteContext(initialCustomTests, options = {}) {
    const storage = new Map();
    const loggedErrors = [];
    let loadTestsCalls = 0;

    const sandbox = vm.createContext({
        console: {
            ...console,
            error(...args) {
                loggedErrors.push(args);
            },
        },
        localStorage: {
            setItem(key, value) {
                if (options.throwOnSetItem) {
                    throw new Error('QuotaExceededError');
                }
                storage.set(key, value);
            },
            getItem(key) {
                return storage.has(key) ? storage.get(key) : null;
            },
        },
        JSON,
        Object,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.customTests = initialCustomTests;
    app.selectedTestType = null;
    app.loadTests = () => {
        loadTestsCalls += 1;
    };

    return {
        app,
        storage,
        loggedErrors,
        getLoadTestsCalls: () => loadTestsCalls,
    };
}

test('deleteCustomTest handles null/undefined/non-object customTests and invalid ids without throwing', () => {
    for (const invalidStore of [null, undefined, 'corrupt']) {
        const { app, storage, getLoadTestsCalls } = createDeleteContext(invalidStore);
        assert.doesNotThrow(() => app.deleteCustomTest('custom_1'));
        assert.equal(storage.size, 0);
        assert.equal(getLoadTestsCalls(), 0);
    }

    const { app, storage, getLoadTestsCalls } = createDeleteContext({ custom_1: { id: 'custom_1', name: 'A' } });
    for (const invalidId of [null, undefined, '', 123]) {
        assert.doesNotThrow(() => app.deleteCustomTest(invalidId));
    }
    assert.equal(storage.size, 0);
    assert.equal(getLoadTestsCalls(), 0);
    assert.ok(app.customTests.custom_1);
});

test('deleteCustomTest ignores inherited prototype property names', () => {
    const { app, storage, getLoadTestsCalls } = createDeleteContext({
        custom_1: { id: 'custom_1', name: 'A' },
    });

    app.deleteCustomTest('toString');
    app.deleteCustomTest('constructor');

    assert.equal(storage.size, 0);
    assert.equal(getLoadTestsCalls(), 0);
    assert.deepEqual(Object.keys(app.customTests), ['custom_1']);
});

test('deleteCustomTest deletes an existing custom test, persists state, clears selection, and reloads tests', () => {
    const { app, storage, getLoadTestsCalls } = createDeleteContext({
        custom_1: { id: 'custom_1', name: 'A' },
        custom_2: { id: 'custom_2', name: 'B' },
    });
    app.selectedTestType = 'custom_1';

    app.deleteCustomTest('custom_1');

    assert.deepEqual(Object.keys(app.customTests), ['custom_2']);
    assert.equal(app.selectedTestType, null);
    assert.equal(getLoadTestsCalls(), 1);
    assert.deepEqual(JSON.parse(storage.get('qlab_custom_tests')), {
        custom_2: { id: 'custom_2', name: 'B' },
    });
});

test('deleteCustomTest still clears selection and reloads tests when localStorage.setItem throws', () => {
    const { app, loggedErrors, getLoadTestsCalls } = createDeleteContext(
        {
            custom_1: { id: 'custom_1', name: 'A' },
            custom_2: { id: 'custom_2', name: 'B' },
        },
        { throwOnSetItem: true },
    );
    app.selectedTestType = 'custom_1';

    assert.doesNotThrow(() => app.deleteCustomTest('custom_1'));
    assert.deepEqual(Object.keys(app.customTests), ['custom_2']);
    assert.equal(app.selectedTestType, null);
    assert.equal(getLoadTestsCalls(), 1);
    assert.equal(loggedErrors.length, 1);
});
