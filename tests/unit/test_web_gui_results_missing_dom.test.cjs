const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function makeElement(initialHTML = '') {
    return { innerHTML: initialHTML };
}

function loadApp(elementEntries, selectedTestType = 'quick_max_speed') {
    const elements = new Map(elementEntries);
    const sandbox = vm.createContext({
        document: {
            getElementById(id) {
                return elements.get(id) || null;
            },
        },
        Math,
        Date,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${resultsSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedTestType = selectedTestType;
    app._escapeHTML = (s) => String(s ?? '');
    app.formatNumber = (n) => String(n);
    app.getLatencyClass = () => 'excellent';
    app.getQLabPerformanceTier = () => ({ tier: 'FLAGSHIP', class: 'excellent', message: 'PASS' });
    app.generateQLabRecommendations = () => '<li>OK</li>';

    return { app, elements };
}

const sampleResults = {
    fio_results: {
        summary: {
            total_read_bw: 2500 * 1024,
            total_write_bw: 1800 * 1024,
            total_read_iops: 50000,
            avg_read_latency: 1.2,
        },
    },
};

test('renderTest1Analysis does not throw when qlabAnalysis or detailedMetrics is missing', () => {
    const { app: noContainerApp, elements: noContainerEls } = loadApp([
        ['detailedMetrics', makeElement('stale')],
    ]);
    assert.doesNotThrow(() => noContainerApp.renderTest1Analysis(sampleResults));
    assert.equal(noContainerEls.get('detailedMetrics').innerHTML, 'stale');

    const { app: noDetailsApp, elements: noDetailsEls } = loadApp([
        ['qlabAnalysis', makeElement()],
    ]);
    assert.doesNotThrow(() => noDetailsApp.renderTest1Analysis(sampleResults));
    assert.match(noDetailsEls.get('qlabAnalysis').innerHTML, /HIGH-END SSD/);
});

test('renderTest2Analysis (_renderQLabTestAnalysis) does not throw when qlabAnalysis or detailedMetrics is missing', () => {
    const { app: noContainerApp, elements: noContainerEls } = loadApp([
        ['detailedMetrics', makeElement('stale')],
    ], 'prores_422_real');
    assert.doesNotThrow(() => noContainerApp.renderTest2Analysis(sampleResults));
    assert.equal(noContainerEls.get('detailedMetrics').innerHTML, 'stale');

    const { app: noDetailsApp, elements: noDetailsEls } = loadApp([
        ['qlabAnalysis', makeElement()],
    ], 'prores_422_real');
    assert.doesNotThrow(() => noDetailsApp.renderTest2Analysis(sampleResults));
    assert.match(noDetailsEls.get('qlabAnalysis').innerHTML, /ProRes 422 Show Simulation/);
});

test('renderGenericAnalysis does not throw when qlabAnalysis or detailedMetrics is missing', () => {
    const { app: noContainerApp, elements: noContainerEls } = loadApp([
        ['detailedMetrics', makeElement('stale')],
    ], 'custom_unknown');
    assert.doesNotThrow(() => noContainerApp.renderGenericAnalysis(sampleResults));
    assert.equal(noContainerEls.get('detailedMetrics').innerHTML, 'stale');

    const { app: noDetailsApp, elements: noDetailsEls } = loadApp([
        ['qlabAnalysis', makeElement()],
    ], 'custom_unknown');
    assert.doesNotThrow(() => noDetailsApp.renderGenericAnalysis(sampleResults));
    assert.match(noDetailsEls.get('qlabAnalysis').innerHTML, /Unknown Test Type Analysis/);
});

test('analysis renderers still clear detailedMetrics and render when both containers exist', () => {
    for (const [method, pattern] of [
        ['renderTest1Analysis', /HIGH-END SSD/],
        ['renderTest2Analysis', /ProRes 422 Show Simulation/],
        ['renderGenericAnalysis', /Unknown Test Type Analysis/],
    ]) {
        const { app, elements } = loadApp([
            ['qlabAnalysis', makeElement()],
            ['detailedMetrics', makeElement('old-metrics')],
        ], 'custom_unknown');
        app[method](sampleResults);
        assert.equal(elements.get('detailedMetrics').innerHTML, '');
        assert.match(elements.get('qlabAnalysis').innerHTML, pattern);
    }
});
