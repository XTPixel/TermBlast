/**
 * TermBlast - 文件上传模块（支持批量上传）
 */

const UploadModule = {
    selectedFiles: [],      // 改为数组支持多文件
    mergeStrategy: 'append',
    isImporting: false,
    progressInterval: null,
    currentFileIndex: 0,   // 当前处理的文件索引
    totalFiles: 0          // 总文件数
};

// 确保全局可访问
window.UploadModule = UploadModule;

UploadModule.init = function() {
    this.isImporting = false;
    this.resetModal();

    const dropZone = document.getElementById('import-drop-zone');
    const fileInput = document.getElementById('import-file-input');
    const selectBtn = document.getElementById('import-select-btn');

    // 点击选择文件（支持多选）
    selectBtn?.addEventListener('click', () => {
        fileInput.value = '';
        fileInput?.click();
    });

    // 文件选择（支持多选）
    fileInput?.addEventListener('change', (e) => {
        if (e.target.files && e.target.files.length > 0) {
            this.handleFileSelect(Array.from(e.target.files));
        }
    });

    // 拖拽上传（支持多选）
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
            this.handleFileSelect(Array.from(e.dataTransfer.files));
        }
    });

    // 合并策略按钮
    document.querySelectorAll('.strategy-buttons button').forEach(btn => {
        btn.addEventListener('click', () => {
            this.mergeStrategy = btn.dataset.strategy;
            this.startImport();
        });
    });
};

UploadModule.handleFileSelect = function(files) {
    const validExtensions = ['.pdf', '.md', '.txt'];

    // 过滤有效文件
    const validFiles = files.filter(file => {
        const ext = '.' + file.name.split('.').pop().toLowerCase();
        if (!validExtensions.includes(ext)) {
            console.warn(`跳过无效文件: ${file.name}`);
            return false;
        }
        return true;
    });

    if (validFiles.length === 0) {
        showToast('请上传 PDF、Markdown 或文本文件', 'error');
        return;
    }

    // 添加到已选文件列表
    validFiles.forEach(file => {
        if (!this.selectedFiles.some(f => f.name === file.name)) {
            this.selectedFiles.push(file);
        }
    });

    this.updateFileListUI();
};

UploadModule.updateFileListUI = function() {
    const dropZone = document.getElementById('import-drop-zone');
    const fileList = document.getElementById('import-file-list');
    const footer = document.getElementById('import-modal-footer');
    const startBtn = document.getElementById('import-start-btn');

    if (dropZone) dropZone.style.display = 'none';
    if (fileList) {
        fileList.style.display = 'block';

        if (this.selectedFiles.length === 0) {
            fileList.innerHTML = '<p class="no-files">请选择文件</p>';
        } else {
            const fileListHtml = this.selectedFiles.map((file, index) => `
                <div class="file-item" data-index="${index}">
                    <span class="file-icon">${getFileIcon(file.name)}</span>
                    <span class="file-name">${file.name}</span>
                    <span class="file-size">${formatFileSize(file.size)}</span>
                    <button class="file-remove" onclick="UploadModule.removeFile(${index})">&times;</button>
                </div>
            `).join('');
            fileList.innerHTML = fileListHtml;
        }
    }

    if (footer) {
        footer.style.display = 'flex';
        footer.innerHTML = `
            <button class="btn btn-secondary" onclick="UploadModule.resetModal()">关闭</button>
            <button class="btn btn-outline" onclick="UploadModule.clearFiles()">清空</button>
            <button class="btn btn-primary" id="import-start-btn" onclick="UploadModule.startImport()">
                ${this.selectedFiles.length > 1 ? '批量导入' : '开始分析'}
            </button>
        `;
    }
};

UploadModule.removeFile = function(index) {
    this.selectedFiles.splice(index, 1);
    this.updateFileListUI();
};

UploadModule.clearFiles = function() {
    this.selectedFiles = [];
    this.updateFileListUI();
};

UploadModule.startImport = function() {
    if (this.selectedFiles.length === 0) {
        showToast('请先选择文件', 'error');
        return;
    }

    this.isImporting = true;
    this.currentFileIndex = 0;
    this.totalFiles = this.selectedFiles.length;

    const progress = document.getElementById('import-progress');
    const footer = document.getElementById('import-modal-footer');

    if (progress) {
        progress.style.display = 'block';
        progress.querySelector('.progress-filename').textContent =
            this.totalFiles > 1 ? `批量导入 (${this.totalFiles} 个文件)` : this.selectedFiles[0].name;
        progress.querySelector('.progress-status').textContent = '准备上传...';
        progress.querySelector('.progress-fill').style.width = '5%';
    }
    if (footer) footer.style.display = 'none';

    this.importNextFile();
};

