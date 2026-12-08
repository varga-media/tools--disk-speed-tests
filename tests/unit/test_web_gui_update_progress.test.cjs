const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const progressSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-progress.js'), 'utf8');

function loadProgressApp(elements = {}) {
    const progressFill = 'progressFill' in elements ? elements.progressFill : { style: { width: '0%' } };
    const progressText = 'progressText' in elements ? elements.progressText : { textContent: '' };

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                if (id === 'progressFill') return progressFill;
                if (id === 'progressText') return progressText;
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
    app.lastValidProgress = 0;
    return { app, progressFill, progressText };
}

test('updateProgress clamps non-finite and non-numeric percentages to 0 instead of writing NaN%', () => {
    for (const badPct of [Number.NaN, undefined, 'invalid', {}, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
        const { app, progressFill, progressText } = loadProgressApp();
        app.updateProgress(badPct, 'Status');
        assert.equal(progressFill.style.width, '0%', String(badPct));
        assert.equal(app.lastValidProgress, 0, String(badPct));
        assert.equal(progressText.textContent, 'Status');
    }
});

test('updateProgress happy path clamps numeric bounds to [0, 100] and parses numeric strings', () => {
    const { app, progressFill, progressText } = loadProgressApp();

    app.updateProgress(42.5, 'Running...');
    assert.equal(progressFill.style.width, '42.5%');
    assert.equal(app.lastValidProgress, 42.5);
    assert.equal(progressText.textContent, 'Running...');

    app.updateProgress(150, 'Done');
    assert.equal(progressFill.style.width, '100%');
    assert.equal(app.lastValidProgress, 100);

    app.updateProgress(-10, 'Start');
    assert.equal(progressFill.style.width, '0%');
    assert.equal(app.lastValidProgress, 0);

    app.updateProgress('65', 'String pct');
    assert.equal(progressFill.style.width, '65%');
});

test('updateProgress handles missing progressFill or progressText DOM elements without throwing', () => {
    const { app: appNoFill, progressText } = loadProgressApp({ progressFill: null });
    assert.doesNotThrow(() => appNoFill.updateProgress(50, 'Halfway'));
    assert.equal(progressText.textContent, 'Halfway');
    assert.equal(appNoFill.lastValidProgress, 50);

    const { app: appNoText, progressFill } = loadProgressApp({ progressText: null });
    assert.doesNotThrow(() => appNoText.updateProgress(75, 'Almost done'));
    assert.equal(progressFill.style.width, '75%');
    assert.equal(appNoText.lastValidProgress, 75);

    const { app: appNoDom } = loadProgressApp({ progressFill: null, progressText: null });
    assert.doesNotThrow(() => appNoDom.updateProgress(100, 'Complete'));
    assert.equal(appNoDom.lastValidProgress, 100);
});
