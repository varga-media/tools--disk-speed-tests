/**
 * QLab Disk Performance Tester - Disk & Test Management Module
 * Disk loading/selection, test types, custom tests, test control.
 */

DiskBenchApp.prototype.loadAvailableDisks = async function() {
    const diskList = document.getElementById('diskList');
    if (!diskList) return;
    diskList.innerHTML = '<div class="loading"><i class="fas fa-spinner fa-spin"></i> Loading available disks...</div>';

    try {
        const result = await this.executeDiskBenchCommand(['--list-disks', '--json']);
        if (result && result.disks) {
            this.availableDisks = result.disks;
            this.renderDiskList(result.disks);
        } else {
            throw new Error('No disk data received');
        }
    } catch (error) {
        console.error('Failed to load disks:', error);
        diskList.innerHTML = `
            <div class="loading">
                <i class="fas fa-exclamation-triangle"></i>
                Failed to load disks. Please ensure the diskbench helper binary is available.
                <br><br>
                <button class="btn btn-secondary" onclick="app.loadAvailableDisks()">
                    <i class="fas fa-retry"></i> Retry
                </button>
            </div>
        `;
    }
};

DiskBenchApp.prototype.renderDiskList = function(disks) {
    const diskList = document.getElementById('diskList');
    const template = document.getElementById('disk-item-template');
    if (!diskList || !template || !template.content) return;

    const suitableDisks = Array.isArray(disks)
        ? disks.filter(disk => disk && disk.suitable_for_testing)
        : [];

    if (suitableDisks.length === 0) {
        diskList.innerHTML = '<div class="loading"><i class="fas fa-info-circle"></i> No suitable disks found for testing.</div>';
        return;
    }

    diskList.innerHTML = '';
    suitableDisks.forEach(disk => {
        const clone = template.content.cloneNode(true);
        const diskItem = clone.querySelector('.disk-item');
        diskItem.dataset.diskPath = disk.device;

        const isSelected = this.selectedDisk && this.selectedDisk.device === disk.device;
        if (isSelected) {
            diskItem.classList.add('selected');
            clone.querySelector('input[type="radio"]').checked = true;
        }
        clone.querySelector('input[type="radio"]').value = disk.device;

        const alias = this.getDiskAlias(disk.device);
        const nameEl = clone.querySelector('.disk-name');
        if (alias) {
            nameEl.innerHTML = `${this._escapeHTML(alias)} <span class="disk-original-name">(${this._escapeHTML(disk.name)})</span>`;
        } else {
            nameEl.textContent = disk.name;
        }

        const detailsText = `${disk.device} • ${disk.size} • ${disk.file_system}${disk.free_space ? ` • ${disk.free_space} free` : ''}`;
        clone.querySelector('.disk-details').textContent = detailsText;

        const typeEl = clone.querySelector('.disk-meta');
        typeEl.textContent = disk.type;
        typeEl.className = `disk-type ${typeof disk.type === 'string' ? disk.type.toLowerCase() : ''}`;

        diskItem.addEventListener('click', () => this.selectDisk(disk.device, disk));
        diskList.appendChild(clone);
    });
};

DiskBenchApp.prototype.selectDisk = function(diskPath, diskInfo) {
    this.selectedDisk = diskInfo;
    document.querySelectorAll('.disk-item').forEach(item => {
        const isMatch = item.dataset?.diskPath === diskPath;
        if (isMatch) item.classList.add('selected');
        else item.classList.remove('selected');
        const radio = item.querySelector('input[type="radio"]');
        if (radio) radio.checked = isMatch;
    });

    const aliasInput = document.getElementById('diskAliasInput');
    const saveAliasBtn = document.getElementById('saveDiskAlias');
    if (aliasInput) { aliasInput.disabled = false; aliasInput.value = this.getDiskAlias(diskPath) || ''; }
    if (saveAliasBtn) saveAliasBtn.disabled = false;
    this.updateUI();
};

DiskBenchApp.prototype.loadTests = async function() {
    try {
        const resp = await fetch('/api/tests');
        const data = await resp.json();
        if (!data || !data.success || !data.tests || typeof data.tests !== 'object' || Array.isArray(data.tests) || !Array.isArray(data.order)) {
            console.warn('Tests API returned unexpected format', data);
            return;
        }
        this.renderTestOptions(data.tests, data.order);
        if (!this.selectedTestType && data.order.length > 0) {
            this.selectedTestType = data.order[0];
            const firstRadio = document.querySelector(`input[name="testType"][value="${this.selectedTestType}"]`);
            if (firstRadio) firstRadio.checked = true;
        }
        this.updateUI();
        this.updateTestDescription();
    } catch (e) {
        console.error('Failed to load tests:', e);
    }
};

