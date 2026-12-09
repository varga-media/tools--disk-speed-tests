const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function loadApp({ includeContainer = true } = {}) {
    const container = includeContainer ? { innerHTML: '' } : null;
    const sandbox = vm.createContext({
        document: {
            getElementById(id) {
                return id === 'detailedMetrics' ? container : null;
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
    app._escapeHTML = (s) => String(s ?? '');
    return { app, container };
}

test('renderDetailedMetrics does not throw when detailedMetrics container is missing', () => {
    const { app } = loadApp({ includeContainer: false });
    assert.doesNotThrow(() => app.renderDetailedMetrics(null));
    assert.doesNotThrow(() => app.renderDetailedMetrics({ summary: { total_read_bw: 500 } }));
});

test('renderDetailedMetrics renders fallback message for null, missing, or non-object summary', () => {
    for (const badInput of [null, undefined, {}, { summary: null }, { summary: 'invalid' }]) {
        const { app, container } = loadApp({ includeContainer: true });
        assert.doesNotThrow(() => app.renderDetailedMetrics(badInput));
        assert.equal(container.innerHTML, '<p>No detailed metrics available.</p>');
    }
});

test('renderDetailedMetrics renders valid summary metrics unchanged (backward compatibility)', () => {
    const { app, container } = loadApp({ includeContainer: true });
    app.renderDetailedMetrics({
        summary: {
            total_read_bw: 1500,
            total_read_iops: 42000,
            total_write_bw: 900,
            total_write_iops: 21000,
            avg_read_latency: 1.5,
            avg_write_latency: 2.3,
        },
    });

    assert.match(container.innerHTML, /Sequential Read/);
    assert.match(container.innerHTML, /1\.5K/);
    assert.match(container.innerHTML, /42\.0K IOPS/);
    assert.match(container.innerHTML, /Sequential Write/);
    assert.match(container.innerHTML, /900\.0/);
    assert.match(container.innerHTML, /21\.0K IOPS/);
    assert.match(container.innerHTML, /Read Latency/);
    assert.match(container.innerHTML, /1\.5/);
    assert.match(container.innerHTML, /Write Latency/);
    assert.match(container.innerHTML, /2\.3/);
});
