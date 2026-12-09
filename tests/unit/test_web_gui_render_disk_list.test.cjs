const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function createRenderContext({ hasDiskList = true, hasTemplate = true, hasTemplateContent = true } = {}) {
    const appended = [];
    const diskList = {
        innerHTML: '',
        appendChild(node) {
            appended.push(node);
        },
    };

    const template = hasTemplateContent ? {
        content: {
            cloneNode() {
                const classes = new Set();
                const listeners = {};
                const radio = { checked: false, value: '' };
                const nameEl = { innerHTML: '', textContent: '' };
                const detailsEl = { textContent: '' };
                const metaEl = { textContent: '', className: '' };
                const diskItem = {
                    dataset: {},
                    classList: {
                        add(name) { classes.add(name); },
                        contains(name) { return classes.has(name); },
                    },
                    addEventListener(event, fn) { listeners[event] = fn; },
                };
                return {
                    diskItem,
                    radio,
                    nameEl,
                    detailsEl,
                    metaEl,
                    listeners,
                    querySelector(selector) {
                        if (selector === '.disk-item') return diskItem;
                        if (selector === 'input[type="radio"]') return radio;
                        if (selector === '.disk-name') return nameEl;
                        if (selector === '.disk-details') return detailsEl;
                        if (selector === '.disk-meta') return metaEl;
                        return null;
                    },
                };
            },
        },
    } : {};

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            getElementById(id) {
                if (id === 'diskList') return hasDiskList ? diskList : null;
                if (id === 'disk-item-template') return hasTemplate ? template : null;
                return null;
            },
        },
        Date,
        Math,
        JSON,
        Error,
    });

    vm.runInContext(
        `${coreSource}\n;globalThis.DiskBenchApp = DiskBenchApp;\n${disksSource}`,
        sandbox,
    );

    const app = Object.create(sandbox.DiskBenchApp.prototype);
    app.selectedDisk = null;
    app.getDiskAlias = () => null;
    app.selectDisk = () => {};

    return { app, diskList, appended };
}

test('renderDiskList shows empty-state message when no disks are suitable or input is invalid', () => {
    const { app, diskList, appended } = createRenderContext();

    // All disks unsuitable -> must show empty-state message instead of blank container
    app.renderDiskList([
        { device: '/dev/disk0', name: 'System', suitable_for_testing: false },
    ]);
    assert.match(diskList.innerHTML, /No suitable disks found for testing\./);
    assert.equal(appended.length, 0);

    // Null/undefined entries mixed with unsuitable disks -> must not throw TypeError
    diskList.innerHTML = '';
    app.renderDiskList([
        null,
        undefined,
        { device: '/dev/disk1', name: 'ReadOnly', suitable_for_testing: false },
    ]);
    assert.match(diskList.innerHTML, /No suitable disks found for testing\./);
    assert.equal(appended.length, 0);

    // Null / empty / non-array inputs -> must show empty-state message
    for (const invalid of [null, undefined, [], {}]) {
        diskList.innerHTML = '';
        app.renderDiskList(invalid);
        assert.match(diskList.innerHTML, /No suitable disks found for testing\./);
    }
});

test('renderDiskList happy path renders suitable disks and skips unsuitable ones', () => {
    const { app, diskList, appended } = createRenderContext();
    const suitable = {
        device: '/dev/disk2',
        name: 'Studio SSD',
        size: '2 TB',
        file_system: 'APFS',
        free_space: '1.2 TB',
        type: 'SSD',
        suitable_for_testing: true,
    };
    const unsuitable = {
        device: '/dev/disk0',
        name: 'System',
        suitable_for_testing: false,
    };

    app.renderDiskList([unsuitable, suitable]);

    assert.equal(diskList.innerHTML, '');
    assert.equal(appended.length, 1);
    assert.equal(appended[0].diskItem.dataset.diskPath, '/dev/disk2');
    assert.equal(appended[0].radio.value, '/dev/disk2');
    assert.equal(appended[0].nameEl.textContent, 'Studio SSD');
    assert.equal(appended[0].detailsEl.textContent, '/dev/disk2 • 2 TB • APFS • 1.2 TB free');
    assert.equal(appended[0].metaEl.textContent, 'SSD');
    assert.equal(appended[0].metaEl.className, 'disk-type ssd');
});

test('renderDiskList handles non-string disk.type without throwing TypeError', () => {
    const { app, appended } = createRenderContext();
    app.renderDiskList([
        {
            device: '/dev/disk3',
            name: 'Numeric Type Disk',
            size: '1 TB',
            file_system: 'APFS',
            type: 42,
            suitable_for_testing: true,
        },
        {
            device: '/dev/disk4',
            name: 'Null Type Disk',
            size: '500 GB',
            file_system: 'ExFAT',
            type: null,
            suitable_for_testing: true,
        },
    ]);

    assert.equal(appended.length, 2);
    assert.equal(appended[0].metaEl.className, 'disk-type ');
    assert.equal(appended[1].metaEl.className, 'disk-type ');
});

test('renderDiskList returns safely when #diskList or #disk-item-template is missing', () => {
    const sampleDisks = [
        {
            device: '/dev/disk5',
            name: 'External NVMe',
            size: '1 TB',
            file_system: 'APFS',
            type: 'SSD',
            suitable_for_testing: true,
        },
    ];

    const missingList = createRenderContext({ hasDiskList: false });
    assert.doesNotThrow(() => missingList.app.renderDiskList(sampleDisks));
    assert.equal(missingList.appended.length, 0);

    const missingTemplate = createRenderContext({ hasTemplate: false });
    assert.doesNotThrow(() => missingTemplate.app.renderDiskList(sampleDisks));
    assert.equal(missingTemplate.appended.length, 0);

    const missingTemplateContent = createRenderContext({ hasTemplateContent: false });
    assert.doesNotThrow(() => missingTemplateContent.app.renderDiskList(sampleDisks));
    assert.equal(missingTemplateContent.appended.length, 0);
});
