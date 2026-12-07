const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const progressSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-progress.js'), 'utf8');

function loadEnhancedProgressApp(initialDuration = 300) {
    const progressFill = { style: { width: '0%' } };
    const progressText = { textContent: '' };
    const elapsedEl = { textContent: '' };
    const remainingEl = { textContent: '' };
    const progressDetails = { innerHTML: '' };

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            createElement() {
                return {
                    _text: '',
                    set textContent(v) { this._text = String(v); },
                    get innerHTML() { return this._text; },
                };
            },
            getElementById(id) {
                if (id === 'progressFill') return progressFill;
                if (id === 'progressText') return progressText;
                if (id === 'elapsedTime') return elapsedEl;
                if (id === 'remainingTime') return remainingEl;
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
    app.lastValidProgress = 0;
    app.currentTestDuration = initialDuration;

    const timingCalls = [];
    const origUpdateProgressTiming = app.updateProgressTiming.bind(app);
    app.updateProgressTiming = (elapsed, remaining, total) => {
        timingCalls.push({ elapsed, remaining, total });
        origUpdateProgressTiming(elapsed, remaining, total);
    };

    return { app, progressFill, progressText, timingCalls };
}

test('updateEnhancedProgress ignores non-object testInfo without throwing or mutating state', () => {
    for (const badInput of [null, undefined, 'invalid', 42]) {
        const { app, timingCalls } = loadEnhancedProgressApp(300);
        app.updateEnhancedProgress(badInput);
        assert.equal(app.currentTestDuration, 300);
        assert.equal(timingCalls.length, 0);
    }
});

test('updateEnhancedProgress sanitizes non-finite and non-numeric fields without corrupting duration or jumping to 100%', () => {
    const { app, progressFill, timingCalls } = loadEnhancedProgressApp(300);

    app.updateEnhancedProgress({
        progress: Number.POSITIVE_INFINITY,
        elapsed_time: 'invalid',
        remaining_time: Number.NaN,
        estimated_duration: 'corrupt',
    });

    assert.equal(app.currentTestDuration, 300);
    assert.equal(progressFill.style.width, '0%');
    assert.equal(app.lastValidProgress, 0);
    assert.deepEqual(timingCalls, [{ elapsed: 0, remaining: 0, total: 300 }]);
});

test('updateEnhancedProgress happy path updates progress, duration, and timing for valid inputs', () => {
    const { app, progressFill, progressText, timingCalls } = loadEnhancedProgressApp(300);

    app.updateEnhancedProgress({
        progress: 42.5,
        elapsed_time: 120,
        remaining_time: 480,
        estimated_duration: 600,
        test_phase_name: 'ProRes 422 Playback',
    });

    assert.equal(app.currentTestDuration, 600);
    assert.equal(progressFill.style.width, '42.5%');
    assert.equal(progressText.textContent, 'ProRes 422 Playback');
    assert.equal(app.lastValidProgress, 42.5);
    assert.deepEqual(timingCalls, [{ elapsed: 120, remaining: 480, total: 600 }]);
});
