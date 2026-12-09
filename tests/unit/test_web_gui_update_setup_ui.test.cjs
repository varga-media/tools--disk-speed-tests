const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const setupSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-setup.js'), 'utf8');

function makeElement() {
    const classes = new Set();
    return {
        textContent: '',
        disabled: false,
        classList: {
            add(c) { classes.add(c); },
            remove(c) { classes.delete(c); },
            toggle(c, force) {
                if (force === undefined) {
                    if (classes.has(c)) classes.delete(c);
                    else classes.add(c);
                } else if (force) {
                    classes.add(c);
                } else {
                    classes.delete(c);
                }
            },
            contains(c) { return classes.has(c); },
        },
    };
}

function loadSetupApp(initialState = {}) {
    const elements = new Map();
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, makeElement());
                return elements.get(id);
            },
        },
        JSON,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${setupSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.currentTab = 'setup';
    app.setupState = {
        systemStatus: 'checked',
        fioAvailable: false,
        fioWorking: false,
        diskAccess: true,
        setupStep: 2,
        installationInProgress: false,
        ...initialState,
    };
    return { app, elements };
}

test('updateSetupUI enables startInstallation only on step 2 when not installing', () => {
    const { app, elements } = loadSetupApp({ setupStep: 2, installationInProgress: false });
    app.updateSetupUI();
    assert.equal(elements.get('startInstallation').disabled, false);
    assert.equal(elements.get('runValidation').disabled, true);

    app.setupState.installationInProgress = true;
    app.updateSetupUI();
    assert.equal(elements.get('startInstallation').disabled, true);

    app.setupState.installationInProgress = false;
    app.setupState.setupStep = 1;
    app.updateSetupUI();
    assert.equal(elements.get('startInstallation').disabled, true);
    assert.equal(elements.get('runValidation').disabled, true);
});

test('updateSetupUI disables startInstallation on steps 3 and 4 while preserving runValidation behavior', () => {
    const { app, elements } = loadSetupApp({
        fioAvailable: true,
        fioWorking: true,
        setupStep: 3,
        installationInProgress: false,
    });
    app.updateSetupUI();
    assert.equal(elements.get('startInstallation').disabled, true);
    assert.equal(elements.get('runValidation').disabled, false);

    app.setupState.setupStep = 4;
    app.updateSetupUI();
    assert.equal(elements.get('startInstallation').disabled, true);
    assert.equal(elements.get('runValidation').disabled, true);
    assert.equal(elements.get('setupWizard').classList.contains('hidden'), false);
    assert.equal(elements.get('testingSection').classList.contains('hidden'), true);

    app.currentTab = 'testing';
    app.updateSetupUI();
    assert.equal(elements.get('setupWizard').classList.contains('hidden'), true);
    assert.equal(elements.get('testingSection').classList.contains('hidden'), false);
});

test('updateSetupUI does not throw when DOM elements are missing', () => {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById() {
                return null;
            },
        },
        JSON,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${setupSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.setupState = {
        systemStatus: 'checked',
        fioAvailable: true,
        fioWorking: true,
        diskAccess: true,
        setupStep: 3,
        installationInProgress: false,
    };

    app.currentTab = 'setup';
    assert.doesNotThrow(() => app.updateSetupUI());

    app.currentTab = 'testing';
    assert.doesNotThrow(() => app.updateSetupUI());
});
