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

test('performance helpers do not leak Object.prototype properties for inherited keys', () => {
    const app = loadApp();
    for (const key of ['toString', 'constructor', 'valueOf']) {
        assert.equal(app.getPerformanceClass(key), 'warning', `class(${key})`);
        assert.equal(app.getPerformanceMessage(key), '❓ Unknown Performance', `message(${key})`);
        assert.equal(app.getPerformanceIcon(key), '❓', `icon(${key})`);
    }
});

test('performance helpers return fallbacks for nullish, empty, or unknown values', () => {
    const app = loadApp();
    for (const bad of [null, undefined, '', 'unknown', 123]) {
        assert.equal(app.getPerformanceClass(bad), 'warning', `class(${String(bad)})`);
        assert.equal(app.getPerformanceMessage(bad), '❓ Unknown Performance', `message(${String(bad)})`);
        assert.equal(app.getPerformanceIcon(bad), '❓', `icon(${String(bad)})`);
    }
});

test('performance helpers preserve valid mappings for known performance levels', () => {
    const app = loadApp();
    assert.equal(app.getPerformanceClass('excellent'), 'excellent');
    assert.equal(app.getPerformanceClass('good'), 'warning');
    assert.equal(app.getPerformanceClass('fair'), 'warning');
    assert.equal(app.getPerformanceClass('poor'), 'danger');

    assert.equal(app.getPerformanceMessage('excellent'), '✅ Excellent for QLab');
    assert.equal(app.getPerformanceMessage('good'), '✅ Good for QLab');
    assert.equal(app.getPerformanceMessage('fair'), '⚠️ Fair for QLab');
    assert.equal(app.getPerformanceMessage('poor'), '❌ Poor for QLab');

    assert.equal(app.getPerformanceIcon('excellent'), '✅');
    assert.equal(app.getPerformanceIcon('good'), '✅');
    assert.equal(app.getPerformanceIcon('fair'), '⚠️');
    assert.equal(app.getPerformanceIcon('poor'), '❌');
});
