const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');

function loadApp(elementsById, chartGlobal) {
    const document = {
        getElementById(id) {
            return Object.prototype.hasOwnProperty.call(elementsById, id) ? elementsById[id] : null;
        },
    };

    const sandboxGlobals = {
        console: { ...console, error() {}, warn() {} },
        document,
    };
    if (chartGlobal !== undefined) {
        sandboxGlobals.Chart = chartGlobal;
    }

    const sandbox = vm.createContext(sandboxGlobals);
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    return Object.create(sandbox.DiskBenchApp.prototype);
}

test('initializeCharts does not throw when Chart global is unavailable (e.g. offline CDN)', () => {
    const canvas = { id: 'bandwidthChart' };

    const appNoChart = loadApp({ bandwidthChart: canvas });
    assert.doesNotThrow(() => appNoChart.initializeCharts());
    assert.equal(appNoChart.bandwidthChart, undefined);

    const appNullChart = loadApp({ bandwidthChart: canvas }, null);
    assert.doesNotThrow(() => appNullChart.initializeCharts());
    assert.equal(appNullChart.bandwidthChart, undefined);
});

test('initializeCharts returns early when bandwidthChart element is missing', () => {
    let called = false;
    class FakeChart {
        constructor() {
            called = true;
        }
    }

    const app = loadApp({}, FakeChart);
    assert.doesNotThrow(() => app.initializeCharts());
    assert.equal(called, false);
    assert.equal(app.bandwidthChart, undefined);
});

test('initializeCharts creates Chart instance for valid canvas and Chart constructor', () => {
    const canvas = { id: 'bandwidthChart' };
    let capturedCtx = null;
    let capturedConfig = null;

    class FakeChart {
        constructor(ctx, config) {
            capturedCtx = ctx;
            capturedConfig = config;
        }
    }

    const app = loadApp({ bandwidthChart: canvas }, FakeChart);
    app.initializeCharts();

    assert.equal(app.bandwidthChart instanceof FakeChart, true);
    assert.equal(capturedCtx, canvas);
    assert.equal(capturedConfig.type, 'line');
    assert.equal(capturedConfig.data.datasets.length, 2);
    assert.equal(capturedConfig.data.datasets[0].label, 'Read MB/s');
    assert.equal(capturedConfig.data.datasets[1].label, 'Write MB/s');
});
