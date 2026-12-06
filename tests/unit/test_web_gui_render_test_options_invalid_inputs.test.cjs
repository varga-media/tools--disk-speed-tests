const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createRenderOptionsContext() {
    const appended = [];
    const container = {
        innerHTML: '',
        appendChild(node) {
            appended.push(node);
        },
    };

    const template = {
        content: {
            cloneNode() {
                const radio = { value: '', checked: false };
                const label = { textContent: '' };
                const cardClasses = new Set();
                const badgeClasses = new Set(['hidden']);
                const card = {
                    classList: {
                        add(c) { cardClasses.add(c); },
                        contains(c) { return cardClasses.has(c); },
                    },
                    appendChild() {},
                };
                const badge = {
                    classList: {
                        remove(c) { badgeClasses.delete(c); },
                        contains(c) { return badgeClasses.has(c); },
                    },
                };
                const infoIcon = { onclick: null, style: {} };
                const desc = { textContent: '' };
                const duration = { textContent: '' };
                return {
                    radio,
                    label,
                    card,
                    badge,
                    infoIcon,
                    desc,
                    duration,
                    querySelector(selector) {
                        if (selector === 'input[type="radio"]') return radio;
                        if (selector === '.test-label') return label;
                        if (selector === '.test-card') return card;
                        if (selector === '.badge') return badge;
                        if (selector === '.info-icon') return infoIcon;
                        if (selector === '.test-description') return desc;
                        if (selector === '.test-duration') return duration;
                        return null;
                    },
                };
            },
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document: {
            querySelector(selector) {
                if (selector === '.test-types') return container;
                return null;
            },
            getElementById(id) {
                if (id === 'test-option-template') return template;
                return null;
            },
            createElement() {
                return {
                    className: '',
                    id: '',
                    innerHTML: '',
                    addEventListener() {},
                };
            },
        },
        Date,
        Math,
        JSON,
        Error,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedTestType = null;
    app.customTests = {};
    app.bindTestTypeListeners = () => {};
    app.updateTestDescription = () => {};

    return { app, appended };
}

test('renderTestOptions handles non-array order and null/invalid testsById without throwing', () => {
    const { app, appended } = createRenderOptionsContext();

    assert.doesNotThrow(() => {
        app.renderTestOptions({ quick_max_mix: { name: 'Quick' } }, { not: 'an-array' });
    });
    assert.equal(JSON.stringify(app.testsCatalog), JSON.stringify({
        tests: { quick_max_mix: { name: 'Quick' } },
        order: [],
    }));
    assert.equal(appended.length, 1); // Only the "Create Custom Test" button

    appended.length = 0;
    assert.doesNotThrow(() => {
        app.renderTestOptions(null, ['quick_max_mix']);
    });
    assert.equal(JSON.stringify(app.testsCatalog), JSON.stringify({
        tests: {},
        order: ['quick_max_mix'],
    }));
    assert.equal(appended.length, 2); // 1 fallback test option + Create Custom Test button
    assert.equal(appended[0].radio.value, 'quick_max_mix');
    assert.equal(appended[0].label.textContent, 'quick_max_mix: quick_max_mix');
});

test('renderTestOptions preserves normal rendering for valid testsById and order', () => {
    const { app, appended } = createRenderOptionsContext();
    app.selectedTestType = 'quick_max_mix';

    const testsById = {
        quick_max_mix: {
            display_label: 'Test 1',
            name: 'Quick Max Mix',
            description: 'Fast mixed workload',
            duration: 300,
        },
    };
    const order = ['quick_max_mix'];

    app.renderTestOptions(testsById, order);

    assert.equal(JSON.stringify(app.testsCatalog), JSON.stringify({ tests: testsById, order }));
    assert.equal(appended.length, 2); // 1 test option + Create Custom Test button
    assert.equal(appended[0].radio.value, 'quick_max_mix');
    assert.equal(appended[0].radio.checked, true);
    assert.equal(appended[0].label.textContent, 'Test 1: Quick Max Mix');
    assert.equal(appended[0].desc.textContent, 'Fast mixed workload');
    assert.equal(appended[0].duration.textContent, '⏱️ Dauer: 5 Minuten');
});
