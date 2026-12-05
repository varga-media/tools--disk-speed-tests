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

test('sanitizeForFileName handles non-string values without throwing TypeError', () => {
    const app = loadApp();
    for (const bad of [12345, {}, ['disk'], null, undefined]) {
        assert.equal(app.sanitizeForFileName(bad), 'unknown', String(bad));
    }
});

test('sanitizeForFileName falls back to unknown when input has only stripped characters', () => {
    const app = loadApp();
    for (const emptyLike of ['', '   ', '///!!!@@@']) {
        assert.equal(app.sanitizeForFileName(emptyLike), 'unknown', JSON.stringify(emptyLike));
    }
});

test('sanitizeForFileName happy path preserves safe filename characters and collapses separators', () => {
    const app = loadApp();
    assert.equal(app.sanitizeForFileName('  Samsung SSD 990 Pro!  '), 'Samsung_SSD_990_Pro');
    assert.equal(app.sanitizeForFileName('disk-01_test.csv'), 'disk-01_test.csv');
});
