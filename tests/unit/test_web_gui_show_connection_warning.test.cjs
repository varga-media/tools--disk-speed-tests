const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const apiSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-api.js'), 'utf8');

function loadWarningApp(progressSection) {
    const elements = new Map();
    if (progressSection) {
        elements.set('progressSection', progressSection);
    }

    const prepended = [];
    const created = [];

    const document = {
        getElementById(id) {
            return elements.get(id) || null;
        },
        createElement(tag) {
            const removedClasses = [];
            const el = {
                tagName: tag.toUpperCase(),
                id: '',
                className: '',
                innerHTML: '',
                classList: {
                    remove(cls) {
                        removedClasses.push(cls);
                    },
                    removedClasses,
                },
            };
            created.push(el);
            return el;
        },
        body: {
            prepend(node) {
                prepended.push(node);
            },
        },
    };

    const sandbox = vm.createContext({
        console: { ...console, error() {}, warn() {} },
        document,
    });
    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${apiSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    return { app, created, prepended };
}

test('showConnectionWarning does not throw when progressSection exists but has no firstChild', () => {
    const insertions = [];
    const progressSection = {
        firstChild: null,
        insertBefore(node, refNode) {
            insertions.push({ node, refNode });
        },
    };

    const { app, created } = loadWarningApp(progressSection);
    app.showConnectionWarning();

    assert.equal(created.length, 1);
    assert.equal(created[0].id, 'connectionWarningBanner');
    assert.equal(insertions.length, 1);
    assert.equal(insertions[0].node, created[0]);
    assert.equal(insertions[0].refNode, null);
    assert.deepEqual(created[0].classList.removedClasses, ['hidden']);
});

test('showConnectionWarning inserts banner before firstChild.nextSibling when progressSection has children', () => {
    const insertions = [];
    const secondChild = { id: 'secondChild' };
    const progressSection = {
        firstChild: { id: 'firstChild', nextSibling: secondChild },
        insertBefore(node, refNode) {
            insertions.push({ node, refNode });
        },
    };

    const { app, created } = loadWarningApp(progressSection);
    app.showConnectionWarning();

    assert.equal(created.length, 1);
    assert.equal(insertions.length, 1);
    assert.equal(insertions[0].node, created[0]);
    assert.equal(insertions[0].refNode, secondChild);
    assert.deepEqual(created[0].classList.removedClasses, ['hidden']);
});
