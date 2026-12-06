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

test('renderTest1Analysis handles non-numeric and string summary metrics without crashing or rendering NaN', () => {
    const { app, elements } = loadResultsApp('quick_max_speed');
    assert.doesNotThrow(() => app.renderTest1Analysis({
        fio_results: {
            summary: {
                total_read_bw: 'bad',
                total_write_bw: Infinity,
                total_read_iops: true,
                avg_read_latency: '2.5',
            },
        },
    }));

    const html = elements.get('qlabAnalysis').innerHTML;
    assert.doesNotMatch(html, /NaN|Infinity/);
    assert.match(html, /2\.5/);
});

test('_renderQLabTestAnalysis handles non-numeric avg_read_latency and min/max bandwidth without crashing or NaN', () => {
    const { app, elements } = loadResultsApp('qlab_prores_422_show');
    assert.doesNotThrow(() => app._renderQLabTestAnalysis({
        fio_results: {
            summary: {
                total_read_bw: 1024 * 500,
                min_read_bw: 'invalid',
                max_read_bw: null,
                avg_read_latency: 'N/A',
            },
        },
    }, 'Test 2', 220));

    const html = elements.get('qlabAnalysis').innerHTML;
    assert.doesNotMatch(html, /NaN|Infinity/);
    assert.match(html, /500 MB\/s/);
    assert.match(html, /0\.0 ms/);
});

test('renderGenericAnalysis handles non-numeric avg_read_latency and empty bandwidth without crashing or NaN', () => {
    const { app, elements } = loadResultsApp('custom_unknown');
    assert.doesNotThrow(() => app.renderGenericAnalysis({
        fio_results: {
            summary: {
                total_read_bw: '',
                avg_read_latency: 'bad',
            },
        },
    }));

    const html = elements.get('qlabAnalysis').innerHTML;
    assert.doesNotMatch(html, /NaN|Infinity/);
    assert.match(html, /0 MB\/s/);
    assert.match(html, /0\.0 ms/);
});

test('result renderers preserve valid numeric summary metrics unchanged (backward compatibility)', () => {
    const { app, elements } = loadResultsApp('quick_max_speed');
    app.renderTest1Analysis({
        fio_results: {
            summary: {
                total_read_bw: 2500 * 1024,
                total_write_bw: 1800 * 1024,
                total_read_iops: 50000,
                avg_read_latency: 1.2,
            },
        },
    });
    const t1Html = elements.get('qlabAnalysis').innerHTML;
    assert.match(t1Html, /2500/);
    assert.match(t1Html, /1800/);
    assert.match(t1Html, /50000/);
    assert.match(t1Html, /1\.2/);

    app._renderQLabTestAnalysis({
        fio_results: {
            summary: {
                total_read_bw: 600 * 1024,
                min_read_bw: 450 * 1024,
                max_read_bw: 700 * 1024,
                avg_read_latency: 3.4,
            },
        },
    }, 'Test 2', 220);
    const qlabHtml = elements.get('qlabAnalysis').innerHTML;
    assert.match(qlabHtml, /600 MB\/s/);
    assert.match(qlabHtml, /450 MB\/s/);
    assert.match(qlabHtml, /700 MB\/s/);
    assert.match(qlabHtml, /3\.4 ms/);

    app.renderGenericAnalysis({
        fio_results: {
            summary: {
                total_read_bw: 300 * 1024,
                avg_read_latency: 4.5,
            },
        },
    });
    const genericHtml = elements.get('qlabAnalysis').innerHTML;
    assert.match(genericHtml, /300 MB\/s/);
    assert.match(genericHtml, /4\.5 ms/);
});
