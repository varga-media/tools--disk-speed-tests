const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createSaveContext(missingIds = []) {
    const missing = new Set(missingIds);
    const storage = new Map();
    const alerts = [];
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
    };

    const sandbox = vm.createContext({
        console,
        alert(msg) {
            alerts.push(msg);
        },
        document: {
            getElementById(id) {
                if (missing.has(id)) return null;
                return { value: defaults[id] ?? '' };
            },
        },
        localStorage: {
            setItem(key, value) {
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
    app.customTests = {};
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
        getCloseModalCalls: () => closeModalCalls,
        getLoadTestsCalls: () => loadTestsCalls,
    };
}

test('saveCustomTest returns safely without throwing when any required form input is missing from DOM', () => {
    const requiredIds = [
        'customTestName',
        'customBlockSize',
        'customDuration',
        'customRwMix',
        'customNumJobs',
        'customIoDepth',
        'customTargetRate',
    ];

    for (const missingId of requiredIds) {
        const { app, storage, alerts, getCloseModalCalls, getLoadTestsCalls } = createSaveContext([missingId]);
        assert.doesNotThrow(
            () => app.saveCustomTest(),
            `Expected saveCustomTest() not to throw when #${missingId} is missing`,
        );
        assert.equal(storage.size, 0);
        assert.equal(alerts.length, 0);
        assert.equal(getCloseModalCalls(), 0);
        assert.equal(getLoadTestsCalls(), 0);
    }
});

test('saveCustomTest still saves valid custom test when all form inputs are present', () => {
    const { app, storage, alerts, getCloseModalCalls, getLoadTestsCalls } = createSaveContext([]);
    assert.doesNotThrow(() => app.saveCustomTest());
    assert.equal(alerts.length, 0);
    assert.equal(getCloseModalCalls(), 1);
    assert.equal(getLoadTestsCalls(), 1);

    const saved = JSON.parse(storage.get('qlab_custom_tests'));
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
});
