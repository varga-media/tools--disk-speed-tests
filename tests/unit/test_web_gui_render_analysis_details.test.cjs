const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function loadResultsApp() {
    const sandbox = vm.createContext({
        document: { getElementById: () => null },
        Math,
        Date,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${resultsSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app._escapeHTML = (s) => String(s ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    app.getPerformanceIcon = (perf) => (perf === 'excellent' ? '🏆' : '✅');
    return app;
}

test('renderAnalysisDetails returns empty string for null, undefined, and non-object inputs without crashing', () => {
    const app = loadResultsApp();
    for (const badInput of [null, undefined, '', 'excellent', 42, false]) {
        assert.doesNotThrow(() => {
            assert.equal(app.renderAnalysisDetails(badInput), '');
        });
    }
});

test('renderAnalysisDetails returns empty string for empty object', () => {
    const app = loadResultsApp();
    assert.equal(app.renderAnalysisDetails({}), '');
});

test('renderAnalysisDetails renders valid performance fields unchanged (backward compatibility)', () => {
    const app = loadResultsApp();
    const html = app.renderAnalysisDetails({
        read_performance: 'excellent',
        write_performance: 'good',
        latency_performance: 'good',
    });
    assert.equal(
        html,
        '<li>🏆 Read Performance: excellent</li><li>✅ Write Performance: good</li><li>✅ Latency Performance: good</li>',
    );
});
