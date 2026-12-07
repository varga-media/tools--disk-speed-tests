const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function makeElement() {
    const classes = new Set(['hidden']);
    return {
        className: '',
        innerHTML: '',
        classList: {
            remove(c) { classes.delete(c); },
            add(c) { classes.add(c); },
            contains(c) { return classes.has(c); },
        },
    };
}

function loadResultsApp(selectedTestType) {
    const elements = new Map([
        ['resultsSection', makeElement()],
        ['exportResults', makeElement()],
        ['copyResults', makeElement()],
        ['copyCli', makeElement()],
        ['downloadSummary', makeElement()],
        ['qlabAnalysis', makeElement()],
        ['detailedMetrics', makeElement()],
        ['implementationInfo', makeElement()],
    ]);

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

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app.selectedTestType = selectedTestType;
    app.selectedDisk = { device: '/Volumes/MediaSSD' };
    app._escapeHTML = (s) => String(s ?? '');
    app.formatNumber = (n) => String(n);
    app.getLatencyClass = () => 'excellent';
    app.getDiskAlias = () => '';
    app.getQLabPerformanceTier = () => ({ tier: 'FLAGSHIP', class: 'excellent', message: 'PASS' });
    app.generateQLabRecommendations = () => '<li>OK</li>';

    return { app, elements };
}

const RESULTS = {
    test_info: { test_name: 'Some Test', disk_path: '/Volumes/MediaSSD' },
    fio_results: {
        summary: {
            total_read_bw: 2500 * 1024,
            total_write_bw: 1800 * 1024,
            total_read_iops: 50000,
            avg_read_latency: 1.2,
        },
    },
};

// The bridge serves canonical test ids via /api/tests (qlab_patterns.get_ordered_tests()),
// and renderTestOptions() rebuilds the radio inputs from that list.  showResults() must
// therefore dispatch canonical ids to their dedicated analysis renderer.
const CANONICAL_CASES = [
    ['quick_max_mix', /Test 1: Quick Setup/],
    ['prores_422_real', /Test 2: ProRes 422 Show Simulation/],
    ['prores_422_hq_real', /Test 3: ProRes HQ Show Simulation/],
    ['thermal_maximum', /Thermal Maximum Analyser/],
];

for (const [testType, expected] of CANONICAL_CASES) {
    test(`showResults dispatches canonical test id '${testType}' to its dedicated renderer`, () => {
        const { app, elements } = loadResultsApp(testType);
        assert.doesNotThrow(() => app.showResults(RESULTS));
        const html = elements.get('qlabAnalysis').innerHTML;
        assert.doesNotMatch(html, /Unknown Test Type Analysis/);
        assert.match(html, expected);
    });
}

const LEGACY_CASES = [
    ['quick_max_speed', /Test 1: Quick Setup/],
    ['qlab_prores_422_show', /Test 2: ProRes 422 Show Simulation/],
    ['qlab_prores_hq_show', /Test 3: ProRes HQ Show Simulation/],
    ['thermal_maximum_analyser', /Thermal Maximum Analyser/],
];

for (const [testType, expected] of LEGACY_CASES) {
    test(`showResults keeps dispatching legacy test id '${testType}' (backward compatibility)`, () => {
        const { app, elements } = loadResultsApp(testType);
        assert.doesNotThrow(() => app.showResults(RESULTS));
        const html = elements.get('qlabAnalysis').innerHTML;
        assert.doesNotMatch(html, /Unknown Test Type Analysis/);
        assert.match(html, expected);
    });
}

test('showResults still falls back to renderGenericAnalysis for unknown ids', () => {
    const { app, elements } = loadResultsApp('custom_1234567890');
    assert.doesNotThrow(() => app.showResults(RESULTS));
    assert.match(elements.get('qlabAnalysis').innerHTML, /Unknown Test Type Analysis/);
});

test('showResults still falls back to renderGenericAnalysis for Object.prototype keys', () => {
    const { app, elements } = loadResultsApp('toString');
    assert.doesNotThrow(() => app.showResults(RESULTS));
    assert.match(elements.get('qlabAnalysis').innerHTML, /Unknown Test Type Analysis/);
});
