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

test('getTestDisplayName returns fallback string for nullish, empty, or non-string inputs', () => {
    const app = loadApp();
    for (const bad of [null, undefined, '', '   ', 123, {}]) {
        assert.equal(app.getTestDisplayName(bad), 'Unknown Test', String(bad));
    }
});

test('getTestDisplayName does not leak Object.prototype properties for inherited keys', () => {
    const app = loadApp();
    for (const key of ['toString', 'constructor', 'valueOf']) {
        assert.equal(app.getTestDisplayName(key), key);
    }
});

test('getTestDisplayName preserves known display names and unknown custom test IDs', () => {
    const app = loadApp();
    assert.equal(app.getTestDisplayName('quick_max_speed'), 'Quick Max Speed Test');
    assert.equal(app.getTestDisplayName('qlab_prores_422_show'), 'ProRes 422 Show Simulation');
    assert.equal(app.getTestDisplayName('qlab_prores_hq_show'), 'ProRes HQ Show Simulation');
    assert.equal(app.getTestDisplayName('thermal_maximum_analyser'), 'Thermal Maximum Analyser');
    assert.equal(app.getTestDisplayName('custom_my_test'), 'custom_my_test');
});
