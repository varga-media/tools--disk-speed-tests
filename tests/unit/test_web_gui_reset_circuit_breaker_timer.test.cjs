const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadApiApp() {
    let nextTimerId = 100;
    const clearedTimers = [];
    const scheduledTimers = new Map();

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        Date,
        Math,
        setTimeout: (fn, ms) => {
            const id = nextTimerId++;
            scheduledTimers.set(id, { fn, ms });
            return id;
        },
        clearTimeout: (id) => {
            clearedTimers.push(id);
            scheduledTimers.delete(id);
        },
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${apiSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.circuitBreaker = {
        state: 'open',
        consecutiveFailures: 3,
        totalFailures: 5,
        maxConsecutiveFailures: 5,
        maxTotalRetries: 30,
        baseIntervalMs: 2000,
        currentIntervalMs: 8000,
        maxIntervalMs: 30000,
        pollTimerId: null,
        lastFailureTime: 1234567890,
    };

    return { app, clearedTimers, scheduledTimers };
}

test('resetCircuitBreaker cancels pending pollTimerId and clears reference', () => {
    const { app, clearedTimers, scheduledTimers } = loadApiApp();

    app.schedulePoll('t-123');
    const timerId = app.circuitBreaker.pollTimerId;
    assert.ok(timerId !== null);
    assert.equal(scheduledTimers.has(timerId), true);

    app.resetCircuitBreaker();

    assert.deepEqual(clearedTimers, [timerId]);
    assert.equal(scheduledTimers.has(timerId), false);
    assert.equal(app.circuitBreaker.pollTimerId, null);
    assert.equal(app.circuitBreaker.state, 'closed');
    assert.equal(app.circuitBreaker.consecutiveFailures, 0);
    assert.equal(app.circuitBreaker.totalFailures, 0);
    assert.equal(app.circuitBreaker.currentIntervalMs, 2000);
    assert.equal(app.circuitBreaker.lastFailureTime, null);
});

test('resetCircuitBreaker resets fields cleanly when no poll timer is active', () => {
    const { app, clearedTimers } = loadApiApp();

    app.resetCircuitBreaker();

    assert.deepEqual(clearedTimers, []);
    assert.equal(app.circuitBreaker.pollTimerId, null);
    assert.equal(app.circuitBreaker.state, 'closed');
    assert.equal(app.circuitBreaker.consecutiveFailures, 0);
    assert.equal(app.circuitBreaker.totalFailures, 0);
    assert.equal(app.circuitBreaker.currentIntervalMs, 2000);
    assert.equal(app.circuitBreaker.lastFailureTime, null);
});
