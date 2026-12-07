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

function loadAppContext(selectedTestType, startResponse = { success: true, test_id: 'test-1', estimated_duration: 60 }) {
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
    app.customTests = {};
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

test('startTest returns early without mutating UI or throwing when selectedTestType is null, empty, or non-string', async () => {
    for (const invalidType of [null, undefined, '', 123]) {
        const { app, apiCalls, polledIds, elements } = loadAppContext(invalidType);

        await app.startTest();

        assert.equal(apiCalls.length, 0, `expected no API call for ${String(invalidType)}`);
        assert.deepEqual(polledIds, [], `expected no polling for ${String(invalidType)}`);
        assert.equal(app.isTestRunning, false);
        assert.equal(app.lastProgress, undefined, `expected no progress update for ${String(invalidType)}`);
        assert.equal(elements.get('progressSection').classList.contains('hidden'), true);
    }
});

test('startTest still starts normally when selectedTestType is a valid string', async () => {
    const { app, apiCalls, polledIds, elements } = loadAppContext('quick_max_mix');

    await app.startTest();

    assert.equal(apiCalls.length, 1);
    assert.equal(apiCalls[0].endpoint, '/api/test/start');
    assert.deepEqual(polledIds, ['test-1']);
    assert.equal(app.isTestRunning, true);
    assert.equal(elements.get('progressSection').classList.contains('hidden'), false);
});
