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
        ['qlabAnalysis', makeElement()],
        ['detailedMetrics', makeElement()],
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
    app._escapeHTML = (s) => String(s ?? '');
    app.formatNumber = (n) => String(n);
    app.getLatencyClass = () => 'excellent';
    app.getQLabPerformanceTier = () => ({ tier: 'FLAGSHIP', class: 'excellent', message: 'PASS' });
    app.generateQLabRecommendations = () => '<li>OK</li>';

    return { app, elements };
}

test('renderTest1Analysis handles null and undefined results without throwing', () => {
    for (const input of [null, undefined]) {
        const { app, elements } = loadResultsApp('quick_max_speed');
        assert.doesNotThrow(() => app.renderTest1Analysis(input));
        assert.match(elements.get('qlabAnalysis').innerHTML, /SLOW DISK/);
        assert.equal(elements.get('detailedMetrics').innerHTML, '');
    }
});

test('_renderQLabTestAnalysis handles null and undefined results without throwing', () => {
    for (const input of [null, undefined]) {
        const { app, elements } = loadResultsApp('prores_422_real');
        assert.doesNotThrow(() => app._renderQLabTestAnalysis(input, 'Test 2', 220));
        assert.match(elements.get('qlabAnalysis').innerHTML, /0 MB\/s/);
        assert.equal(elements.get('detailedMetrics').innerHTML, '');
    }
});

test('renderGenericAnalysis handles null and undefined results without throwing', () => {
    for (const input of [null, undefined]) {
        const { app, elements } = loadResultsApp('custom_test');
        assert.doesNotThrow(() => app.renderGenericAnalysis(input));
        assert.match(elements.get('qlabAnalysis').innerHTML, /0 MB\/s/);
        assert.equal(elements.get('detailedMetrics').innerHTML, '');
    }
});

test('analysis renderers preserve behavior for valid results', () => {
    const validResults = {
        fio_results: {
            summary: {
                total_read_bw: 1024 * 1500,
                total_write_bw: 1024 * 900,
                total_read_iops: 50000,
                avg_read_latency: 1.5,
            },
        },
    };

    const r1 = loadResultsApp('quick_max_speed');
    r1.app.renderTest1Analysis(validResults);
    assert.match(r1.elements.get('qlabAnalysis').innerHTML, /GOOD SSD/);
    assert.match(r1.elements.get('qlabAnalysis').innerHTML, /1500/);

    const r2 = loadResultsApp('prores_422_real');
    r2.app._renderQLabTestAnalysis(validResults, 'Test 2', 220);
    assert.match(r2.elements.get('qlabAnalysis').innerHTML, /1500 MB\/s/);

    const r3 = loadResultsApp('custom_test');
    r3.app.renderGenericAnalysis(validResults);
    assert.match(r3.elements.get('qlabAnalysis').innerHTML, /1500 MB\/s/);
});
