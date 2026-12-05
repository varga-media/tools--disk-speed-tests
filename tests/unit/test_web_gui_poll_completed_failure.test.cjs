const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadPollingApp(responses) {
    let idx = 0;
    const stoppedMessages = [];
    const shownResults = [];
    const progressCalls = [];
    let uiUpdated = 0;

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        Date,
        Math,
        setTimeout,
        clearTimeout,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${apiSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.isTestRunning = true;
    app.circuitBreaker = {
        state: 'closed',
        consecutiveFailures: 0,
        totalFailures: 0,
        maxConsecutiveFailures: 3,
        maxTotalRetries: 5,
        baseIntervalMs: 2000,
        currentIntervalMs: 2000,
        maxIntervalMs: 30000,
        pollTimerId: null,
        lastFailureTime: null,
    };
    app.callBridgeAPI = async () => responses[idx++];
    app.resetCircuitBreaker = () => {};
    app.hideConnectionWarning = () => {};
    app.showConnectionWarning = () => {};
    app.updateEnhancedProgress = () => {};
    app.updateProgressDetails = () => {};
    app.updateProgress = (pct, msg) => progressCalls.push({ pct, msg });
    app.showResults = (r) => shownResults.push(r);
    app.updateUI = () => { uiUpdated += 1; };
    app.handleTestStopped = (msg) => {
        app.isTestRunning = false;
        stoppedMessages.push(msg);
    };
    return { app, stoppedMessages, shownResults, progressCalls, getUiUpdated: () => uiUpdated };
}

test('pollTestStatus calls handleTestStopped instead of leaving isTestRunning true when finalResults fetch fails', async () => {
    const { app, stoppedMessages, shownResults } = loadPollingApp([
        { success: true, test_info: { status: 'completed' } },
        { success: false, error: 'Results file unreadable' },
    ]);

    await app.pollTestStatus('t-123');

    assert.equal(app.isTestRunning, false);
    assert.deepEqual(shownResults, []);
    assert.deepEqual(stoppedMessages, ['Results file unreadable']);

    const { app: nullApp, stoppedMessages: nullStopped } = loadPollingApp([
        { success: true, test_info: { status: 'completed' } },
        null,
    ]);

    await nullApp.pollTestStatus('t-456');

    assert.equal(nullApp.isTestRunning, false);
    assert.deepEqual(nullStopped, ['Failed to load final test results']);
});

test('pollTestStatus happy path populates testResults and unlocks UI on completed status', async () => {
    const finalInfo = { status: 'completed', fio_results: { jobs: [] } };
    const { app, stoppedMessages, shownResults, progressCalls, getUiUpdated } = loadPollingApp([
        { success: true, test_info: { status: 'completed' } },
        { success: true, test_info: finalInfo },
    ]);

    await app.pollTestStatus('t-789');

    assert.equal(app.isTestRunning, false);
    assert.deepEqual(stoppedMessages, []);
    assert.deepEqual(shownResults, [finalInfo]);
    assert.equal(progressCalls[0].pct, 100);
    assert.equal(getUiUpdated(), 1);
});
