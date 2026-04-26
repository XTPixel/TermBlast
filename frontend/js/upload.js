/**
 * TermBlast - 文件上传模块
 */

const UploadModule = {
    currentFile: null,
    mergeStrategy: 'append',
    isImporting: false,
    progressInterval: null  // 用于跟踪进度模拟间隔
};

// 确保全局可访问
window.UploadModule = UploadModule;

UploadModule.init = function() {
    // 重置状态
    this.isImporting = false;
    this.resetModal();

    const dropZone = document.getElementById('import-drop-zone');
    const fileInput = document.getElementById('import-file-input');
    const selectBtn = document.getElementById('import-select-btn');
    const startBtn = document.getElementById('import-start-btn');

    // 点击选择文件
    selectBtn?.addEventListener('click', () => {
        fileInput.value = '';  // 重置以便选择相同文件
        fileInput?.click();
    });

    // 文件选择
    fileInput?.addEventListener('change', (e) => {
        if (e.target.files && e.target.files.length > 0) {
            this.handleFileSelect(e.target.files[0]);
        }
    });

    // 拖拽上传
    dropZone?.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
    });

    dropZone?.addEventListener('dragleave', () => {
        dropZone.classList.remove('drag-over');
    });

    dropZone?.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length > 0) {
            this.handleFileSelect(e.dataTransfer.files[0]);
        }
    });

    // 开始分析按钮
    startBtn?.addEventListener('click', () => this.startImport());

    // 合并策略按钮
    document.querySelectorAll('.strategy-buttons button').forEach(btn => {
        btn.addEventListener('click', () => {
            this.mergeStrategy = btn.dataset.strategy;
            this.startImport();
        });
    });
};

UploadModule.handleFileSelect = function(file) {
    const validExtensions = ['.pdf', '.md', '.txt'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();

    if (!validExtensions.includes(ext)) {
        showToast('请上传 PDF、Markdown 或文本文件', 'error');
        return;
    }

    this.currentFile = file;

    // 显示文件信息
    const dropZone = document.getElementById('import-drop-zone');
    const progress = document.getElementById('import-progress');
    const footer = document.getElementById('import-modal-footer');

    if (dropZone) dropZone.style.display = 'none';
    if (progress) {
        progress.style.display = 'block';
        progress.querySelector('.progress-filename').textContent = file.name;
        progress.querySelector('.progress-status').textContent = '准备上传...';
        progress.querySelector('.progress-fill').style.width = '10%';
    }
    if (footer) footer.style.display = 'flex';

    // 显示开始分析按钮
    const startBtn = document.getElementById('import-start-btn');
    if (startBtn) startBtn.style.display = 'inline-block';
};

UploadModule.startImport = function() {
    if (!this.currentFile) {
        showToast('请先选择文件', 'error');
        return;
    }

    this.isImporting = true;

    const progress = document.getElementById('import-progress');
    const footer = document.getElementById('import-modal-footer');
    const startBtn = document.getElementById('import-start-btn');

    if (progress) {
        progress.querySelector('.progress-status').textContent = '上传中...';
        progress.querySelector('.progress-fill').style.width = '30%';
    }
    if (startBtn) startBtn.style.display = 'none';
    if (footer) footer.style.display = 'none';

    const self = this;

    (async function() {
        try {
            const formData = new FormData();
            formData.append('file', self.currentFile);
            formData.append('merge_strategy', self.mergeStrategy);

            // 模拟进度更新
            self.simulateProgress();

            const response = await fetch('/api/terms/import', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (result.code !== 0) {
                throw new Error(result.message);
            }

            // 显示结果
            self.showResult(result.data);

        } catch (error) {
            showToast('导入失败: ' + error.message, 'error');
            self.resetModal();
        } finally {
            self.isImporting = false;
        }
    })();
};

UploadModule.simulateProgress = function() {
    // 清除之前的进度模拟
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
        this.progressInterval = null;
    }

    let progress = 40;
    this.progressInterval = setInterval(() => {
        progress += Math.random() * 10;
        if (progress >= 90) {
            clearInterval(this.progressInterval);
            this.progressInterval = null;
            progress = 90;
        }
        const progressFill = document.getElementById('import-progress-fill');
        if (progressFill) progressFill.style.width = progress + '%';

        const status = document.querySelector('.progress-status');
        if (status) {
            if (progress < 60) {
                status.textContent = 'PDF 解析中...';
            } else if (progress < 85) {
                status.textContent = 'LLM 分析中...';
            } else {
                status.textContent = '入库中...';
            }
        }
    }, 500);
};

UploadModule.showResult = function(data) {
    const progress = document.getElementById('import-progress');
    const result = document.getElementById('import-result');
    const footer = document.getElementById('import-modal-footer');

    if (progress) progress.style.display = 'none';
    if (result) {
        result.style.display = 'block';
        result.querySelector('h3').textContent = '导入完成';
        result.querySelector('#result-stats').innerHTML = `
            <div class="stat-item">
                <div class="stat-value">${data.total_extracted || 0}</div>
                <div class="stat-label">提取术语</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${data.new_added || 0}</div>
                <div class="stat-label">新增</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${data.duplicates_skipped || 0}</div>
                <div class="stat-label">跳过</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${data.links_created || 0}</div>
                <div class="stat-label">创建关联</div>
            </div>
        `;
    }
    if (footer) {
        footer.style.display = 'flex';
        footer.innerHTML = `
            <button class="btn btn-secondary" onclick="UploadModule.resetModal(); UploadModule.init()">关闭</button>
            <button class="btn btn-primary" onclick="UploadModule.resetModal(); UploadModule.init()">再导一篇</button>
        `;
    }

    // 刷新术语列表
    loadTerms();
};

UploadModule.resetModal = function() {
    // 清除进度模拟
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
        this.progressInterval = null;
    }

    const dropZone = document.getElementById('import-drop-zone');
    const progress = document.getElementById('import-progress');
    const result = document.getElementById('import-result');
    const footer = document.getElementById('import-modal-footer');
    const startBtn = document.getElementById('import-start-btn');
    const fileInput = document.getElementById('import-file-input');

    if (dropZone) {
        dropZone.style.display = 'block';
        dropZone.classList.remove('drag-over');
    }
    if (progress) progress.style.display = 'none';
    if (result) result.style.display = 'none';
    if (startBtn) startBtn.style.display = 'none';
    if (fileInput) fileInput.value = '';

    // 重置 footer 为原始状态
    if (footer) {
        footer.style.display = 'none';
        footer.innerHTML = `
            <div class="merge-strategy" id="merge-strategy" style="display: none;">
                <p>发现重复术语，请选择合并策略：</p>
                <div class="strategy-buttons">
                    <button class="btn btn-outline" data-strategy="append">追加模式</button>
                    <button class="btn btn-outline" data-strategy="override">覆盖模式</button>
                    <button class="btn btn-outline" data-strategy="new_variant">新建变体</button>
                    <button class="btn btn-outline" data-strategy="ask">询问</button>
                </div>
            </div>
            <button class="btn btn-primary" id="import-start-btn">开始分析</button>
        `;
    }

    this.currentFile = null;
};