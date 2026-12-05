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

test('getQLabPerformanceTier returns BASIC for zero or negative requiredBW', () => {
    const app = loadApp();
    for (const [cur, req] of [[0, 0], [100, 0], [300, -10], [-5, -10]]) {
        const res = app.getQLabPerformanceTier(cur, req);
        assert.equal(res.tier, 'BASIC', `${cur}, ${req}`);
        assert.equal(res.class, 'danger', `${cur}, ${req}`);
    }
});

test('getQLabPerformanceTier returns BASIC for non-number or nullish inputs', () => {
    const app = loadApp();
    for (const [cur, req] of [['300', 220], [100, null], [100, ''], [null, 0], [undefined, 220], [220, undefined]]) {
        const res = app.getQLabPerformanceTier(cur, req);
        assert.equal(res.tier, 'BASIC', `${cur}, ${req}`);
        assert.equal(res.class, 'danger', `${cur}, ${req}`);
    }
});

test('getQLabPerformanceTier returns BASIC for non-finite or negative currentBW/requiredBW', () => {
    const app = loadApp();
    for (const [cur, req] of [[Infinity, 220], [-1, 220], [NaN, 220], [220, NaN], [220, Infinity], [220, -Infinity]]) {
        const res = app.getQLabPerformanceTier(cur, req);
        assert.equal(res.tier, 'BASIC', `${cur}, ${req}`);
        assert.equal(res.class, 'danger', `${cur}, ${req}`);
    }
});

test('getQLabPerformanceTier happy path classifies valid bandwidth thresholds', () => {
    const app = loadApp();
    const cases = [
        [264, 220, 'FLAGSHIP', '✅ Excellent for QLab', 'excellent'],
        [231, 220, 'PROFESSIONAL', '✅ Good for QLab', 'good'],
        [220, 220, 'STANDARD', '⚠️ Fair for QLab', 'warning'],
        [219.9, 220, 'BASIC', '❌ Poor for QLab', 'danger'],
        [0, 220, 'BASIC', '❌ Poor for QLab', 'danger'],
    ];
    for (const [cur, req, tier, message, cls] of cases) {
        const res = app.getQLabPerformanceTier(cur, req);
        assert.equal(res.tier, tier, `${cur}, ${req}`);
        assert.equal(res.message, message, `${cur}, ${req}`);
        assert.equal(res.class, cls, `${cur}, ${req}`);
    }
});
