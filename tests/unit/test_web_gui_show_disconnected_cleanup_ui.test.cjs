const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const setupSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-setup.js'), 'utf8');

function createMockElement(id = '', initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        id,
        classList: {
            add(c) { classes.add(c); },
            remove(c) { classes.delete(c); },
            contains(c) { return classes.has(c); },
        },
    };
}

function loadAppContext({ includeProgressSection = true, includeStopTest = true } = {}) {
    const elements = new Map();
    if (includeProgressSection) {
        elements.set('progressSection', createMockElement('progressSection', ['hidden']));
    }
    if (includeStopTest) {
        elements.set('stopTest', createMockElement('stopTest', ['hidden']));
    }

    const document = {
        getElementById(id) {
            return elements.get(id) || null;
        },
    };

    const sandbox = vm.createContext({
        document,
        console: { ...console, warn() {} },
        Error,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${setupSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    const progressCalls = [];
    app.updateProgress = (pct, msg) => {
        progressCalls.push({ pct, msg });
    };

    return { app, elements, progressCalls };
}

test('showDisconnectedCleanupUI handles null, undefined, or non-object testInfo without crashing', () => {
    for (const badInfo of [null, undefined, 'invalid', 42]) {
        const { app, elements, progressCalls } = loadAppContext();
        assert.doesNotThrow(() => app.showDisconnectedCleanupUI(badInfo));
        assert.deepEqual(progressCalls, [
            { pct: 0, msg: 'Test unknown was disconnected. Clean up to start a new test.' },
        ]);
        assert.equal(elements.get('progressSection').classList.contains('hidden'), false);
        assert.equal(elements.get('stopTest').classList.contains('hidden'), false);
    }
});

test('showDisconnectedCleanupUI handles missing DOM elements without crashing', () => {
    const { app, progressCalls } = loadAppContext({
        includeProgressSection: false,
        includeStopTest: false,
    });
    assert.doesNotThrow(() => app.showDisconnectedCleanupUI({ test_id: 'abc-123' }));
    assert.deepEqual(progressCalls, [
        { pct: 0, msg: 'Test abc-123 was disconnected. Clean up to start a new test.' },
    ]);
});

test('showDisconnectedCleanupUI preserves behavior for valid testInfo', () => {
    const { app, elements, progressCalls } = loadAppContext();
    app.showDisconnectedCleanupUI({ test_id: 'job-42' });
    assert.deepEqual(progressCalls, [
        { pct: 0, msg: 'Test job-42 was disconnected. Clean up to start a new test.' },
    ]);
    assert.equal(elements.get('progressSection').classList.contains('hidden'), false);
    assert.equal(elements.get('stopTest').classList.contains('hidden'), false);
});
