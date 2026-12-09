const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const setupSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-setup.js'), 'utf8');

function makeElement(initialClasses = []) {
    const classes = new Set(initialClasses);
    return {
        classList: {
            add(c) { classes.add(c); },
            remove(c) { classes.delete(c); },
            contains(c) { return classes.has(c); },
        },
    };
}

function loadApp(elementsMap) {
    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                return elementsMap.has(id) ? elementsMap.get(id) : null;
            },
        },
        JSON,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${setupSource}`,
        sandbox,
    );
    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.currentTab = 'setup';
    return app;
}

test('closeSetup hides setupWizard, shows testingSection, and switches tab to testing', () => {
    const setupWizard = makeElement();
    const testingSection = makeElement(['hidden']);
    const app = loadApp(new Map([
        ['setupWizard', setupWizard],
        ['testingSection', testingSection],
    ]));

    app.closeSetup();

    assert.equal(setupWizard.classList.contains('hidden'), true);
    assert.equal(testingSection.classList.contains('hidden'), false);
    assert.equal(app.currentTab, 'testing');
});

test('closeSetup does not throw when setupWizard or testingSection is missing from DOM', () => {
    const testingSection = makeElement(['hidden']);
    const appMissingWizard = loadApp(new Map([['testingSection', testingSection]]));
    assert.doesNotThrow(() => appMissingWizard.closeSetup());
    assert.equal(testingSection.classList.contains('hidden'), false);
    assert.equal(appMissingWizard.currentTab, 'testing');

    const setupWizard = makeElement();
    const appMissingTesting = loadApp(new Map([['setupWizard', setupWizard]]));
    assert.doesNotThrow(() => appMissingTesting.closeSetup());
    assert.equal(setupWizard.classList.contains('hidden'), true);
    assert.equal(appMissingTesting.currentTab, 'testing');

    const appMissingBoth = loadApp(new Map());
    assert.doesNotThrow(() => appMissingBoth.closeSetup());
    assert.equal(appMissingBoth.currentTab, 'testing');
});
