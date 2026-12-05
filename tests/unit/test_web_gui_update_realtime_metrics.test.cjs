const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const progressSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-progress.js'), 'utf8');

function loadRealtimeMetricsApp() {
    const elements = {
        currentReadSpeed: { textContent: '' },
        currentWriteSpeed: { textContent: '' },
        currentIOPS: { textContent: '' },
        currentLatency: { textContent: '' },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                return elements[id] || null;
            },
        },
        Math,
        Number,
        String,
        Date,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${progressSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    let updateCalls = 0;
    app.bandwidthChart = {
        data: {
            labels: [],
            datasets: [{ data: [] }, { data: [] }],
        },
        update() {
            updateCalls += 1;
        },
    };

    return {
        app,
        elements,
        getUpdateCalls: () => updateCalls,
    };
}

test('updateRealtimeMetrics falls back to 0 for non-numeric strings and non-finite numbers without throwing', () => {
    for (const badVal of ['N/A', 'invalid', Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, Number.NaN]) {
        const { app, elements, getUpdateCalls } = loadRealtimeMetricsApp();
        app.updateRealtimeMetrics({
            read_mbps: badVal,
            write_mbps: badVal,
            iops: badVal,
            latency_ms: badVal,
        });

        assert.equal(elements.currentReadSpeed.textContent, '0.0 MB/s', String(badVal));
        assert.equal(elements.currentWriteSpeed.textContent, '0.0 MB/s', String(badVal));
        assert.equal(elements.currentIOPS.textContent, (0).toLocaleString(), String(badVal));
        assert.equal(elements.currentLatency.textContent, '0.00 ms', String(badVal));
        assert.deepEqual(app.bandwidthChart.data.datasets[0].data, [0], String(badVal));
        assert.deepEqual(app.bandwidthChart.data.datasets[1].data, [0], String(badVal));
        assert.equal(getUpdateCalls(), 1, String(badVal));
    }
});

test('updateRealtimeMetrics parses numeric strings without throwing TypeError', () => {
    const { app, elements, getUpdateCalls } = loadRealtimeMetricsApp();
    app.updateRealtimeMetrics({
        read_mbps: '123.45',
        write_mbps: '67.89',
        iops: '1500.4',
        latency_ms: '1.25',
    });

    assert.equal(elements.currentReadSpeed.textContent, '123.5 MB/s');
    assert.equal(elements.currentWriteSpeed.textContent, '67.9 MB/s');
    assert.equal(elements.currentIOPS.textContent, (1500).toLocaleString());
    assert.equal(elements.currentLatency.textContent, '1.25 ms');
    assert.deepEqual(app.bandwidthChart.data.datasets[0].data, [123.45]);
    assert.deepEqual(app.bandwidthChart.data.datasets[1].data, [67.89]);
    assert.equal(getUpdateCalls(), 1);
});

test('updateRealtimeMetrics happy path formats finite numbers and ignores nullish metrics', () => {
    const { app, elements, getUpdateCalls } = loadRealtimeMetricsApp();

    app.updateRealtimeMetrics(null);
    assert.equal(elements.currentReadSpeed.textContent, '');
    assert.equal(getUpdateCalls(), 0);

    app.updateRealtimeMetrics({
        read_mbps: 512.34,
        write_mbps: 256.78,
        iops: 4200.6,
        latency_ms: 0.85,
    });

    assert.equal(elements.currentReadSpeed.textContent, '512.3 MB/s');
    assert.equal(elements.currentWriteSpeed.textContent, '256.8 MB/s');
    assert.equal(elements.currentIOPS.textContent, (4201).toLocaleString());
    assert.equal(elements.currentLatency.textContent, '0.85 ms');
    assert.deepEqual(app.bandwidthChart.data.datasets[0].data, [512.34]);
    assert.deepEqual(app.bandwidthChart.data.datasets[1].data, [256.78]);
    assert.equal(getUpdateCalls(), 1);
});
