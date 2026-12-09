const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadApiApp(fetchImpl) {
    const timeouts = [];
    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        AbortController,
        fetch: fetchImpl,
        setTimeout: (fn, ms) => {
            timeouts.push(ms);
            return setTimeout(fn, ms);
        },
        clearTimeout,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${apiSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    return { app, DiskBenchApp: sandbox.DiskBenchApp, timeouts };
}

test('callBridgeAPI handles null options without throwing TypeError', async () => {
    const calls = [];
    const { app, DiskBenchApp, timeouts } = loadApiApp(async (url, opts) => {
        calls.push({ url, opts });
        return { ok: true, json: async () => ({ success: true }) };
    });

    const result = await app.callBridgeAPI('/api/disks', null);

    assert.deepEqual(result, { success: true });
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, `${DiskBenchApp.BRIDGE_URL}/api/disks`);
    assert.equal(calls[0].opts.headers['Content-Type'], 'application/json');
    assert.equal(timeouts[0], DiskBenchApp.API_TIMEOUT_MS);
});

test('callBridgeAPI preserves default and custom options behavior', async () => {
    const calls = [];
    const { app, DiskBenchApp, timeouts } = loadApiApp(async (url, opts) => {
        calls.push({ url, opts });
        return { ok: true, json: async () => ({ status: 'ok' }) };
    });

    const defaultRes = await app.callBridgeAPI('/api/version');
    assert.deepEqual(defaultRes, { status: 'ok' });
    assert.equal(timeouts[0], DiskBenchApp.API_TIMEOUT_MS);

    const customRes = await app.callBridgeAPI('/api/test/start', {
        body: JSON.stringify({ test_type: 'quick' }),
        timeout: 4321,
    });
    assert.deepEqual(customRes, { status: 'ok' });
    assert.equal(calls[1].opts.method, 'POST');
    assert.equal(calls[1].opts.timeout, undefined);
    assert.equal(timeouts[1], 4321);
});

test('callBridgeAPI rethrows null and undefined rejection reasons without TypeError', async () => {
    const { app: appNull } = loadApiApp(async () => {
        throw null;
    });
    await assert.rejects(
        () => appNull.callBridgeAPI('/api/status'),
        (err) => err === null,
    );

    const { app: appUndef } = loadApiApp(async () => {
        throw undefined;
    });
    await assert.rejects(
        () => appUndef.callBridgeAPI('/api/status'),
        (err) => err === undefined,
    );
});

test('callBridgeAPI preserves AbortError timeout message and normal Error rethrow', async () => {
    const abortErr = new Error('aborted');
    abortErr.name = 'AbortError';
    const { app: appAbort } = loadApiApp(async () => {
        throw abortErr;
    });
    await assert.rejects(
        () => appAbort.callBridgeAPI('/api/status', { timeout: 250 }),
        { message: 'Request to /api/status timed out after 250ms' },
    );

    const networkErr = new Error('ECONNREFUSED');
    const { app: appNet } = loadApiApp(async () => {
        throw networkErr;
    });
    await assert.rejects(
        () => appNet.callBridgeAPI('/api/status'),
        (err) => err === networkErr,
    );
});
