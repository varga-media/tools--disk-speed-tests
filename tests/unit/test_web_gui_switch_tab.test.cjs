const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');

function makeElement(id, initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        id,
        classList: {
            add(cls) { classes.add(cls); },
            remove(cls) { classes.delete(cls); },
            contains(cls) { return classes.has(cls); },
        },
    };
}

function loadApp(elementsById, sections, navLinks) {
    const document = {
        getElementById(id) {
            return Object.prototype.hasOwnProperty.call(elementsById, id) ? elementsById[id] : null;
        },
        querySelectorAll(selector) {
            if (selector === '.tab-content') return sections;
            if (selector === '.nav-link') return navLinks;
            return [];
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document,
    });
    vm.runInContext(`${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;`, sandbox);

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.currentTab = 'testing';
    app.updateSetupUICalls = 0;
    app.updateSetupUI = function() {
        this.updateSetupUICalls += 1;
    };
    return app;
}

test('switchTab does not throw or hide active tab when tabId is missing or invalid', () => {
    const testingSection = makeElement('testingSection', []);
    const testingTab = makeElement('testingTab', ['active']);
    const app = loadApp(
        { testingSection, testingTab },
        [testingSection],
        [testingTab],
    );

    assert.doesNotThrow(() => app.switchTab(null));
    assert.doesNotThrow(() => app.switchTab(''));
    assert.doesNotThrow(() => app.switchTab('nonexistent'));

    assert.equal(testingSection.classList.contains('hidden'), false);
    assert.equal(testingTab.classList.contains('active'), true);
    assert.equal(app.currentTab, 'testing');
    assert.equal(app.updateSetupUICalls, 0);
});

test('switchTab does not mutate DOM when only section or only tab element exists', () => {
    const testingSection = makeElement('testingSection', []);
    const testingTab = makeElement('testingTab', ['active']);
    const orphanSection = makeElement('orphanSection', ['hidden']);
    const app = loadApp(
        { testingSection, testingTab, orphanSection },
        [testingSection, orphanSection],
        [testingTab],
    );

    assert.doesNotThrow(() => app.switchTab('orphan'));
    assert.equal(testingSection.classList.contains('hidden'), false);
    assert.equal(orphanSection.classList.contains('hidden'), true);
    assert.equal(testingTab.classList.contains('active'), true);
    assert.equal(app.currentTab, 'testing');
});

test('switchTab switches valid tabs and invokes updateSetupUI for setup tab', () => {
    const testingSection = makeElement('testingSection', []);
    const setupSection = makeElement('setupSection', ['hidden']);
    const testingTab = makeElement('testingTab', ['active']);
    const setupTab = makeElement('setupTab', []);
    const app = loadApp(
        { testingSection, setupSection, testingTab, setupTab },
        [testingSection, setupSection],
        [testingTab, setupTab],
    );

    app.switchTab('setup');

    assert.equal(testingSection.classList.contains('hidden'), true);
    assert.equal(setupSection.classList.contains('hidden'), false);
    assert.equal(testingTab.classList.contains('active'), false);
    assert.equal(setupTab.classList.contains('active'), true);
    assert.equal(app.currentTab, 'setup');
    assert.equal(app.updateSetupUICalls, 1);

    app.switchTab('testing');

    assert.equal(testingSection.classList.contains('hidden'), false);
    assert.equal(setupSection.classList.contains('hidden'), true);
    assert.equal(testingTab.classList.contains('active'), true);
    assert.equal(setupTab.classList.contains('active'), false);
    assert.equal(app.currentTab, 'testing');
    assert.equal(app.updateSetupUICalls, 1);
});
