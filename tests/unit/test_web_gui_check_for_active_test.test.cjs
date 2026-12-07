const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const testControlSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-test-control.js'), 'utf8');

function loadAppContext(currentResponse) {
    const polledIds = [];
    const notices = [];
    const cleanupNotices = [];
    let hideNoticeCount = 0;
    let updateUICount = 0;

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        Date,
        Math,
        JSON,
        Error,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${testControlSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app.isTestRunning = false;
    app.currentTestId = null;
    app.currentTestDuration = 0;
    app.showBackgroundTestNotice = (info) => { notices.push(info); };
    app.showDisconnectedCleanupUI = (info) => { cleanupNotices.push(info); };
    app.hideBackgroundTestNotice = () => { hideNoticeCount += 1; };
    app.updateUI = () => { updateUICount += 1; };
    app.pollTestStatus = (testId) => { polledIds.push(testId); };
    app.callBridgeAPI = async () => currentResponse;

    return {
        app,
        polledIds,
        notices,
        cleanupNotices,
        getHideNoticeCount: () => hideNoticeCount,
        getUpdateUICount: () => updateUICount,
    };
}

function flushMicrotasks() {
    return new Promise((resolve) => setImmediate(resolve));
}

test('checkForActiveTest does not leave isTestRunning stuck true when test_info is null', async () => {
    const ctx = loadAppContext({
        success: true,
        test_running: true,
        test_info: null,
    });

    ctx.app.checkForActiveTest();
    await flushMicrotasks();

    assert.equal(ctx.app.isTestRunning, false);
    assert.equal(ctx.app.currentTestId, null);
    assert.deepEqual(ctx.polledIds, []);
    assert.equal(ctx.getHideNoticeCount(), 1);
});

test('checkForActiveTest handles null or non-running response gracefully', async () => {
    for (const payload of [null, { success: true, test_running: false }]) {
        const ctx = loadAppContext(payload);
        ctx.app.checkForActiveTest();
        await flushMicrotasks();

        assert.equal(ctx.app.isTestRunning, false);
        assert.equal(ctx.app.currentTestId, null);
        assert.deepEqual(ctx.polledIds, []);
        assert.equal(ctx.getHideNoticeCount(), 1);
    }
});

test('checkForActiveTest resumes polling for a valid running test', async () => {
    const testInfo = {
        test_id: 'test-99',
        status: 'running',
        estimated_duration: 120,
    };
    const ctx = loadAppContext({
        success: true,
        test_running: true,
        test_info: testInfo,
    });

    ctx.app.checkForActiveTest();
    await flushMicrotasks();

    assert.equal(ctx.app.isTestRunning, true);
    assert.equal(ctx.app.currentTestId, 'test-99');
    assert.equal(ctx.app.currentTestDuration, 120);
    assert.deepEqual(ctx.notices, [testInfo]);
    assert.deepEqual(ctx.polledIds, ['test-99']);
    assert.equal(ctx.getUpdateUICount(), 1);
});

test('checkForActiveTest shows disconnected cleanup UI without polling for disconnected test', async () => {
    const testInfo = {
        test_id: 'test-100',
        status: 'disconnected',
        estimated_duration: 60,
    };
    const ctx = loadAppContext({
        success: true,
        test_running: true,
        test_info: testInfo,
    });

    ctx.app.checkForActiveTest();
    await flushMicrotasks();

    assert.equal(ctx.app.isTestRunning, true);
    assert.equal(ctx.app.currentTestId, 'test-100');
    assert.deepEqual(ctx.cleanupNotices, [testInfo]);
    assert.deepEqual(ctx.polledIds, []);
    assert.equal(ctx.getUpdateUICount(), 1);
});
