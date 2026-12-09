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

function loadResultsApp(selectedTestType = 'quick_max_speed') {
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

test('showResults handles null and undefined results without crashing', () => {
    for (const badInput of [null, undefined]) {
        const { app, elements } = loadResultsApp('quick_max_speed');
        assert.doesNotThrow(() => app.showResults(badInput));
        assert.equal(elements.get('resultsSection').classList.contains('hidden'), false);
        assert.match(elements.get('qlabAnalysis').innerHTML, /Test 1: Quick Setup/);
        assert.match(elements.get('implementationInfo').innerHTML, /Unknown/);
    }
});

test('showResults falls back to renderGenericAnalysis when selectedTestType is an Object.prototype key', () => {
    const { app, elements } = loadResultsApp('toString');
    assert.doesNotThrow(() => app.showResults({ fio_results: { summary: { total_read_bw: 1024 } } }));
    assert.match(elements.get('qlabAnalysis').innerHTML, /Unknown Test Type Analysis/);
});

test('showResults renders valid results for known test types unchanged (backward compatibility)', () => {
    const { app, elements } = loadResultsApp('quick_max_speed');
    app.showResults({
        test_info: { test_name: 'Quick Test', disk_path: '/Volumes/MediaSSD' },
        fio_results: {
            summary: {
                total_read_bw: 2500 * 1024,
                total_write_bw: 1800 * 1024,
                total_read_iops: 50000,
                avg_read_latency: 1.2,
            },
        },
    });

    assert.equal(elements.get('resultsSection').classList.contains('hidden'), false);
    assert.equal(elements.get('exportResults').classList.contains('hidden'), false);
    assert.match(elements.get('qlabAnalysis').innerHTML, /HIGH-END SSD/);
    assert.match(elements.get('qlabAnalysis').innerHTML, /2500/);
    assert.match(elements.get('implementationInfo').innerHTML, /Quick Test/);
});

test('showResults does not crash when resultsSection or exportResults DOM elements are missing', () => {
    for (const missingId of ['resultsSection', 'exportResults']) {
        const { app, elements } = loadResultsApp('quick_max_speed');
        elements.delete(missingId);
        assert.doesNotThrow(() => app.showResults({
            test_info: { test_name: 'Quick Test', disk_path: '/Volumes/MediaSSD' },
            fio_results: { summary: { total_read_bw: 1024 } },
        }));
        assert.match(elements.get('qlabAnalysis').innerHTML, /Test 1: Quick Setup/);
        assert.equal(elements.get('copyResults').classList.contains('hidden'), false);
    }
});