DiskBenchApp.prototype.renderTestOptions = function(testsById, order) {
    const container = document.querySelector('.test-types');
    const template = document.getElementById('test-option-template');
    if (!container || !template) return;

    const safeTests = (testsById && typeof testsById === 'object' && !Array.isArray(testsById)) ? testsById : {};
    const safeOrder = Array.isArray(order) ? order : [];
    this.testsCatalog = { tests: safeTests, order: safeOrder };
    container.innerHTML = '';

    safeOrder.forEach(id => {
        const t = (safeTests[id] && typeof safeTests[id] === 'object') ? safeTests[id] : {};
        const clone = template.content.cloneNode(true);
        const radio = clone.querySelector('input[type="radio"]');
        radio.value = id;
        if (this.selectedTestType === id) radio.checked = true;

        const label = t.display_label || id;
        clone.querySelector('.test-label').textContent = `${label}: ${t.name || id}`;

        if (label === 'Test 1') {
            clone.querySelector('.test-card').classList.add('recommended');
            clone.querySelector('.badge').classList.remove('hidden');
        }

        clone.querySelector('.info-icon').onclick = (e) => { e.preventDefault(); showPatternInfo(id); };
        clone.querySelector('.test-description').textContent = t.description || '';

        const minutes = t.duration ? Math.round(t.duration / 60) : null;
        if (minutes) clone.querySelector('.test-duration').textContent = `⏱️ Dauer: ${minutes} Minuten`;
        container.appendChild(clone);
    });

    // Custom tests
    if (this.customTests) {
        Object.entries(this.customTests).forEach(([id, test]) => {
            if (!test || typeof test !== 'object' || !test.params || typeof test.params !== 'object') return;
            const clone = template.content.cloneNode(true);
            const radio = clone.querySelector('input[type="radio"]');
            radio.value = id;
            if (this.selectedTestType === id) radio.checked = true;
            clone.querySelector('.test-label').textContent = test.name;
            clone.querySelector('.test-description').textContent =
                `${test.params.block_size} blocks, ${test.params.rw_mix}% Read, ${test.params.numjobs} jobs`;
            const rawDuration = Number(test.params.duration);
            if (test.params.duration !== null && test.params.duration !== '' && Number.isFinite(rawDuration) && rawDuration > 0) {
                const minutes = Math.round(rawDuration / 60);
                clone.querySelector('.test-duration').textContent = `⏱️ Duration: ${minutes < 1 ? rawDuration + 's' : minutes + 'm'}`;
            }

            const card = clone.querySelector('.test-card');
            const deleteBtn = document.createElement('button');
            deleteBtn.className = 'btn-delete-custom';
            deleteBtn.innerHTML = '<i class="fas fa-trash"></i>';
            deleteBtn.onclick = (e) => { e.preventDefault(); e.stopPropagation(); if (confirm(`Delete custom test "${test.name}"?`)) this.deleteCustomTest(id); };
            card.appendChild(deleteBtn);
            clone.querySelector('.info-icon').style.display = 'none';
            container.appendChild(clone);
        });
    }

    // Create Custom Test button
    const createBtn = document.createElement('div');
    createBtn.className = 'test-option';
    createBtn.id = 'createCustomTestBtn';
    createBtn.innerHTML = `<div class="test-card create-custom"><div class="create-icon"><i class="fas fa-plus-circle"></i></div><h4>Create Custom Test</h4><p>Define your own parameters</p></div>`;
    createBtn.addEventListener('click', () => this.openCustomTestModal());
    container.appendChild(createBtn);

    this.bindTestTypeListeners();
    this.updateTestDescription();
};

DiskBenchApp.prototype.loadCustomTests = function() {
    try {
        const stored = localStorage.getItem('qlab_custom_tests');
        const parsed = stored ? JSON.parse(stored) : {};
        this.customTests = parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
    } catch (e) {
        console.error('Failed to load custom tests', e);
        this.customTests = {};
    }
};

