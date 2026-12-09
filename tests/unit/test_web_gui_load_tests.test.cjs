const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function loadApp({ fetchImpl, radioBySelector = {} }) {
    const warnings = [];
    const document = {
        querySelector(selector) {
            return Object.prototype.hasOwnProperty.call(radioBySelector, selector)
                ? radioBySelector[selector]
                : null;
        },
    };

    const sandbox = vm.createContext({
        console: {
            ...console,
            error() {},
            warn(...args) {
                warnings.push(args);
            },
        },
        document,
        fetch: fetchImpl,
    });
    vm.runInContext(`${coreSource}\n${disksSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedTestType = null;
    app.renderCalls = [];
    app.updateUICount = 0;
    app.updateDescCount = 0;
    app.renderTestOptions = (tests, order) => {
        app.renderCalls.push({ tests, order });
    };
    app.updateUI = () => {
        app.updateUICount += 1;
    };
    app.updateTestDescription = () => {
        app.updateDescCount += 1;
    };
    return { app, warnings };
}

test('loadTests rejects non-array order and does not corrupt selectedTestType with first character', async () => {
    const { app, warnings } = loadApp({
        fetchImpl: async () => ({
            json: async () => ({
                success: true,
                tests: { quick_max_mix: { name: 'Quick Max Mix' } },
                order: 'quick_max_mix',
            }),
        }),
    });

    await app.loadTests();

    assert.equal(app.selectedTestType, null);
    assert.equal(app.renderCalls.length, 0);
    assert.equal(app.updateUICount, 0);
    assert.equal(app.updateDescCount, 0);
    assert.equal(warnings.length, 1);
});

test('loadTests rejects non-object or array tests payload without rendering', async () => {
    for (const badTests of [[], 'invalid', null]) {
        const { app, warnings } = loadApp({
            fetchImpl: async () => ({
                json: async () => ({
                    success: true,
                    tests: badTests,
                    order: ['quick_max_mix'],
                }),
            }),
        });

        await app.loadTests();

        assert.equal(app.selectedTestType, null);
        assert.equal(app.renderCalls.length, 0);
        assert.equal(warnings.length, 1);
    }
});

test('loadTests renders options and selects first test for valid API response', async () => {
    const firstRadio = { checked: false };
    const sampleTests = { quick_max_mix: { name: 'Quick Max Mix' } };
    const sampleOrder = ['quick_max_mix'];
    const { app, warnings } = loadApp({
        fetchImpl: async () => ({
            json: async () => ({
                success: true,
                tests: sampleTests,
                order: sampleOrder,
            }),
        }),
        radioBySelector: {
            'input[name="testType"][value="quick_max_mix"]': firstRadio,
        },
    });

    await app.loadTests();

    assert.equal(warnings.length, 0);
    assert.equal(app.renderCalls.length, 1);
    assert.deepEqual(app.renderCalls[0], { tests: sampleTests, order: sampleOrder });
    assert.equal(app.selectedTestType, 'quick_max_mix');
    assert.equal(firstRadio.checked, true);
    assert.equal(app.updateUICount, 1);
    assert.equal(app.updateDescCount, 1);
});
