const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadPollingApp(responses) {
    let idx = 0;
    let warningShown = 0;
    let warningHidden = 0;
    let scheduledPolls = 0;

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        Date,
        Math,
        setTimeout: () => 1,
        clearTimeout: () => {},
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
    app.showConnectionWarning = () => { warningShown += 1; };
    app.hideConnectionWarning = () => { warningHidden += 1; };
    app.updateEnhancedProgress = () => {};
    app.updateProgressDetails = () => {};
    app.updateProgress = () => {};
    app.updateUI = () => {};
    app.schedulePoll = () => { scheduledPolls += 1; };
    return {
        app,
        getWarningShown: () => warningShown,
        getWarningHidden: () => warningHidden,
        getScheduledPolls: () => scheduledPolls,
    };
}

test('pollTestStatus accumulates failures and opens circuit breaker on repeated unsuccessful API responses', async () => {
    const { app, getWarningShown, getWarningHidden } = loadPollingApp([
        { success: false, error: 'Test not found' },
        { success: false, error: 'Test not found' },
        { success: false, error: 'Test not found' },
    ]);

    await app.pollTestStatus('t-missing');
    assert.equal(app.circuitBreaker.consecutiveFailures, 1);
    assert.equal(app.circuitBreaker.totalFailures, 1);
    assert.equal(app.circuitBreaker.state, 'closed');

    await app.pollTestStatus('t-missing');
    assert.equal(app.circuitBreaker.consecutiveFailures, 2);
    assert.equal(app.circuitBreaker.totalFailures, 2);
    assert.equal(app.circuitBreaker.state, 'closed');

    await app.pollTestStatus('t-missing');
    assert.equal(app.circuitBreaker.consecutiveFailures, 3);
    assert.equal(app.circuitBreaker.totalFailures, 3);
    assert.equal(app.circuitBreaker.state, 'open');
    assert.equal(getWarningShown(), 1);
    assert.equal(getWarningHidden(), 0);
});

test('pollTestStatus handles null response without resetting circuit breaker', async () => {
    const { app } = loadPollingApp([null]);
    app.circuitBreaker.consecutiveFailures = 1;
    app.circuitBreaker.totalFailures = 1;

    await app.pollTestStatus('t-null');
    assert.equal(app.circuitBreaker.consecutiveFailures, 2);
    assert.equal(app.circuitBreaker.totalFailures, 2);
});

test('pollTestStatus resets circuit breaker and hides warning on valid running response', async () => {
    const { app, getWarningHidden, getScheduledPolls } = loadPollingApp([
        { success: true, test_info: { status: 'running', current_phase: 'Read', message: 'ok' } },
    ]);
    app.circuitBreaker.consecutiveFailures = 2;
    app.circuitBreaker.totalFailures = 2;
    app.circuitBreaker.currentIntervalMs = 8000;

    await app.pollTestStatus('t-ok');
    assert.equal(app.circuitBreaker.state, 'closed');
    assert.equal(app.circuitBreaker.consecutiveFailures, 0);
    assert.equal(app.circuitBreaker.totalFailures, 0);
    assert.equal(app.circuitBreaker.currentIntervalMs, 2000);
    assert.equal(getWarningHidden(), 1);
    assert.equal(getScheduledPolls(), 1);
});