DiskBenchApp.prototype.saveCustomTest = function() {
    const nameEl = document.getElementById('customTestName');
    const blockSizeEl = document.getElementById('customBlockSize');
    const durationEl = document.getElementById('customDuration');
    const rwMixEl = document.getElementById('customRwMix');
    const numJobsEl = document.getElementById('customNumJobs');
    const ioDepthEl = document.getElementById('customIoDepth');
    const targetRateEl = document.getElementById('customTargetRate');
    if (!nameEl || !blockSizeEl || !durationEl || !rwMixEl || !numJobsEl || !ioDepthEl || !targetRateEl) return;

    const name = nameEl.value.trim();
    if (!name) { alert('Please enter a test name'); return; }

    const params = {
        name, block_size: blockSizeEl.value.trim(),
        duration: parseInt(durationEl.value),
        rw_mix: parseInt(rwMixEl.value),
        numjobs: parseInt(numJobsEl.value),
        iodepth: parseInt(ioDepthEl.value),
        target_rate: targetRateEl.value.trim()
    };

    if (!this.customTests || typeof this.customTests !== 'object' || Array.isArray(this.customTests)) {
        this.customTests = {};
    }
    const id = 'custom_' + Date.now();
    this.customTests[id] = { id, name, params };
    try {
        localStorage.setItem('qlab_custom_tests', JSON.stringify(this.customTests));
    } catch (e) {
        console.error('Failed to save custom tests', e);
    }
    this.closeCustomTestModal();
    this.loadTests();
};

DiskBenchApp.prototype.deleteCustomTest = function(id) {
    if (typeof id !== 'string' || !id || !this.customTests || typeof this.customTests !== 'object') return;
    if (Object.prototype.hasOwnProperty.call(this.customTests, id)) {
        delete this.customTests[id];
        try {
            localStorage.setItem('qlab_custom_tests', JSON.stringify(this.customTests));
        } catch (e) {
            console.error('Failed to save custom tests', e);
        }
        if (this.selectedTestType === id) this.selectedTestType = null;
        this.loadTests();
    }
};

DiskBenchApp.prototype.openCustomTestModal = function() {
    const modal = document.getElementById('customTestModal');
    if (modal) modal.classList.remove('hidden');
};

DiskBenchApp.prototype.closeCustomTestModal = function() {
    const modal = document.getElementById('customTestModal');
    if (modal) modal.classList.add('hidden');
    const form = document.getElementById('customTestForm');
    if (form) form.reset();
    const rwMixValue = document.getElementById('rwMixValue');
    if (rwMixValue) rwMixValue.textContent = '50';
};

DiskBenchApp.prototype.updateTestDescription = function() {
    const descEl = document.getElementById('testDescription');
    if (!descEl) return;

    let selected = this.selectedTestType;
    if (!selected) {
        const checked = document.querySelector('input[name="testType"]:checked');
        if (checked) selected = checked.value;
    }

    if (!selected) {
        descEl.innerHTML = `<div class="loading"><i class="fas fa-info-circle"></i> Select a test to see details.</div>`;
        return;
    }

    const catalog = (this.testsCatalog && this.testsCatalog.tests) ? this.testsCatalog.tests : null;
    const staticMap = {
        'quick_max_speed': { name: 'Quick Max Speed Test', description: 'Schneller Maximaltest (ca. 1 Minute). Eignet sich für eine schnelle Einschätzung der maximalen Lese-/Schreibgeschwindigkeit.', duration: 60 },
        'qlab_prores_422_show': { name: 'QLab ProRes 422 Show Pattern', description: 'Realistische QLab-Show (2,75h): 1x4K + 3xHD ProRes 422 inkl. Crossfades. Bewertet Stabilität und Durchsatz.', duration: 9900 },
        'qlab_prores_hq_show': { name: 'QLab ProRes HQ Show Pattern', description: 'Anspruchsvolle QLab-Show (2,75h) mit ProRes HQ. Eignet sich für 4K/HQ-Workflows und Worst-Case Crossfades.', duration: 9900 },
        'thermal_maximum_analyser': { name: 'Thermal Maximum Analyser', description: '1,5h Dauerlast zur Erkennung von thermischem Throttling und Langzeitverhalten.', duration: 5400 }
    };

    const hasOwn = Object.prototype.hasOwnProperty;
    const fromCatalog = (catalog && typeof catalog === 'object' && hasOwn.call(catalog, selected) && catalog[selected] && typeof catalog[selected] === 'object')
        ? catalog[selected]
        : null;
    const fromStatic = hasOwn.call(staticMap, selected) ? staticMap[selected] : null;
    const t = fromCatalog || fromStatic || {};
    const title = t.display_label ? `${t.display_label}: ${t.name || ''}` : (t.name || selected);
    const desc = t.description || '';
    const minutes = t.duration ? Math.round(t.duration / 60) : null;

    descEl.innerHTML = `
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;color:var(--dark-color)">
            <i class="fas fa-circle-info" style="color:var(--info-color)"></i>
            <strong>${this._escapeHTML(title)}</strong>
        </div>
        <p>${this._escapeHTML(desc)}</p>
        ${minutes ? `<div class="test-duration">⏱️ Duration: ${this._escapeHTML(minutes)} minutes</div>` : ''}
    `;
};

// Test control methods (startTest, stopTest, etc.) are in app-api.js
