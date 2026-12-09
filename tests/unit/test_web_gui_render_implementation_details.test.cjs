const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const resultsSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-results.js'), 'utf8');

function loadApp({ includeContainer = true, alias = '' } = {}) {
    const container = { innerHTML: '' };
    const sandbox = vm.createContext({
        document: {
            getElementById(id) {
                if (id === 'implementationInfo' && includeContainer) return container;
                return null;
            },
        },
        Date,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${resultsSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedTestType = 'quick_max_speed';
    app.selectedDisk = { device: '/Volumes/MediaSSD' };
    app._escapeHTML = (s) => String(s ?? '');
    app.getDiskAlias = () => alias;

    return { app, container };
}

test('renderImplementationDetails handles null, undefined, and non-object results without throwing', () => {
    for (const badInput of [null, undefined, 'invalid', { test_info: 'not-an-object' }]) {
        const { app, container } = loadApp();
        assert.doesNotThrow(() => app.renderImplementationDetails(badInput));
        assert.match(container.innerHTML, /Test executed:<\/strong> Unknown on Unknown/);
        assert.match(container.innerHTML, /Timestamp:<\/strong> Unknown/);
    }
});

test('renderImplementationDetails returns safely when implementationInfo container is missing', () => {
    const { app } = loadApp({ includeContainer: false });
    assert.doesNotThrow(() => app.renderImplementationDetails({ test_info: { test_name: 'Quick Test' } }));
});

test('renderImplementationDetails renders valid results and alias unchanged (backward compatibility)', () => {
    const { app, container } = loadApp({ alias: 'Show SSD' });
    app.renderImplementationDetails({
        test_info: {
            test_name: 'Quick Max Mix',
            disk_path: '/Volumes/MediaSSD',
            timestamp: '2026-12-01T10:00:00Z',
        },
    });

    assert.match(container.innerHTML, /Quick Max Mix on \/Volumes\/MediaSSD/);
    assert.match(container.innerHTML, /Disk label:<\/strong> Show SSD/);
    assert.match(container.innerHTML, /diskbench --test quick_max_speed --disk \/Volumes\/MediaSSD/);
});
