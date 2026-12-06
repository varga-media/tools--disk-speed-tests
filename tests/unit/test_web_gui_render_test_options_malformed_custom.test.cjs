const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function makeElement(tag = 'div') {
    const classes = new Set();
    return {
        tagName: tag,
        id: '',
        className: '',
        innerHTML: '',
        textContent: '',
        value: '',
        checked: false,
        style: {},
        children: [],
        classList: {
            add: (c) => classes.add(c),
            remove: (c) => classes.delete(c),
            has: (c) => classes.has(c),
        },
        appendChild(child) {
            this.children.push(child);
            return child;
        },
        addEventListener() {},
    };
}

function makeTemplateClone() {
    const radio = makeElement('input');
    const label = makeElement('span');
    const desc = makeElement('p');
    const duration = makeElement('div');
    const card = makeElement('div');
    const badge = makeElement('span');
    const infoIcon = makeElement('button');
    const map = {
        'input[type="radio"]': radio,
        '.test-label': label,
        '.test-description': desc,
        '.test-duration': duration,
        '.test-card': card,
        '.badge': badge,
        '.info-icon': infoIcon,
    };
    return {
        radio,
        label,
        desc,
        duration,
        card,
        querySelector(sel) {
            return map[sel] || null;
        },
    };
}

function makeApp(customTests) {
    const container = makeElement('div');
    const template = {
        content: {
            cloneNode: () => makeTemplateClone(),
        },
    };
    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document: {
            querySelector: (sel) => (sel === '.test-types' ? container : null),
            getElementById: (id) => (id === 'test-option-template' ? template : null),
            createElement: (tag) => makeElement(tag),
        },
        Date,
        Math,
        Number,
        JSON,
        Array,
        Object,
        Error,
    });
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`, sandbox);
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.customTests = customTests;
    app.selectedTestType = null;
    app.bindTestTypeListeners = () => {};
    app.updateTestDescription = () => {};
    return { app, container };
}

test('renderTestOptions skips malformed customTests entries without crashing', () => {
    const { app, container } = makeApp({
        bad_null: null,
        bad_primitive: 'corrupt',
        bad_no_params: { name: 'Legacy' },
        bad_null_params: { name: 'NullParams', params: null },
        valid_custom: {
            name: 'Valid Custom',
            params: { block_size: '1M', rw_mix: 100, numjobs: 2, duration: 120 },
        },
    });

    app.renderTestOptions(
        { quick_max_mix: { name: 'Quick', display_label: 'Test 1', description: 'Desc', duration: 60 } },
        ['quick_max_mix']
    );

    // 1 built-in test + 1 valid custom test + 1 "Create Custom Test" button
    assert.equal(container.children.length, 3);
    assert.equal(container.children[1].label.textContent, 'Valid Custom');
    assert.equal(container.children[1].desc.textContent, '1M blocks, 100% Read, 2 jobs');
    assert.equal(container.children[1].duration.textContent, '⏱️ Duration: 2m');
    assert.equal(container.children[2].id, 'createCustomTestBtn');
});