UploadModule.importNextFile = function() {
    const self = this;
    const file = this.selectedFiles[this.currentFileIndex];

    if (!file) {
        this.finishImport();
        return;
    }

    const progress = document.getElementById('import-progress');
    if (progress) {
        const filename = progress.querySelector('.progress-filename');
        const status = progress.querySelector('.progress-status');
        if (filename) {
            filename.textContent = this.totalFiles > 1
                ? `(${this.currentFileIndex + 1}/${this.totalFiles}) ${file.name}`
                : file.name;
        }
        if (status) {
            if (this.totalFiles > 1) {
                status.textContent = `正在导入 ${this.currentFileIndex + 1}/${this.totalFiles}...`;
            } else {
                status.textContent = '上传中...';
            }
        }
        const fill = progress.querySelector('.progress-fill');
        if (fill) fill.style.width = '10%';
    }

    const formData = new FormData();
    formData.append('files[]', file);  // 使用 files[] 与后端对应
    formData.append('merge_strategy', this.mergeStrategy);

    // 模拟进度
    this.simulateProgress();

    fetch('/api/terms/import', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(result => {
        if (result.code !== 0) {
            throw new Error(result.message);
        }

        // 单个文件完成，继续下一个
        self.currentFileIndex++;

        if (self.currentFileIndex < self.totalFiles) {
            // 继续导入下一个文件
            self.importNextFile();
        } else {
            // 所有文件完成
            self.finishImport();
        }
    })
    .catch(error => {
        showToast('导入失败: ' + error.message, 'error');
        self.isImporting = false;
        self.resetModal();
    });
};

UploadModule.finishImport = function() {
    // 清除进度模拟
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
        this.progressInterval = null;
    }

    const progress = document.getElementById('import-progress');
    const result = document.getElementById('import-result');
    const footer = document.getElementById('import-modal-footer');

    if (progress) progress.style.display = 'none';
    if (result) {
        result.style.display = 'block';
        result.querySelector('h3').textContent = this.totalFiles > 1 ? '批量导入完成' : '导入完成';

        // 汇总结果
        result.querySelector('#result-stats').innerHTML = `
            <div class="stat-item">
                <div class="stat-value">${this.totalFiles}</div>
                <div class="stat-label">处理文件</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${this.totalFiles > 1 ? '多个' : (this.selectedFiles[0]?.name || '-')}</div>
                <div class="stat-label">文件名</div>
            </div>
        `;
    }
    if (footer) {
        footer.style.display = 'flex';
        footer.innerHTML = `
            <button class="btn btn-secondary" onclick="UploadModule.resetModal(); UploadModule.init()">关闭</button>
            <button class="btn btn-primary" onclick="UploadModule.resetModal(); UploadModule.init()">继续导入</button>
        `;
    }

    this.isImporting = false;
    this.selectedFiles = [];
    loadTerms();
};

UploadModule.simulateProgress = function() {
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
    }

    let progress = 10;
    this.progressInterval = setInterval(() => {
        progress += Math.random() * 8;
        if (progress >= 90) {
            clearInterval(this.progressInterval);
            this.progressInterval = null;
            progress = 90;
        }
        const progressFill = document.getElementById('import-progress-fill');
        if (progressFill) progressFill.style.width = progress + '%';

        const status = document.querySelector('.progress-status');
        if (status) {
            if (progress < 40) {
                status.textContent = 'PDF 解析中...';
            } else if (progress < 80) {
                status.textContent = 'LLM 分析中...';
            } else {
                status.textContent = '入库中...';
            }
        }
    }, 500);
};

UploadModule.resetModal = function() {
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
        this.progressInterval = null;
    }

    const dropZone = document.getElementById('import-drop-zone');
    const fileList = document.getElementById('import-file-list');
    const progress = document.getElementById('import-progress');
    const result = document.getElementById('import-result');
    const footer = document.getElementById('import-modal-footer');
    const startBtn = document.getElementById('import-start-btn');
    const fileInput = document.getElementById('import-file-input');

    if (dropZone) {
        dropZone.style.display = 'block';
        dropZone.classList.remove('drag-over');
    }
    if (fileList) {
        fileList.style.display = 'none';
        fileList.innerHTML = '';
    }
    if (progress) progress.style.display = 'none';
    if (result) result.style.display = 'none';
    if (startBtn) startBtn.style.display = 'none';
    if (fileInput) fileInput.value = '';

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

    this.selectedFiles = [];
    this.currentFileIndex = 0;
    this.totalFiles = 0;
};

// 辅助函数
function getFileIcon(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    if (ext === 'pdf') return '📄';
    if (ext === 'md') return '📝';
    return '📃';
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}