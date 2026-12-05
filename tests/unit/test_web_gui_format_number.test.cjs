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

test('formatNumber returns 0.0 for nullish, non-numeric, or non-finite values without throwing TypeError', () => {
    const app = loadApp();
    for (const bad of [null, undefined, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, '123', {}]) {
        assert.equal(app.formatNumber(bad), '0.0', String(bad));
    }
});

test('formatNumber happy path formats sub-thousand, K, and M numbers with one decimal', () => {
    const app = loadApp();
    assert.equal(app.formatNumber(0), '0.0');
    assert.equal(app.formatNumber(42.36), '42.4');
    assert.equal(app.formatNumber(1500), '1.5K');
    assert.equal(app.formatNumber(2500000), '2.5M');
});
