const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function loadResultsApp(elements = {}) {
    const sandbox = vm.createContext({
        document: {
            getElementById: (id) => (Object.prototype.hasOwnProperty.call(elements, id) ? elements[id] : null),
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
    app._escapeHTML = (s) => String(s ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    return app;
}

test('renderQLabAnalysis does not throw when qlabAnalysis container is missing from DOM', () => {
    const app = loadResultsApp({});
    assert.doesNotThrow(() => {
        app.renderQLabAnalysis(null);
    });
    assert.doesNotThrow(() => {
        app.renderQLabAnalysis({ overall_performance: 'excellent' });
    });
});

test('renderQLabAnalysis renders fallback message when analysis is null or undefined', () => {
    const container = { className: '', innerHTML: '' };
    const app = loadResultsApp({ qlabAnalysis: container });

    app.renderQLabAnalysis(null);
    assert.equal(container.innerHTML, '<p>No analysis data available.</p>');
});

test('renderQLabAnalysis renders valid analysis unchanged (backward compatibility)', () => {
    const container = { className: '', innerHTML: '' };
    const app = loadResultsApp({ qlabAnalysis: container });

    app.renderQLabAnalysis({
        overall_performance: 'excellent',
        read_performance: 'excellent',
        write_performance: 'good',
        latency_performance: 'good',
    });

    assert.equal(container.className, 'qlab-analysis excellent');
    assert.match(container.innerHTML, /QLab Performance Analysis/);
    assert.match(container.innerHTML, /Excellent for QLab/);
    assert.match(container.innerHTML, /Read Performance: excellent/);
    assert.match(container.innerHTML, /Write Performance: good/);
    assert.match(container.innerHTML, /Latency Performance: good/);
});
