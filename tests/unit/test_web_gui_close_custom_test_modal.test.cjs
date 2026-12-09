const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function loadApp(elementsById) {
    const document = {
        getElementById(id) {
            return Object.prototype.hasOwnProperty.call(elementsById, id) ? elementsById[id] : null;
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('closeCustomTestModal does not throw when modal, form, or rwMixValue elements are missing', () => {
    const appEmpty = loadApp({});
    assert.doesNotThrow(() => appEmpty.closeCustomTestModal());

    const classes = new Set();
    const modalOnly = {
        classList: {
            add(cls) { classes.add(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };
    const appModalOnly = loadApp({ customTestModal: modalOnly });
    assert.doesNotThrow(() => appModalOnly.closeCustomTestModal());
    assert.equal(modalOnly.classList.contains('hidden'), true);

    let resetCalls = 0;
    const formOnly = {
        reset() { resetCalls += 1; },
    };
    const appFormOnly = loadApp({ customTestForm: formOnly });
    assert.doesNotThrow(() => appFormOnly.closeCustomTestModal());
    assert.equal(resetCalls, 1);

    const rwMixOnly = { textContent: '80' };
    const appRwMixOnly = loadApp({ rwMixValue: rwMixOnly });
    assert.doesNotThrow(() => appRwMixOnly.closeCustomTestModal());
    assert.equal(rwMixOnly.textContent, '50');
});

test('closeCustomTestModal hides modal, resets form, and restores rwMixValue when all elements exist', () => {
    const classes = new Set();
    let resetCalls = 0;
    const modal = {
        classList: {
            add(cls) { classes.add(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };
    const form = {
        reset() { resetCalls += 1; },
    };
    const rwMixValue = { textContent: '75' };

    const app = loadApp({
        customTestModal: modal,
        customTestForm: form,
        rwMixValue,
    });

    app.closeCustomTestModal();
    assert.equal(modal.classList.contains('hidden'), true);
    assert.equal(resetCalls, 1);
    assert.equal(rwMixValue.textContent, '50');
});
