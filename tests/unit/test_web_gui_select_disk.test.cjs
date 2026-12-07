const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const coreSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-core.js'), 'utf8');
const disksSource = fs.readFileSync(path.join(__dirname, '..', '..', 'web-gui', 'app-disks.js'), 'utf8');

function makeDiskItem(device) {
    const classes = new Set();
    const radio = { checked: false, value: device };
    return {
        dataset: { diskPath: device },
        classList: {
            add(name) { classes.add(name); },
            remove(name) { classes.delete(name); },
            contains(name) { return classes.has(name); },
        },
        querySelector(selector) {
            if (selector === 'input[type="radio"]') return radio;
            return null;
        },
        radio,
    };
}

function loadDiskContext(devices) {
    const diskItems = devices.map(makeDiskItem);
    const aliasInput = { disabled: true, value: '' };
    const saveAliasBtn = { disabled: true };
    let uiUpdated = 0;

    const sandbox = vm.createContext({
        console: { ...console, error() {} },
        document: {
            querySelectorAll(selector) {
                if (selector === '.disk-item') return diskItems;
                return [];
            },
            querySelector(selector) {
                const prefix = '[data-disk-path="';
                const suffix = '"]';
                if (selector.startsWith(prefix) && selector.endsWith(suffix)) {
                    const value = selector.slice(prefix.length, -suffix.length);
                    if (/["\\]/.test(value)) {
                        throw new SyntaxError(`Failed to execute 'querySelector' on 'Document': '${selector}' is not a valid selector.`);
                    }
                    return diskItems.find(item => item.dataset.diskPath === value) || null;
                }
                return null;
            },
            getElementById(id) {
                if (id === 'diskAliasInput') return aliasInput;
                if (id === 'saveDiskAlias') return saveAliasBtn;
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
    app.getDiskAlias = (diskPath) => (diskPath === '/Volumes/SSD "2"' ? 'Quoted SSD' : 'Studio');
    app.updateUI = () => { uiUpdated += 1; };

    return { app, diskItems, aliasInput, saveAliasBtn, getUiUpdated: () => uiUpdated };
}

test('selectDisk safely selects disk paths containing quotes or backslashes without querySelector SyntaxError', () => {
    const quotedPath = '/Volumes/SSD "2"';
    const backslashPath = 'C:\\Disk\\Bench';
    const { app, diskItems, aliasInput, saveAliasBtn, getUiUpdated } = loadDiskContext([
        '/Volumes/NVMe',
        quotedPath,
        backslashPath,
    ]);

    app.selectDisk(quotedPath, { device: quotedPath, name: 'SSD 2' });
    assert.equal(app.selectedDisk.device, quotedPath);
    assert.equal(diskItems[0].classList.contains('selected'), false);
    assert.equal(diskItems[1].classList.contains('selected'), true);
    assert.equal(diskItems[1].radio.checked, true);
    assert.equal(aliasInput.disabled, false);
    assert.equal(aliasInput.value, 'Quoted SSD');
    assert.equal(saveAliasBtn.disabled, false);
    assert.equal(getUiUpdated(), 1);

    app.selectDisk(backslashPath, { device: backslashPath, name: 'WinDisk' });
    assert.equal(diskItems[1].classList.contains('selected'), false);
    assert.equal(diskItems[2].classList.contains('selected'), true);
    assert.equal(diskItems[2].radio.checked, true);
    assert.equal(getUiUpdated(), 2);
});

test('selectDisk happy path selects standard disk item and resets previous selection', () => {
    const { app, diskItems, aliasInput, saveAliasBtn, getUiUpdated } = loadDiskContext([
        '/Volumes/NVMe',
        '/Volumes/Backup',
    ]);
    diskItems[0].classList.add('selected');
    diskItems[0].radio.checked = true;

    app.selectDisk('/Volumes/Backup', { device: '/Volumes/Backup', name: 'Backup' });

    assert.equal(diskItems[0].classList.contains('selected'), false);
    assert.equal(diskItems[0].radio.checked, false);
    assert.equal(diskItems[1].classList.contains('selected'), true);
    assert.equal(diskItems[1].radio.checked, true);
    assert.equal(aliasInput.value, 'Studio');
    assert.equal(saveAliasBtn.disabled, false);
    assert.equal(getUiUpdated(), 1);
});

test('selectDisk does not crash when a disk-item lacks a radio input element', () => {
    const { app, diskItems, aliasInput, saveAliasBtn, getUiUpdated } = loadDiskContext([
        '/Volumes/NVMe',
        '/Volumes/Backup',
    ]);
    diskItems[0].querySelector = () => null;

    assert.doesNotThrow(() => {
        app.selectDisk('/Volumes/Backup', { device: '/Volumes/Backup', name: 'Backup' });
    });

    assert.equal(diskItems[0].classList.contains('selected'), false);
    assert.equal(diskItems[1].classList.contains('selected'), true);
    assert.equal(diskItems[1].radio.checked, true);
    assert.equal(aliasInput.disabled, false);
    assert.equal(aliasInput.value, 'Studio');
    assert.equal(saveAliasBtn.disabled, false);
    assert.equal(getUiUpdated(), 1);
});
