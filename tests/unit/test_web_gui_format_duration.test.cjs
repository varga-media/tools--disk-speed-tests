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

test('formatDuration returns --:-- for non-finite, non-numeric, or non-positive values instead of NaNs/Infinityh', () => {
    const app = loadApp();
    for (const bad of [null, undefined, 0, -5, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, 'abc', {}]) {
        assert.equal(app.formatDuration(bad), '--:--', String(bad));
    }
});

test('formatDuration happy path formats seconds, minutes, and hours', () => {
    const app = loadApp();
    assert.equal(app.formatDuration(45), '45s');
    assert.equal(app.formatDuration(125), '2m 5s');
    assert.equal(app.formatDuration(3665), '1h 1m');
});
