const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const persistenceSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-persistence.js'), 'utf8');

function loadAppContext({ device = '/Volumes/NVMe', name = 'Studio NVMe', testType = 'quick_max_speed', aliases = {} } = {}) {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: { getElementById: () => null },
        Date,
        Math,
        Number,
        JSON,
        Error,
        navigator: {},
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${persistenceSource}`,
        sandbox,
    );

    const DiskBenchApp = sandbox.DiskBenchApp;
    const app = Object.create(DiskBenchApp.prototype);
    app.selectedDisk = device ? { device, name } : null;
    app.selectedTestType = testType;
    app.diskAliases = aliases;
    return app;
}

test('buildResultsSummary handles null and undefined results without throwing TypeError', () => {
    const app = loadAppContext({ device: null, name: null, testType: null });
    for (const missing of [null, undefined]) {
        const summary = app.buildResultsSummary(missing);
        assert.match(summary, /QLab Disk Performance Tester - Summary/);
        assert.match(summary, /Disk: Unknown/);
        assert.match(summary, /Read: 0 MB\/s \| Write: 0 MB\/s \| IOPS: 0 \| Latency: 0\.0 ms/);
    }
});

test('buildResultsSummary clamps non-finite and non-numeric metrics to 0 instead of NaN or Infinity', () => {
    const app = loadAppContext();
    const summary = app.buildResultsSummary({
        end_time: '2026-12-05T12:00:00Z',
        fio_results: {
            summary: {
                total_read_bw: 'N/A',
                total_write_bw: Infinity,
                total_read_iops: NaN,
                avg_read_latency: 'bad',
            },
        },
    });
    assert.match(summary, /Read: 0 MB\/s \| Write: 0 MB\/s \| IOPS: 0 \| Latency: 0\.0 ms/);
});

test('buildResultsSummary happy path formats valid metrics and disk metadata', () => {
    const app = loadAppContext({
        device: '/Volumes/NVMe',
        name: 'Studio NVMe',
        testType: 'quick_max_speed',
        aliases: { '/Volumes/NVMe': 'Show Drive' },
    });
    const summary = app.buildResultsSummary({
        end_time: '2026-12-05T12:00:00Z',
        fio_results: {
            summary: {
                total_read_bw: 2048000,
                total_write_bw: 1024000,
                total_read_iops: 54321.4,
                avg_read_latency: 1.25,
            },
        },
    });
    assert.match(summary, /Disk: Show Drive \(\/Volumes\/NVMe\)/);
    assert.match(summary, /Read: 2000 MB\/s \| Write: 1000 MB\/s \| IOPS: 54321 \| Latency: 1\.3 ms/);
});
