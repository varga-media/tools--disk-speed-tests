const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const appSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app.js'), 'utf8');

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

function loadAppContext(elements) {
    const document = {
        addEventListener() {},
        getElementById(id) {
            return Object.prototype.hasOwnProperty.call(elements, id) ? elements[id] : null;
        },
        createElement() {
            let text = '';
            return {
                set textContent(v) { text = String(v ?? ''); },
                get innerHTML() { return text; },
            };
        },
    };

    const window = {
        app: {
            testsCatalog: {
                tests: {
                    quick_max_mix: { name: 'Quick Max Mix', description: 'Fast test', duration: 300 },
                },
            },
            _escapeHTML: (v) => String(v ?? ''),
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document,
        window,
    });
    vm.runInContext(appSource, sandbox);

    return {
        showPatternInfo: sandbox.showPatternInfo,
        closePatternInfo: sandbox.closePatternInfo,
    };
}

test('showPatternInfo returns safely when required modal DOM elements are missing', () => {
    const modal = makeElement('patternInfoModal', ['hidden']);
    const title = makeElement('modalTitle');
    const body = makeElement('modalBody');

    const missingModal = loadAppContext({ modalTitle: title, modalBody: body });
    assert.doesNotThrow(() => missingModal.showPatternInfo('quick_max_mix'));

    const missingTitle = loadAppContext({ patternInfoModal: modal, modalBody: body });
    assert.doesNotThrow(() => missingTitle.showPatternInfo('quick_max_mix'));

    const missingBody = loadAppContext({ patternInfoModal: modal, modalTitle: title });
    assert.doesNotThrow(() => missingBody.showPatternInfo('quick_max_mix'));
    assert.equal(modal.classList.contains('hidden'), true);
});

test('closePatternInfo returns safely when modal DOM element is missing and hides it when present', () => {
    const missingModal = loadAppContext({});
    assert.doesNotThrow(() => missingModal.closePatternInfo());

    const modal = makeElement('patternInfoModal', []);
    const withModal = loadAppContext({ patternInfoModal: modal });
    assert.doesNotThrow(() => withModal.closePatternInfo());
    assert.equal(modal.classList.contains('hidden'), true);
});
