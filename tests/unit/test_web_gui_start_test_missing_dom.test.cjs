const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const testControlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function makeElement() {
    const classes = new Set();
    return {
        classList: {
            add(name) { classes.add(name); },
            remove(name) { classes.delete(name); },
            contains(name) { return classes.has(name); },
        },
    };
}

function loadAppContext({ elements = new Map(), startResponse }) {
    const polledIds = [];

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                return elements.has(id) ? elements.get(id) : null;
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
    app.selectedTestType = 'quick_max_mix';
    app.testSize = 10;
    app.isTestRunning = false;
    app.testResults = null;
    app.currentTestId = null;
    app.currentTestDuration = 0;
    app.customTests = {};
    app.bandwidthChart = null;
    app.getDiskAlias = () => '';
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
    app.callBridgeAPI = async () => startResponse;

    return { app, polledIds, elements };
}

test('startTest does not throw when DOM elements are missing on success path', async () => {
    const { app, polledIds } = loadAppContext({
        elements: new Map(),
        startResponse: { success: true, test_id: 'test-101', estimated_duration: 60 },
    });

    await assert.doesNotReject(() => app.startTest());
    assert.equal(app.isTestRunning, true);
    assert.equal(app.currentTestId, 'test-101');
    assert.deepEqual(polledIds, ['test-101']);
});

test('startTest resets state without throwing when DOM elements are missing on error path', async () => {
    const { app, polledIds } = loadAppContext({
        elements: new Map(),
        startResponse: { success: false, error: 'Bridge unavailable' },
    });

    await assert.doesNotReject(() => app.startTest());
    assert.equal(app.isTestRunning, false);
    assert.equal(app.currentTestId, null);
    assert.deepEqual(polledIds, []);
    assert.equal(app.lastProgress.msg, 'Test failed: Bridge unavailable');
});

test('startTest toggles hidden classes on all DOM elements when present (backward compatibility)', async () => {
    const ids = ['progressSection', 'resultsSection', 'startTest', 'stopTest', 'stopAllTests', 'exportResults'];
    const okElements = new Map(ids.map((id) => [id, makeElement()]));
    okElements.get('progressSection').classList.add('hidden');
    okElements.get('stopTest').classList.add('hidden');

    const okCtx = loadAppContext({
        elements: okElements,
        startResponse: { success: true, test_id: 'test-202', estimated_duration: 120 },
    });
    await okCtx.app.startTest();
    assert.equal(okElements.get('progressSection').classList.contains('hidden'), false);
    assert.equal(okElements.get('resultsSection').classList.contains('hidden'), true);
    assert.equal(okElements.get('startTest').classList.contains('hidden'), true);
    assert.equal(okElements.get('stopTest').classList.contains('hidden'), false);
    assert.equal(okElements.get('stopAllTests').classList.contains('hidden'), true);
    assert.equal(okElements.get('exportResults').classList.contains('hidden'), true);

    const errElements = new Map(ids.map((id) => [id, makeElement()]));
    const errCtx = loadAppContext({
        elements: errElements,
        startResponse: { success: false, error: 'Failed' },
    });
    await errCtx.app.startTest();
    assert.equal(errElements.get('startTest').classList.contains('hidden'), false);
    assert.equal(errElements.get('stopTest').classList.contains('hidden'), true);
    assert.equal(errElements.get('stopAllTests').classList.contains('hidden'), true);
});
