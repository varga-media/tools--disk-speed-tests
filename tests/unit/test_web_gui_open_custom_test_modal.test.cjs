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

test('openCustomTestModal does not throw when customTestModal element is missing', () => {
    const app = loadApp({});
    assert.doesNotThrow(() => app.openCustomTestModal());
});

test('openCustomTestModal removes hidden class when customTestModal element exists', () => {
    const classes = new Set(['hidden', 'modal']);
    const modal = {
        classList: {
            remove(cls) { classes.delete(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };

    const app = loadApp({ customTestModal: modal });
    app.openCustomTestModal();
    assert.equal(modal.classList.contains('hidden'), false);
    assert.equal(modal.classList.contains('modal'), true);
});
