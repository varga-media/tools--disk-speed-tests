const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');

function makeElement(id, initialClasses = [], innerHTML = '') {
    const classes = new Set(initialClasses);
    return {
        id,
        innerHTML,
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
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('toggleArchitectureDetails does not throw when required DOM elements are missing', () => {
    const appEmpty = loadApp({});
    assert.doesNotThrow(() => appEmpty.toggleArchitectureDetails());

    const detailsOnly = makeElement('architectureDetails', ['hidden']);
    const appDetailsOnly = loadApp({ architectureDetails: detailsOnly });
    assert.doesNotThrow(() => appDetailsOnly.toggleArchitectureDetails());
    assert.equal(detailsOnly.classList.contains('hidden'), true);

    const buttonOnly = makeElement('toggleArchitecture', [], 'initial');
    const appButtonOnly = loadApp({ toggleArchitecture: buttonOnly });
    assert.doesNotThrow(() => appButtonOnly.toggleArchitectureDetails());
    assert.equal(buttonOnly.innerHTML, 'initial');
});

test('toggleArchitectureDetails toggles visibility and updates button label for valid elements', () => {
    const details = makeElement('architectureDetails', ['hidden']);
    const button = makeElement(
        'toggleArchitecture',
        [],
        '<i class="fas fa-info-circle"></i> Show Architecture Details',
    );
    const app = loadApp({ architectureDetails: details, toggleArchitecture: button });

    app.toggleArchitectureDetails();
    assert.equal(details.classList.contains('hidden'), false);
    assert.equal(button.innerHTML, '<i class="fas fa-info-circle"></i> Hide Architecture Details');

    app.toggleArchitectureDetails();
    assert.equal(details.classList.contains('hidden'), true);
    assert.equal(button.innerHTML, '<i class="fas fa-info-circle"></i> Show Architecture Details');
});
