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

function loadSetupApp(apiResponder) {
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
        fioAvailable: true,
        fioWorking: true,
        diskAccess: true,
        setupStep: 3,
        installationInProgress: false,
    };
    app.callBridgeAPI = apiResponder;
    return { app, elements };
}

test('runValidation handles failed status without tests array and null API result cleanly', async () => {
    const { app: missingTestsApp, elements: el1 } = loadSetupApp(async () => ({
        success: true,
        overall_status: 'failed',
        error: 'Disk access check missing',
    }));
    await missingTestsApp.runValidation();
    assert.equal(missingTestsApp.setupState.setupStep, 3);
    assert.match(el1.get('setupErrorMessage').textContent, /Validation failed: Disk access check missing/);

    const { app: nullResultApp, elements: el2 } = loadSetupApp(async () => null);
    await nullResultApp.runValidation();
    assert.equal(nullResultApp.setupState.setupStep, 3);
    assert.match(el2.get('setupErrorMessage').textContent, /Validation error: Validation process failed/);
});

test('runValidation happy path lists failing test names and advances to step 4 when passed', async () => {
    const { app: failedTestsApp, elements: el1 } = loadSetupApp(async () => ({
        success: true,
        overall_status: 'failed',
        tests: [{ name: 'fio_binary', passed: true }, { name: 'disk_write', passed: false }],
    }));
    await failedTestsApp.runValidation();
    assert.equal(failedTestsApp.setupState.setupStep, 3);
    assert.equal(el1.get('setupErrorMessage').textContent, 'Validation failed: disk_write');

    const { app: passedApp } = loadSetupApp(async () => ({
        success: true,
        overall_status: 'passed',
    }));
    await passedApp.runValidation();
    assert.equal(passedApp.setupState.setupStep, 4);
});
