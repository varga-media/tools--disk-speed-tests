const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function loadResultsApp() {
    const elements = new Map([
        ['qlabAnalysis', { className: '', innerHTML: '' }],
        ['detailedMetrics', { innerHTML: '' }],
    ]);

    const sandbox = vm.createContext({
        document: {
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, { className: '', innerHTML: '' });
                return elements.get(id);
            },
        },
        Math,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${resultsSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app._escapeHTML = (s) => String(s ?? '');
    app.getQLabPerformanceTier = (readBW) => ({
        tier: readBW >= 1000 ? 'FLAGSHIP' : 'STANDARD',
        class: 'excellent',
        message: 'PASS',
    });
    app.generateQLabRecommendations = () => '<li>OK</li>';

    return { app, qlabAnalysis: elements.get('qlabAnalysis') };
}

test('_renderQLabTestAnalysis does not double-divide fallback readBW by 1024 when min_read_bw/max_read_bw are omitted', () => {
    const { app, qlabAnalysis } = loadResultsApp();

    // 2000 MB/s in KiB/s (2048000 KiB/s); FioRunner._calculate_summary omits min_read_bw/max_read_bw
    app._renderQLabTestAnalysis({
        fio_results: {
            summary: {
                total_read_bw: 2000 * 1024,
                avg_read_latency: 1.5,
            },
        },
    }, 'Test 2', 220);

    assert.match(qlabAnalysis.innerHTML, /Average Read Speed<\/div><div class="metric-value">2000 MB\/s/);
    assert.match(qlabAnalysis.innerHTML, /Min Read Speed<\/div><div class="metric-value">2000 MB\/s/);
    assert.match(qlabAnalysis.innerHTML, /Max Read Speed<\/div><div class="metric-value">2000 MB\/s/);
});

test('_renderQLabTestAnalysis converts explicit min_read_bw and max_read_bw (including 0) from KiB/s to MB/s (happy path)', () => {
    const { app, qlabAnalysis } = loadResultsApp();

    app._renderQLabTestAnalysis({
        fio_results: {
            summary: {
                total_read_bw: 2000 * 1024,
                min_read_bw: 0,
                max_read_bw: 2500 * 1024,
                avg_read_latency: 2.0,
            },
        },
    }, 'Test 3', 440);

    assert.match(qlabAnalysis.innerHTML, /Average Read Speed<\/div><div class="metric-value">2000 MB\/s/);
    assert.match(qlabAnalysis.innerHTML, /Min Read Speed<\/div><div class="metric-value">0 MB\/s/);
    assert.match(qlabAnalysis.innerHTML, /Max Read Speed<\/div><div class="metric-value">2500 MB\/s/);
});
