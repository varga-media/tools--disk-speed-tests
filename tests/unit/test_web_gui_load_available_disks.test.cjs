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
    vm.runInContext(`${coreSource}\n${disksSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('loadAvailableDisks returns safely without throwing when diskList element is missing', async () => {
    const app = loadApp({});
    let commandCalled = false;
    app.executeDiskBenchCommand = async () => {
        commandCalled = true;
        return { disks: [] };
    };

    await assert.doesNotReject(() => app.loadAvailableDisks());
    assert.equal(commandCalled, false);
});

test('loadAvailableDisks loads and renders disks for valid DOM and API response', async () => {
    const diskList = { innerHTML: '' };
    const app = loadApp({ diskList });
    const sampleDisks = [{ device: '/dev/disk2', name: 'QLab SSD', suitable_for_testing: true }];
    let receivedArgs = null;
    let renderedDisks = null;

    app.executeDiskBenchCommand = async (args) => {
        receivedArgs = args;
        return { disks: sampleDisks };
    };
    app.renderDiskList = (disks) => {
        renderedDisks = disks;
    };

    await app.loadAvailableDisks();

    assert.deepEqual(Array.from(receivedArgs), ['--list-disks', '--json']);
    assert.deepEqual(app.availableDisks, sampleDisks);
    assert.deepEqual(renderedDisks, sampleDisks);
});

test('loadAvailableDisks renders retry UI when disk loading fails', async () => {
    const diskList = { innerHTML: '' };
    const app = loadApp({ diskList });
    app.executeDiskBenchCommand = async () => ({});

    await app.loadAvailableDisks();

    assert.match(diskList.innerHTML, /Failed to load disks/);
    assert.match(diskList.innerHTML, /Retry/);
});
