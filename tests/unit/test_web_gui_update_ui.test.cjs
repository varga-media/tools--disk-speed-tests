const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');

function makeButton(id, initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        id,
        disabled: false,
        innerHTML: '',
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

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedDisk = null;
    app.isTestRunning = false;
    return app;
}

test('updateUI does not throw when required control buttons are missing from DOM', () => {
    const appNoElements = loadApp({});
    assert.doesNotThrow(() => appNoElements.updateUI());

    const startOnly = makeButton('startTest');
    const appMissingStop = loadApp({ startTest: startOnly });
    appMissingStop.selectedDisk = { device: '/dev/disk2' };
    assert.doesNotThrow(() => appMissingStop.updateUI());
    assert.equal(startOnly.innerHTML, '');

    const startBtn = makeButton('startTest');
    const stopBtn = makeButton('stopTest');
    const appMissingStopAll = loadApp({ startTest: startBtn, stopTest: stopBtn });
    appMissingStopAll.isTestRunning = true;
    assert.doesNotThrow(() => appMissingStopAll.updateUI());
    assert.equal(startBtn.innerHTML, '');
});

test('updateUI updates button states for ready, running, and no-disk states', () => {
    const startTest = makeButton('startTest');
    const stopTest = makeButton('stopTest', ['hidden']);
    const stopAllTests = makeButton('stopAllTests');
    const app = loadApp({ startTest, stopTest, stopAllTests });

    // No disk selected
    app.updateUI();
    assert.equal(startTest.disabled, true);
    assert.match(startTest.innerHTML, /Select Disk First/);
    assert.equal(stopTest.classList.contains('hidden'), true);
    assert.equal(stopAllTests.classList.contains('hidden'), true);

    // Disk selected, not running
    app.selectedDisk = { device: '/dev/disk2', name: 'ShowSSD' };
    app.updateUI();
    assert.equal(startTest.disabled, false);
    assert.match(startTest.innerHTML, /Start Test/);
    assert.equal(stopTest.classList.contains('hidden'), true);
    assert.equal(stopAllTests.classList.contains('hidden'), true);

    // Test running
    app.isTestRunning = true;
    app.updateUI();
    assert.equal(startTest.disabled, true);
    assert.match(startTest.innerHTML, /Running\.\.\./);
    assert.equal(stopTest.classList.contains('hidden'), false);
    assert.equal(stopAllTests.classList.contains('hidden'), true);
});
