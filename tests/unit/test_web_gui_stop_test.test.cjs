const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const controlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function loadControlApp(callBridgeImpl) {
    const stoppedMessages = [];
    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${controlSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.isTestRunning = true;
    app.currentTestId = 'test-42';
    app.callBridgeAPI = callBridgeImpl;
    app.handleTestStopped = (msg) => {
        stoppedMessages.push(msg);
    };
    return { app, stoppedMessages };
}

test('stopTest uses fallback message when bridge API returns null or undefined', async () => {
    for (const apiResult of [null, undefined]) {
        const { app, stoppedMessages } = loadControlApp(async () => apiResult);
        await app.stopTest();
        assert.deepEqual(stoppedMessages, ['Stop failed: Failed to stop test']);
    }
});

test('stopTest preserves valid success and explicit error responses', async () => {
    const { app: okApp, stoppedMessages: okMsgs } = loadControlApp(async () => ({ success: true }));
    await okApp.stopTest();
    assert.deepEqual(okMsgs, ['Test stopped by user']);

    const { app: errApp, stoppedMessages: errMsgs } = loadControlApp(async () => ({
        success: false,
        error: 'Process already exited',
    }));
    await errApp.stopTest();
    assert.deepEqual(errMsgs, ['Stop failed: Process already exited']);
});

test('stopAllTests uses fallback message when bridge API returns null or undefined', async () => {
    for (const apiResult of [null, undefined]) {
        const { app, stoppedMessages } = loadControlApp(async () => apiResult);
        await app.stopAllTests();
        assert.deepEqual(stoppedMessages, ['Stop all failed: Failed to stop all tests']);
    }
});

test('stopAllTests preserves valid success and explicit error responses', async () => {
    const { app: okApp, stoppedMessages: okMsgs } = loadControlApp(async () => ({ success: true }));
    await okApp.stopAllTests();
    assert.deepEqual(okMsgs, ['All tests stopped by user']);

    const { app: errApp, stoppedMessages: errMsgs } = loadControlApp(async () => ({
        success: false,
        error: 'Permission denied',
    }));
    await errApp.stopAllTests();
    assert.deepEqual(errMsgs, ['Stop all failed: Permission denied']);
});
