const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const controlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function makeElement(initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        classList: {
            add(c) { classes.add(c); },
            remove(c) { classes.delete(c); },
            contains(c) { return classes.has(c); },
        },
    };
}

function loadApp(elementsById) {
    const calls = [];
    const sandbox = vm.createContext({
        document: {
            getElementById(id) {
                return Object.prototype.hasOwnProperty.call(elementsById, id) ? elementsById[id] : null;
            },
        },
        console: { ...console, error() {}, warn() {} },
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${controlSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.isTestRunning = true;
    app.currentTestId = 'test-99';
    app.resetCircuitBreaker = () => { calls.push('resetCircuitBreaker'); };
    app.hideConnectionWarning = () => { calls.push('hideConnectionWarning'); };
    app.updateProgress = (pct, msg) => { calls.push(['updateProgress', pct, msg]); };
    app.updateUI = () => { calls.push('updateUI'); };
    return { app, calls };
}

test('handleTestStopped does not throw when control buttons are missing from DOM', () => {
    const { app, calls } = loadApp({});
    assert.doesNotThrow(() => app.handleTestStopped('Test stopped by user'));
    assert.equal(app.isTestRunning, false);
    assert.equal(app.currentTestId, null);
    assert.deepEqual(calls, [
        'resetCircuitBreaker',
        'hideConnectionWarning',
        ['updateProgress', 0, 'Test stopped by user'],
        'updateUI',
    ]);
});

test('handleTestStopped handles partially missing control buttons safely', () => {
    const startTest = makeElement(['hidden']);
    const { app } = loadApp({ startTest });
    assert.doesNotThrow(() => app.handleTestStopped('Stopped'));
    assert.equal(startTest.classList.contains('hidden'), false);
    assert.equal(app.isTestRunning, false);
    assert.equal(app.currentTestId, null);
});

test('handleTestStopped toggles visibility when all control buttons are present', () => {
    const startTest = makeElement(['hidden']);
    const stopTest = makeElement([]);
    const stopAllTests = makeElement([]);
    const { app, calls } = loadApp({ startTest, stopTest, stopAllTests });

    app.handleTestStopped('Test stopped by user');

    assert.equal(app.isTestRunning, false);
    assert.equal(app.currentTestId, null);
    assert.equal(startTest.classList.contains('hidden'), false);
    assert.equal(stopTest.classList.contains('hidden'), true);
    assert.equal(stopAllTests.classList.contains('hidden'), true);
    assert.deepEqual(calls, [
        'resetCircuitBreaker',
        'hideConnectionWarning',
        ['updateProgress', 0, 'Test stopped by user'],
        'updateUI',
    ]);
});
