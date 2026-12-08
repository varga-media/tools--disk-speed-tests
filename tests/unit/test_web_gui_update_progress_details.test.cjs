const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const progressSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-progress.js'), 'utf8');

function loadProgressApp(elements = {}) {
    const progressDetails = 'progressDetails' in elements ? elements.progressDetails : { textContent: '' };

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                if (id === 'progressDetails') return progressDetails;
                return null;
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
    return { app, progressDetails };
}

test('updateProgressDetails does not throw when progressDetails DOM element is missing', () => {
    const { app } = loadProgressApp({ progressDetails: null });
    assert.doesNotThrow(() => app.updateProgressDetails('Phase: Running'));
});

test('updateProgressDetails sets textContent when progressDetails DOM element is present', () => {
    const { app, progressDetails } = loadProgressApp();
    app.updateProgressDetails('Phase: Running | 50%');
    assert.equal(progressDetails.textContent, 'Phase: Running | 50%');

    app.updateProgressDetails('');
    assert.equal(progressDetails.textContent, '');
});
