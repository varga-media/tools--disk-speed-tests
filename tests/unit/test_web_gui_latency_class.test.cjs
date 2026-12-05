const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');

function loadApp() {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        Math,
        Number,
        String,
        Date,
    });
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);
    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('getLatencyClass returns danger for null, non-number, non-finite, or negative latency', () => {
    const app = loadApp();
    for (const bad of [null, undefined, '', '1', -1, -0.5, NaN, Infinity, -Infinity]) {
        assert.equal(app.getLatencyClass(bad), 'danger', String(bad));
    }
});

test('getLatencyClass happy path classifies valid non-negative latency thresholds', () => {
    const app = loadApp();
    assert.equal(app.getLatencyClass(0), 'excellent');
    assert.equal(app.getLatencyClass(2), 'excellent');
    assert.equal(app.getLatencyClass(5), 'good');
    assert.equal(app.getLatencyClass(10), 'warning');
    assert.equal(app.getLatencyClass(12.5), 'danger');
});
