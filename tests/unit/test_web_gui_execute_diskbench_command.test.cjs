const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadApiApp(callBridgeImpl) {
    const polledIds = [];
    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${apiSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.callBridgeAPI = callBridgeImpl;
    app.pollTestStatus = (testId) => {
        polledIds.push(testId);
    };
    return { app, polledIds };
}

test('executeDiskBenchCommand throws Failed to start test when startResult is null or undefined', async () => {
    for (const startResult of [null, undefined]) {
        const { app, polledIds } = loadApiApp(async () => startResult);

        await assert.rejects(
            () => app.executeDiskBenchCommand([
                '--test', 'quick_max_speed', '--disk', '/Volumes/Test', '--size', '10', '--output', '/tmp/out.json',
            ]),
            (err) => err && err.name === 'Error' && err.message === 'Failed to start test',
        );
        assert.deepEqual(polledIds, []);
    }
});

test('executeDiskBenchCommand preserves error propagation and valid startResult behavior', async () => {
    const { app: errApp } = loadApiApp(async () => ({ success: false, error: 'Disk busy' }));
    await assert.rejects(
        () => errApp.executeDiskBenchCommand([
            '--test', 'quick_max_speed', '--disk', '/Volumes/Test', '--size', '10', '--output', '/tmp/out.json',
        ]),
        (err) => err && err.name === 'Error' && err.message === 'Disk busy',
    );

    const { app: okApp, polledIds } = loadApiApp(async () => ({
        success: true,
        test_id: 'test-123',
        estimated_duration: 60,
    }));
    const res = await okApp.executeDiskBenchCommand([
        '--test', 'quick_max_speed', '--disk', '/Volumes/Test', '--size', '10', '--output', '/tmp/out.json', '--progress',
    ]);
    assert.deepEqual(JSON.parse(JSON.stringify(res)), {
        success: true,
        test_info: {
            test_id: 'test-123',
            status: 'started',
            disk_path: '/Volumes/Test',
            test_type: 'quick_max_speed',
            estimated_duration: 60,
        },
    });
    assert.equal(okApp.currentTestId, 'test-123');
    assert.equal(okApp.currentTestDuration, 60);
    assert.deepEqual(polledIds, ['test-123']);
});

test('executeDiskBenchCommand rejects non-array args with Unsupported command Error instead of TypeError', async () => {
    const { app } = loadApiApp(async () => ({ success: true }));

    for (const invalidArgs of [null, undefined, '--version', 123, {}]) {
        await assert.rejects(
            () => app.executeDiskBenchCommand(invalidArgs),
            (err) => err && err.name === 'Error' && err.message === `Unsupported command: ${invalidArgs}`,
        );
    }

    const versionRes = await app.executeDiskBenchCommand(['--version']);
    assert.deepEqual(JSON.parse(JSON.stringify(versionRes)), { success: true });
});
