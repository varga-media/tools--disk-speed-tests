const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const setupSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-setup.js'), 'utf8');

function loadSetupApp(apiResult) {
    const errors = [];
    let statusChecked = false;
    let uiUpdates = 0;

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: { getElementById() { return null; } },
        JSON,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${setupSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.setupState = {
        systemStatus: 'checked',
        fioAvailable: false,
        fioWorking: false,
        diskAccess: true,
        setupStep: 2,
        installationInProgress: false,
    };
    app.updateSetupUI = () => { uiUpdates += 1; };
    app.showSetupError = (msg) => { errors.push(msg); };
    app.checkSystemStatus = async () => { statusChecked = true; };
    app.callBridgeAPI = async () => apiResult;

    return {
        app,
        errors,
        getStatusChecked: () => statusChecked,
        getUiUpdates: () => uiUpdates,
    };
}

test('startInstallation handles null API response without leaking TypeError', async () => {
    const { app, errors, getStatusChecked, getUiUpdates } = loadSetupApp(null);

    await app.startInstallation();

    assert.deepEqual(errors, ['Installation failed: Installation failed']);
    assert.equal(app.setupState.setupStep, 2);
    assert.equal(app.setupState.installationInProgress, false);
    assert.equal(getStatusChecked(), false);
    assert.equal(getUiUpdates(), 2);
});

test('startInstallation reports explicit API error message', async () => {
    const { app, errors, getStatusChecked } = loadSetupApp({ success: false, error: 'brew missing' });

    await app.startInstallation();

    assert.deepEqual(errors, ['Installation failed: brew missing']);
    assert.equal(app.setupState.setupStep, 2);
    assert.equal(app.setupState.installationInProgress, false);
    assert.equal(getStatusChecked(), false);
});

test('startInstallation advances to step 3 on successful API response', async () => {
    const { app, errors, getStatusChecked } = loadSetupApp({ success: true });

    await app.startInstallation();

    assert.deepEqual(errors, []);
    assert.equal(getStatusChecked(), true);
    assert.equal(app.setupState.setupStep, 3);
    assert.equal(app.setupState.installationInProgress, false);
});
