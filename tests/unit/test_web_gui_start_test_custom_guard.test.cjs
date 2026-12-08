const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const testControlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function makeElement(initialHidden = false) {
    const classes = new Set(initialHidden ? ['hidden'] : []);
    return {
        textContent: '',
        innerHTML: '',
        style: {},
        classList: {
            add(name) { classes.add(name); },
            remove(name) { classes.delete(name); },
            contains(name) { return classes.has(name); },
        },
    };
}

function loadAppContext(selectedTestType, customTests, startResponse = { success: true, test_id: 'custom-run-1', estimated_duration: 60 }) {
    const elements = new Map([
        ['progressSection', makeElement(true)],
        ['resultsSection', makeElement(false)],
        ['startTest', makeElement(false)],
        ['stopTest', makeElement(true)],
        ['stopAllTests', makeElement(true)],
        ['exportResults', makeElement(false)],
        ['progressFill', makeElement(false)],
        ['progressText', makeElement(false)],
        ['progressDetails', makeElement(false)],
    ]);

    const apiCalls = [];
    const polledIds = [];

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, makeElement());
                return elements.get(id);
            },
        },
        Date,
        Math,
        JSON,
        Error,
        Object,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${testControlSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app.selectedDisk = { device: '/Volumes/NVMe' };
    app.selectedTestType = selectedTestType;
    app.testSize = 10;
    app.isTestRunning = false;
    app.testResults = null;
    app.currentTestId = null;
    app.currentTestDuration = 0;
    app.customTests = customTests;
    app.bandwidthChart = null;
    app.getDiskAlias = () => 'Studio NVMe';
    app.saveLastRun = () => {};
    app.updateUI = () => {};
    app.updateProgress = (pct, msg) => {
        app.lastProgress = { pct, msg };
    };
    app.updateProgressDetails = (msg) => {
        app.lastDetails = msg;
    };
    app.pollTestStatus = (testId) => {
        polledIds.push(testId);
    };
    app.callBridgeAPI = async (endpoint, options) => {
        apiCalls.push({ endpoint, options });
        return startResponse;
    };

    return { app, apiCalls, polledIds, elements };
}

test('startTest reports Custom test definition not found when customTests is null, undefined, or missing params', async () => {
    const cases = [
        { label: 'null customTests', customTests: null },
        { label: 'undefined customTests', customTests: undefined },
        { label: 'missing entry', customTests: {} },
        { label: 'entry without params', customTests: { custom_1: { name: 'Broken' } } },
        { label: 'entry with null params', customTests: { custom_1: { name: 'Broken', params: null } } },
    ];

    for (const { label, customTests } of cases) {
        const { app, apiCalls, polledIds } = loadAppContext('custom_1', customTests);

        await app.startTest();

        assert.equal(apiCalls.length, 0, `expected no API call for ${label}`);
        assert.deepEqual(polledIds, [], `expected no polling for ${label}`);
        assert.equal(app.isTestRunning, false, `expected isTestRunning=false for ${label}`);
        assert.equal(
            app.lastProgress?.msg,
            'Test failed: Custom test definition not found',
            `expected clean error message for ${label}`,
        );
    }
});

test('startTest starts normally for a valid custom test definition', async () => {
    const customTests = {
        custom_1: {
            id: 'custom_1',
            name: 'ProRes Burst',
            params: { block_size: '1M', duration: 60, rw_mix: 70, numjobs: 4, iodepth: 32 },
        },
    };
    const { app, apiCalls, polledIds } = loadAppContext('custom_1', customTests);

    await app.startTest();

    assert.equal(apiCalls.length, 1);
    assert.equal(apiCalls[0].endpoint, '/api/test/start');
    const body = JSON.parse(apiCalls[0].options.body);
    assert.equal(body.test_type, 'custom');
    assert.deepEqual(body.custom_params, customTests.custom_1.params);
    assert.deepEqual(polledIds, ['custom-run-1']);
    assert.equal(app.isTestRunning, true);
});
