const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const testControlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function createMockElement(id = '') {
    const classes = new Set();
    const listeners = {};
    return {
        id,
        className: '',
        innerHTML: '',
        classList: {
            add(c) { classes.add(c); },
            remove(c) { classes.delete(c); },
            contains(c) { return classes.has(c); },
        },
        addEventListener(event, fn) { listeners[event] = fn; },
        cloneNode() { return createMockElement(this.id); },
        replaceWith() {},
    };
}

function loadAppContext() {
    const elements = new Map();
    const appended = [];

    const document = {
        getElementById(id) {
            return elements.get(id) || null;
        },
        createElement(tag) {
            const el = createMockElement();
            el.tagName = tag;
            return el;
        },
        body: {
            appendChild(el) {
                appended.push(el);
                if (el.id) elements.set(el.id, el);
            },
        },
    };

    const sandbox = vm.createContext({
        document,
        console: { ...console, error() {} },
        Date,
        Math,
        Number,
        JSON,
        Error,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${testControlSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app.selectedTestType = 'quick_max_speed';
    app._escapeHTML = (s) => String(s ?? '');
    app.getTestDisplayName = (t) => `Display:${t}`;
    app.formatDuration = (s) => `${s}s`;
    app.stopTest = () => {};

    return { app, elements, appended };
}

test('showBackgroundTestNotice handles null or undefined testInfo without crashing', () => {
    for (const badInfo of [null, undefined, 'invalid']) {
        const { app, elements } = loadAppContext();
        assert.doesNotThrow(() => app.showBackgroundTestNotice(badInfo));
        const notice = elements.get('backgroundTestNotice');
        assert.ok(notice);
        assert.match(notice.innerHTML, /Display:quick_max_speed/);
        assert.match(notice.innerHTML, /0\.0% complete/);
        assert.match(notice.innerHTML, /Elapsed: 0s/);
        assert.match(notice.innerHTML, /Remaining: 0s/);
    }
});

test('showBackgroundTestNotice falls back to 0.0% for NaN and Infinity progress', () => {
    for (const badProgress of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, '50']) {
        const { app, elements } = loadAppContext();
        app.showBackgroundTestNotice({
            test_type: 'qlab_prores_422_show',
            progress: badProgress,
            elapsed_time: 10,
            remaining_time: 50,
        });
        const notice = elements.get('backgroundTestNotice');
        assert.ok(notice);
        assert.match(notice.innerHTML, /0\.0% complete/);
        assert.doesNotMatch(notice.innerHTML, /NaN|Infinity/);
    }
});

test('showBackgroundTestNotice renders valid testInfo unchanged', () => {
    const { app, elements } = loadAppContext();
    app.showBackgroundTestNotice({
        test_type: 'qlab_prores_422_show',
        progress: 42.5,
        elapsed_time: 120,
        remaining_time: 180,
    });
    const notice = elements.get('backgroundTestNotice');
    assert.ok(notice);
    assert.match(notice.innerHTML, /Display:qlab_prores_422_show/);
    assert.match(notice.innerHTML, /42\.5% complete/);
    assert.match(notice.innerHTML, /Elapsed: 120s/);
    assert.match(notice.innerHTML, /Remaining: 180s/);
});
