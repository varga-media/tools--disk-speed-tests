const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const setupSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-setup.js'), 'utf8');

function makeElement(id, initialClasses = [], textContent = '') {
    const classes = new Set(initialClasses);
    return {
        id,
        textContent,
        classList: {
            add(cls) { classes.add(cls); },
            remove(cls) { classes.delete(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };
}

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
    vm.runInContext(`${coreSource}\n${setupSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('showSetupError does not throw when setupErrorMessage element is missing', () => {
    const app = loadApp({});
    assert.doesNotThrow(() => app.showSetupError('Installation failed: timeout'));
    assert.doesNotThrow(() => app.showSetupError(''));
    assert.doesNotThrow(() => app.showSetupError(null));
});

test('showSetupError sets message text and reveals element when present', () => {
    const errorEl = makeElement('setupErrorMessage', ['hidden'], '');
    const app = loadApp({ setupErrorMessage: errorEl });

    app.showSetupError('Validation failed: fio_availability');
    assert.equal(errorEl.textContent, 'Validation failed: fio_availability');
    assert.equal(errorEl.classList.contains('hidden'), false);
});
