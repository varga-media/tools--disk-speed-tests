const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const appSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app.js'), 'utf8');

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function makeElement(id, initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        id,
        textContent: '',
        innerHTML: '',
        classList: {
            add(cls) { classes.add(cls); },
            remove(cls) { classes.delete(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };
}

function loadAppContext(testsCatalog) {
    const modal = makeElement('patternInfoModal', ['hidden']);
    const title = makeElement('modalTitle');
    const body = makeElement('modalBody');
    const elements = { patternInfoModal: modal, modalTitle: title, modalBody: body };

    const document = {
        addEventListener() {},
        getElementById(id) {
            return Object.prototype.hasOwnProperty.call(elements, id) ? elements[id] : null;
        },
        createElement() {
            let text = '';
            return {
                set textContent(v) { text = String(v ?? ''); },
                get innerHTML() { return escapeHtml(text); },
            };
        },
    };

    const window = {
        app: {
            testsCatalog,
            _escapeHTML: escapeHtml,
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document,
        window,
    });
    vm.runInContext(appSource, sandbox);

    return { showPatternInfo: sandbox.showPatternInfo, modal, title, body };
}

test('showPatternInfo ignores inherited Object.prototype keys in testsCatalog', () => {
    const { showPatternInfo, modal, title, body } = loadAppContext({
        tests: {
            quick_max_mix: { name: 'Quick Max Mix', description: 'Fast test', duration: 300 },
        },
    });

    showPatternInfo('toString');
    assert.equal(title.textContent, 'Test Information');
    assert.equal(body.innerHTML, '<p>Information not available for this test type.</p>');
    assert.equal(modal.classList.contains('hidden'), false);

    showPatternInfo('constructor');
    assert.equal(title.textContent, 'Test Information');
    assert.equal(body.innerHTML, '<p>Information not available for this test type.</p>');
});

test('showPatternInfo ignores non-object catalog entries and non-string test types', () => {
    const { showPatternInfo, title, body } = loadAppContext({
        tests: {
            bad_entry: 'not-an-object',
        },
    });

    showPatternInfo('bad_entry');
    assert.equal(title.textContent, 'Test Information');
    assert.equal(body.innerHTML, '<p>Information not available for this test type.</p>');

    showPatternInfo(null);
    assert.equal(title.textContent, 'Test Information');
    assert.equal(body.innerHTML, '<p>Information not available for this test type.</p>');
});

test('showPatternInfo renders valid catalog entries and legacy fallback unchanged', () => {
    const { showPatternInfo, modal, title, body } = loadAppContext({
        tests: {
            quick_max_mix: {
                display_label: 'Test 1',
                name: 'Quick Max Mix',
                description: 'Fast mixed workload',
                duration: 300,
            },
        },
    });

    showPatternInfo('quick_max_mix');
    assert.equal(title.textContent, 'Quick Max Mix');
    assert.match(body.innerHTML, /Test 1: Quick Max Mix/);
    assert.match(body.innerHTML, /Fast mixed workload/);
    assert.match(body.innerHTML, /5 Minuten/);
    assert.equal(modal.classList.contains('hidden'), false);

    showPatternInfo('quick_max_speed');
    assert.equal(title.textContent, 'Quick Max Speed Test');
    assert.match(body.innerHTML, /Basic disk performance check/);
});
