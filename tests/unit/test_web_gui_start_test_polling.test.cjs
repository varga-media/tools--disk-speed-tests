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

function loadAppContext(startResponse) {
    const elements = new Map([
        ['progressSection', makeElement()],
        ['resultsSection', makeElement()],
        ['startTest', makeElement()],
        ['stopTest', makeElement()],
        ['stopAllTests', makeElement()],
        ['exportResults', makeElement()],
        ['progressFill', makeElement()],
        ['progressText', makeElement()],
        ['progressDetails', makeElement()],
    ]);

    const polledIds = [];
    const apiCalls = [];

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
    app.selectedTestType = 'quick_max_mix';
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
        return typeof startResponse === 'function' ? startResponse(endpoint, options) : startResponse;
    };

    return { app, polledIds, apiCalls, elements };
}

test('startTest stores estimated_duration and initiates pollTestStatus with the returned test_id', async () => {
    const { app, polledIds, apiCalls } = loadAppContext({
        success: true,
        test_id: 'test-42',
        status: 'started',
        estimated_duration: 300,
    });

    await app.startTest();

    assert.equal(apiCalls.length, 1);
    assert.equal(apiCalls[0].endpoint, '/api/test/start');
    assert.equal(app.isTestRunning, true);
    assert.equal(app.currentTestId, 'test-42');
    assert.equal(app.currentTestDuration, 300);
    assert.deepEqual(polledIds, ['test-42']);
});

test('startTest defaults currentTestDuration to 0 when omitted and skips polling on API failure (happy/error path)', async () => {
    const okCtx = loadAppContext({ success: true, test_id: 'test-99' });
    await okCtx.app.startTest();
    assert.equal(okCtx.app.currentTestDuration, 0);
    assert.deepEqual(okCtx.polledIds, ['test-99']);

    const errCtx = loadAppContext({ success: false, error: 'Test already running' });
    await errCtx.app.startTest();
    assert.equal(errCtx.app.isTestRunning, false);
    assert.equal(errCtx.app.currentTestId, null);
    assert.deepEqual(errCtx.polledIds, []);
    assert.equal(errCtx.elements.get('startTest').classList.contains('hidden'), false);
    assert.equal(errCtx.app.lastProgress.msg, 'Test failed: Test already running');
    assert.equal(errCtx.app.lastDetails, 'Error: Test already running');
});

test('startTest handles null or undefined bridge responses with fallback error message', async () => {
    for (const emptyResponse of [null, undefined]) {
        const ctx = loadAppContext(emptyResponse);
        await ctx.app.startTest();
        assert.equal(ctx.app.isTestRunning, false);
        assert.equal(ctx.app.currentTestId, null);
        assert.deepEqual(ctx.polledIds, []);
        assert.equal(ctx.app.lastProgress.msg, 'Test failed: Failed to start test');
        assert.equal(ctx.app.lastDetails, 'Error: Failed to start test');
    }
});
