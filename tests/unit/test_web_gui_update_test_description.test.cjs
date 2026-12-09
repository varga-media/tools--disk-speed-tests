const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createUpdateDescriptionContext() {
    const descEl = { innerHTML: '' };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document: {
            getElementById(id) {
                if (id === 'testDescription') return descEl;
                return null;
            },
            querySelector() {
                return null;
            },
            createElement() {
                let text = '';
                return {
                    set textContent(v) {
                        text = String(v)
                            .replace(/&/g, '&amp;')
                            .replace(/</g, '&lt;')
                            .replace(/>/g, '&gt;');
                    },
                    get innerHTML() {
                        return text;
                    },
                };
            },
        },
        Math,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedTestType = null;
    app.testsCatalog = null;

    return { app, descEl };
}

test('updateTestDescription ignores inherited Object.prototype properties in catalog and staticMap', () => {
    const { app, descEl } = createUpdateDescriptionContext();

    // Without catalog (hits staticMap['constructor'] -> Object function if unguarded)
    app.selectedTestType = 'constructor';
    app.testsCatalog = null;
    app.updateTestDescription();
    assert.ok(
        descEl.innerHTML.includes('<strong>constructor</strong>'),
        `Expected literal "constructor" title, got: ${descEl.innerHTML}`,
    );
    assert.ok(
        !descEl.innerHTML.includes('<strong>Object</strong>'),
        `Must not resolve Object.prototype.constructor, got: ${descEl.innerHTML}`,
    );

    // With catalog (hits catalog['constructor'] -> Object function if unguarded)
    app.testsCatalog = { tests: { quick_max_mix: { name: 'Quick Max Mix' } } };
    app.updateTestDescription();
    assert.ok(
        descEl.innerHTML.includes('<strong>constructor</strong>'),
        `Expected literal "constructor" title with catalog, got: ${descEl.innerHTML}`,
    );
    assert.ok(
        !descEl.innerHTML.includes('<strong>Object</strong>'),
        `Must not resolve catalog Object.prototype.constructor, got: ${descEl.innerHTML}`,
    );
});

test('updateTestDescription falls back safely when catalog entry is non-object', () => {
    const { app, descEl } = createUpdateDescriptionContext();
    app.selectedTestType = 'quick_max_speed';
    app.testsCatalog = { tests: { quick_max_speed: 'malformed' } };

    app.updateTestDescription();
    assert.ok(descEl.innerHTML.includes('<strong>Quick Max Speed Test</strong>'));
    assert.ok(descEl.innerHTML.includes('Duration: 1 minutes'));
});

test('updateTestDescription preserves valid catalog, staticMap, and empty-selection behavior', () => {
    const { app, descEl } = createUpdateDescriptionContext();

    // Empty selection
    app.selectedTestType = null;
    app.updateTestDescription();
    assert.ok(descEl.innerHTML.includes('Select a test to see details.'));

    // Valid catalog entry
    app.selectedTestType = 'quick_max_mix';
    app.testsCatalog = {
        tests: {
            quick_max_mix: {
                display_label: 'Test 1',
                name: 'Quick Max Mix Test',
                description: 'Fast mixed workload',
                duration: 300,
            },
        },
    };
    app.updateTestDescription();
    assert.ok(descEl.innerHTML.includes('<strong>Test 1: Quick Max Mix Test</strong>'));
    assert.ok(descEl.innerHTML.includes('<p>Fast mixed workload</p>'));
    assert.ok(descEl.innerHTML.includes('Duration: 5 minutes'));

    // Valid staticMap fallback when catalog is null
    app.selectedTestType = 'quick_max_speed';
    app.testsCatalog = null;
    app.updateTestDescription();
    assert.ok(descEl.innerHTML.includes('<strong>Quick Max Speed Test</strong>'));
    assert.ok(descEl.innerHTML.includes('Duration: 1 minutes'));
});
