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

test('renderTestOptions omits duration text for non-finite, null, empty, or non-positive custom durations', () => {
    const { app, container } = makeApp({
        custom_null: { name: 'Null Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: null } },
        custom_missing: { name: 'Missing Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1 } },
        custom_nan: { name: 'NaN Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: 'abc' } },
        custom_empty: { name: 'Empty Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: '' } },
        custom_zero: { name: 'Zero Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: 0 } },
        custom_neg: { name: 'Neg Dur', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: -10 } },
    });

    app.renderTestOptions({}, []);

    const renderedCustom = container.children.slice(0, 6);
    assert.equal(renderedCustom.length, 6);
    for (const card of renderedCustom) {
        assert.equal(card.duration.textContent, '');
    }
});

test('renderTestOptions formats valid custom durations in seconds and minutes identically', () => {
    const { app, container } = makeApp({
        custom_short: { name: 'Short', params: { block_size: '4K', rw_mix: 50, numjobs: 1, duration: 20 } },
        custom_long: { name: 'Long', params: { block_size: '1M', rw_mix: 70, numjobs: 4, duration: 120 } },
    });

    app.renderTestOptions({}, []);

    assert.equal(container.children[0].duration.textContent, '⏱️ Duration: 20s');
    assert.equal(container.children[1].duration.textContent, '⏱️ Duration: 2m');
});
