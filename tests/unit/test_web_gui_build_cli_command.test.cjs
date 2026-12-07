const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const persistenceSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-persistence.js'), 'utf8');

function loadAppContext({ device = '/Volumes/NVMe', testType = 'quick_max_speed', testSize = 10 } = {}) {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: { getElementById: () => null },
        Date,
        Math,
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
    app.selectedDisk = device ? { device } : null;
    app.selectedTestType = testType;
    app.testSize = testSize;
    return app;
}

test('buildCliCommand escapes single quotes in disk paths to keep POSIX shell quoting intact', () => {
    const app = loadAppContext({ device: "/Volumes/Christoph's SSD'; rm -rf / #" });
    const cli = app.buildCliCommand({});

    assert.equal(
        cli.includes("--disk '/Volumes/Christoph'\\''s SSD'\\''; rm -rf / #'"),
        true,
        `expected POSIX-escaped --disk argument, got: ${cli}`,
    );

    const fromResults = loadAppContext({ device: null, testType: null, testSize: null }).buildCliCommand({
        diskbench_test_type: 'quick_max_speed',
        params: { disk_path: "/Volumes/Editor's T7", size_gb: 25 },
    });
    assert.equal(
        fromResults.includes("--disk '/Volumes/Editor'\\''s T7' --size '25' "),
        true,
        `expected POSIX-escaped fallback disk_path, got: ${fromResults}`,
    );
});

test('buildCliCommand handles null or undefined results without throwing TypeError', () => {
    const app = loadAppContext({ device: null, testType: null, testSize: null });
    for (const missing of [null, undefined]) {
        const cli = app.buildCliCommand(missing);
        assert.match(cli, /^python diskbench\/main\.py --test 'quick_max_mix' --disk '\/tmp' --size '10' --output '\/tmp\/diskbench_quick_max_mix_[^']+\.json' --json --progress$/);
    }
});

test('buildCliCommand happy path preserves standard disk path and mapped test id', () => {
    const app = loadAppContext({ device: '/Volumes/Studio NVMe', testType: 'qlab_prores_422_show', testSize: 20 });
    const cli = app.buildCliCommand({});

    assert.match(
        cli,
        /^python diskbench\/main\.py --test 'prores_422_real' --disk '\/Volumes\/Studio NVMe' --size '20' --output '\/tmp\/diskbench_prores_422_real_[^']+\.json' --json --progress$/,
    );
});

test('buildCliCommand ignores Object.prototype properties when mapping test ids', () => {
    for (const protoKey of ['toString', 'constructor']) {
        const app = loadAppContext({ device: '/Volumes/NVMe', testType: protoKey, testSize: 10 });
        const cli = app.buildCliCommand({});
        assert.match(
            cli,
            new RegExp(`^python diskbench\\/main\\.py --test '${protoKey}' --disk '\\/Volumes\\/NVMe' --size '10' --output '\\/tmp\\/diskbench_${protoKey}_[^']+\\.json' --json --progress$`),
        );
    }
});

test('buildCliCommand quotes runtime test IDs and sizes as shell arguments', () => {
    const app = loadAppContext({ device: '/Volumes/NVMe', testType: 'quick; touch /tmp/diskbench-pwned', testSize: '10; echo injected' });
    const command = app.buildCliCommand({});
    assert.match(command, /--test 'quick; touch \/tmp\/diskbench-pwned'/);
    assert.match(command, /--size '10; echo injected'/);
});
