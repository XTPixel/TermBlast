/**
 * TermBlast - 主应用逻辑
 * 路由分发、初始化、通用工具函数
 */

// 全局状态
const AppState = {
    currentView: 'list',
    terms: [],
    currentTerm: null,
    filters: {
        tag: '',
        source: '',
        search: ''
    },
    pagination: {
        page: 1,
        page_size: 50,
        total: 0
    }
};

// API 基础路径
const API_BASE = '/api';

// ============================================
// 路由
// ============================================

function initRouter() {
    console.log('initRouter called');
    window.addEventListener('hashchange', handleRouteChange);
    handleRouteChange();
}

function handleRouteChange() {
    console.log('handleRouteChange called, hash:', window.location.hash);
    const hash = window.location.hash || '#/list';
    const route = hash.slice(1); // 去掉 #

    // 更新导航激活状态
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.remove('active');
        if (item.getAttribute('data-view') === getViewFromRoute(route)) {
            item.classList.add('active');
        }
    });

    // 根据路由加载视图
    switch (getViewFromRoute(route)) {
        case 'list':
            loadTermsView();
            break;
        case 'history':
            loadHistoryView();
            break;
        case 'links':
            loadLinksView();
            break;
        case 'graph':
            loadGraphView();
            break;
        case 'export':
            loadExportView();
            break;
        case 'settings':
            loadSettingsView();
            break;
        default:
            loadTermsView();
    }
}

function getViewFromRoute(route) {
    const parts = route.split('/');
    return parts[1] || 'list';
}

// ============================================
// API 请求
// ============================================

async function apiRequest(endpoint, options = {}) {
    const url = API_BASE + endpoint;
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json'
        }
    };

    try {
        const response = await fetch(url, { ...defaultOptions, ...options });
        const data = await response.json();

        if (data.code !== 0 && response.ok) {
            throw new Error(data.message || '请求失败');
        }

        return data;
    } catch (error) {
        console.error('API 请求失败:', error);
        throw error;
    }
}

// ============================================
// Toast 通知
// ============================================

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    const closeBtn = type === 'error'
        ? `<button class="toast-close" onclick="this.parentElement.remove()">×</button>`
        : '';

    toast.innerHTML = `
        <span class="toast-icon">${type === 'success' ? '✓' : type === 'error' ? '✗' : 'ℹ'}</span>
        <span class="toast-message">${message}</span>
        ${closeBtn}
    `;
    container.appendChild(toast);

    // 错误消息不自动消失，成功/信息消息3秒后消失
    if (type !== 'error') {
        setTimeout(() => {
            toast.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }
}

// ============================================
// 加载状态
// ============================================

function showLoading(text = '加载中...') {
    const overlay = document.getElementById('loading-overlay');
    overlay.querySelector('.loading-text').textContent = text;
    overlay.style.display = 'flex';
}

function hideLoading() {
    document.getElementById('loading-overlay').style.display = 'none';
}

// ============================================
// 弹窗管理
// ============================================

function showModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function hideModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

// ============================================
// 视图加载
// ============================================

async function loadTermsView() {
    AppState.currentView = 'list';
    const mainContent = document.getElementById('main-content');

    // 加载词汇库视图HTML
    mainContent.innerHTML = `
        <div class="view-content">
            <div class="terms-container">
                <div class="terms-toolbar">
                    <div class="search-box">
                        <span>🔍</span>
                        <input type="text" id="search-input" placeholder="搜索术语..." value="${AppState.filters.search}">
                    </div>
                    <div class="filter-group">
                        <select class="filter-select" id="tag-filter">
                            <option value="">全部标签</option>
                        </select>
                        <select class="filter-select" id="source-filter">
                            <option value="">全部来源</option>
                        </select>
                    </div>
                </div>
                <div class="terms-grid" id="terms-grid">
                    <div class="empty-state">
                        <div class="empty-icon">📚</div>
                        <div class="empty-title">暂无术语</div>
                        <div class="empty-description">导入论文开始构建你的术语库</div>
                        <button class="btn btn-primary" id="empty-import-btn">+ 导入论文</button>
                    </div>
                </div>
                <div class="pagination" id="pagination"></div>
            </div>
        </div>
    `;

    // 绑定事件
    document.getElementById('empty-import-btn')?.addEventListener('click', () => { showModal('import-modal'); UploadModule.init(); });
    document.getElementById('search-input')?.addEventListener('input', debounce(handleSearch, 300));
    document.getElementById('tag-filter')?.addEventListener('change', handleFilterChange);
    document.getElementById('source-filter')?.addEventListener('change', handleFilterChange);

    // 加载术语数据
    await loadTerms();
    await loadFilterOptions();
}

async function loadHistoryView() {
    AppState.currentView = 'history';
    const mainContent = document.getElementById('main-content');

    mainContent.innerHTML = `
        <div class="view-content">
            <div class="history-container">
                <h2>历史记录</h2>
                <div class="history-list" id="history-list">
                    <div class="empty-state">
                        <div class="empty-icon">📜</div>
                        <div class="empty-title">暂无历史记录</div>
                        <div class="empty-description">导入论文或删除术语后会生成历史记录</div>
                    </div>
                </div>
            </div>
        </div>
    `;

    await HistoryModule.load();
}

async function loadLinksView() {
    AppState.currentView = 'links';
    const mainContent = document.getElementById('main-content');

    mainContent.innerHTML = `
        <div class="view-content">
            <div class="links-container">
                <h2>词汇关联</h2>
                <div id="links-list">
                    <div class="loading">加载中...</div>
                </div>
            </div>
        </div>
    `;

    try {
        const result = await apiRequest('/links');
        const links = result.data || [];

        const linksList = document.getElementById('links-list');

        if (links.length === 0) {
            linksList.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🔀</div>
                    <div class="empty-title">暂无关联</div>
                    <div class="empty-description">在术语详情中可以建立词汇之间的关联</div>
                </div>
            `;
            return;
        }

        linksList.innerHTML = `
            <table class="links-table">
                <thead>
                    <tr>
                        <th>术语 A</th>
                        <th>术语 B</th>
                        <th>关联类型</th>
                        <th>权重</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody id="links-tbody">
                </tbody>
            </table>
        `;

        const tbody = document.getElementById('links-tbody');
        links.forEach(link => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>
                    <span class="term-link-name" data-id="${link.term_a_id}">${escapeHtml(link.term_a_title)}</span>
                    ${link.term_a_title_zh ? `<span class="term-link-zh">${escapeHtml(link.term_a_title_zh)}</span>` : ''}
                </td>
                <td>
                    <span class="term-link-name" data-id="${link.term_b_id}">${escapeHtml(link.term_b_title)}</span>
                    ${link.term_b_title_zh ? `<span class="term-link-zh">${escapeHtml(link.term_b_title_zh)}</span>` : ''}
                </td>
                <td>${escapeHtml(link.link_type)}</td>
                <td>${link.weight}</td>
                <td>
                    <button class="btn btn-outline btn-small" onclick="deleteLink('${link.term_a_id}', '${link.term_b_id}')">删除</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        // 点击术语名称跳转
        document.querySelectorAll('.term-link-name').forEach(el => {
            el.style.cursor = 'pointer';
            el.addEventListener('click', () => {
                const id = el.dataset.id;
                if (id && typeof TermDetailModule !== 'undefined') {
                    TermDetailModule.show(id);
                }
            });
        });

    } catch (error) {
        console.error('加载关联失败:', error);
        document.getElementById('links-list').innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🔀</div>
                <div class="empty-title">加载失败</div>
                <div class="empty-description">${escapeHtml(error.message)}</div>
            </div>
        `;
    }
}

async function deleteLink(termAId, termBId) {
    if (!confirm('确定要删除这个关联吗？')) return;

    try {
        const result = await apiRequest(`/terms/${termAId}/link/${termBId}`, {
            method: 'DELETE'
        });

        if (result.code !== 0) {
            throw new Error(result.message);
        }

        showToast('已删除关联', 'success');
        loadLinksView();  // 刷新列表

    } catch (error) {
        showToast('删除失败: ' + error.message, 'error');
    }
}

async function loadGraphView() {
    AppState.currentView = 'graph';
    const mainContent = document.getElementById('main-content');

    // 使用 DOM API 创建 SVG 元素，确保命名空间正确
    const graphContainer = document.createElement('div');
    graphContainer.className = 'view-content';
    graphContainer.innerHTML = `
        <div class="graph-controls">
            <button class="btn btn-primary" id="btn-global-graph">全局视图</button>
            <div class="ego-graph-selector" id="ego-graph-selector">
                <div class="ego-graph-input-wrapper">
                    <input type="text" id="ego-graph-search" placeholder="搜索术语查看 Ego Graph..." autocomplete="off">
                    <button class="btn btn-secondary" id="btn-ego-graph">
                        <span class="btn-icon">🔍</span>
                    </button>
                </div>
                <div class="ego-graph-dropdown" id="ego-graph-dropdown" style="display: none;">
                    <div class="ego-graph-list" id="ego-graph-list"></div>
                </div>
            </div>
            <select class="filter-select" id="graph-tag-filter">
                <option value="">全部标签</option>
            </select>
        </div>
        <div class="graph-container" id="graph-container">
        </div>
    `;
    mainContent.innerHTML = '';
    mainContent.appendChild(graphContainer);

    // 创建 SVG 元素
    const svgEl = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svgEl.setAttribute('class', 'graph-svg');
    svgEl.setAttribute('id', 'graph-svg');
    document.getElementById('graph-container').appendChild(svgEl);

    // 初始化 Ego Graph 选择器
    initEgoGraphSelector();

    // 等待 DOM 渲染和动画完成后再初始化图谱
    await new Promise(resolve => requestAnimationFrame(resolve));
    await new Promise(resolve => setTimeout(resolve, 100));
    await GraphModule.init();
    await loadGraphFilterOptions();
}

// 初始化 Ego Graph 选择器
async function initEgoGraphSelector() {
    const searchInput = document.getElementById('ego-graph-search');
    const dropdown = document.getElementById('ego-graph-dropdown');
    const list = document.getElementById('ego-graph-list');

    if (!searchInput || !dropdown || !list) return;

    let allTerms = [];

    // 加载术语列表
    async function loadTerms() {
        try {
            const result = await apiRequest('/terms?page_size=1000');
            allTerms = result.data?.items || [];
            renderList(allTerms);
        } catch (error) {
            console.error('加载术语失败:', error);
        }
    }

    // 渲染列表
    function renderList(terms) {
        if (terms.length === 0) {
            list.innerHTML = '<div class="ego-graph-empty">未找到术语</div>';
            return;
        }

        list.innerHTML = terms.slice(0, 50).map(term => `
            <div class="ego-graph-item" data-id="${term.id}">
                <div class="ego-graph-term-name">${escapeHtml(term.title_en || '')}</div>
                ${term.title_zh ? `<div class="ego-graph-term-zh">${escapeHtml(term.title_zh)}</div>` : ''}
            </div>
        `).join('');

        // 绑定点击事件
        list.querySelectorAll('.ego-graph-item').forEach(item => {
            item.addEventListener('click', () => {
                const termId = item.dataset.id;
                const termName = item.querySelector('.ego-graph-term-name').textContent;
                dropdown.style.display = 'none';
                searchInput.value = termName;
                GraphModule.loadEgoGraph(termId);
            });
        });
    }

    // 搜索过滤
    searchInput.addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase().trim();
        if (!query) {
            renderList(allTerms);
            return;
        }
        const filtered = allTerms.filter(term =>
            (term.title_en && term.title_en.toLowerCase().includes(query)) ||
            (term.title_zh && term.title_zh.toLowerCase().includes(query))
        );
        renderList(filtered);
    });

    // 点击其他地方关闭下拉
    document.addEventListener('click', (e) => {
        if (!e.target.closest('#ego-graph-selector')) {
            dropdown.style.display = 'none';
        }
    });

    // 切换下拉显示
    searchInput.addEventListener('focus', () => {
        dropdown.style.display = 'block';
        renderList(allTerms);
    });

    searchInput.addEventListener('click', (e) => {
        e.stopPropagation();
        dropdown.style.display = 'block';
        renderList(allTerms);
    });

    // 加载数据
    loadTerms();
}

async function loadExportView() {
    AppState.currentView = 'export';
    const mainContent = document.getElementById('main-content');

    mainContent.innerHTML = `
        <div class="view-content">
            <div class="export-container">
                <div class="export-section">
                    <h3>选择导出格式</h3>
                    <div class="export-options">
                        <label class="export-option selected" data-format="json">
                            <input type="radio" name="export-format" value="json" checked>
                            <div class="export-radio">
                                <div class="export-radio-outer">
                                    <div class="export-radio-inner"></div>
                                </div>
                            </div>
                            <div class="export-icon">📋</div>
                            <div class="export-info">
                                <h4>JSON <span class="export-badge">推荐</span></h4>
                                <p>完整数据结构，包含所有元数据</p>
                            </div>
                        </label>
                        <label class="export-option" data-format="csv">
                            <input type="radio" name="export-format" value="csv">
                            <div class="export-radio">
                                <div class="export-radio-outer">
                                    <div class="export-radio-inner"></div>
                                </div>
                            </div>
                            <div class="export-icon">📊</div>
                            <div class="export-info">
                                <h4>CSV</h4>
                                <p>表格格式，兼容 Excel</p>
                            </div>
                        </label>
                        <label class="export-option" data-format="markdown">
                            <input type="radio" name="export-format" value="markdown">
                            <div class="export-radio">
                                <div class="export-radio-outer">
                                    <div class="export-radio-inner"></div>
                                </div>
                            </div>
                            <div class="export-icon">📝</div>
                            <div class="export-info">
                                <h4>Markdown</h4>
                                <p>Obsidian 兼容格式</p>
                            </div>
                        </label>
                    </div>
                </div>
                <div class="export-section">
                    <h3>筛选选项</h3>
                    <div class="filter-group">
                        <select class="filter-select" id="export-tag-filter">
                            <option value="">全部标签</option>
                        </select>
                    </div>
                </div>
                <button class="btn btn-primary" id="export-btn">导出</button>
            </div>
        </div>
    `;

    // 绑定导出选项事件
    document.querySelectorAll('.export-option').forEach(opt => {
        opt.addEventListener('click', () => {
            document.querySelectorAll('.export-option').forEach(o => o.classList.remove('selected'));
            opt.classList.add('selected');
            const radio = opt.querySelector('input[type="radio"]');
            if (radio) radio.checked = true;
        });
    });

    document.getElementById('export-btn').addEventListener('click', handleExport);
    await loadExportFilterOptions();
}

async function loadSettingsView() {
    AppState.currentView = 'settings';
    const mainContent = document.getElementById('main-content');

    mainContent.innerHTML = `
        <div class="view-content">
            <div class="settings-container">
                <div class="settings-section">
                    <h3>LLM 提供商配置</h3>
                    <div id="llm-config-list">
                        <div class="empty-state">
                            <div class="empty-icon">⚙️</div>
                            <div class="empty-title">暂无配置</div>
                            <div class="empty-description">添加 LLM 提供商以开始使用论文分析功能</div>
                        </div>
                    </div>
                    <button class="btn btn-primary" id="add-llm-btn" style="margin-top: 16px;">+ 添加 LLM 配置</button>
                </div>
            </div>
        </div>
    `;

    await SettingsModule.load();
}

// ============================================
// 术语操作
// ============================================

async function loadTerms() {
    try {
        showLoading();
        const params = new URLSearchParams({
            page: AppState.pagination.page,
            page_size: AppState.pagination.page_size
        });

        if (AppState.filters.tag) params.set('tag', AppState.filters.tag);
        if (AppState.filters.source) params.set('source', AppState.filters.source);

        const result = await apiRequest(`/terms?${params}`);
        AppState.terms = result.data.items || [];
        AppState.pagination.total = result.data.total || 0;

        renderTerms();
        renderPagination();
    } catch (error) {
        showToast('加载术语失败: ' + error.message, 'error');
    } finally {
        hideLoading();
    }
}

function renderTerms() {
    const grid = document.getElementById('terms-grid');
    if (!grid) return;

    if (AppState.terms.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📚</div>
                <div class="empty-title">暂无术语</div>
                <div class="empty-description">导入论文开始构建你的术语库</div>
                <button class="btn btn-primary" onclick="showModal('import-modal'); UploadModule.init()">+ 导入论文</button>
            </div>
        `;
        return;
    }

    grid.innerHTML = AppState.terms.map(term => `
        <div class="term-card" data-id="${term.id}">
            <div class="term-card-header">
                <div>
                    <div class="term-title-en">${escapeHtml(term.title_en || '')}</div>
                    ${term.title_zh ? `<div class="term-title-zh">${escapeHtml(term.title_zh)}</div>` : ''}
                </div>
            </div>
            <div class="term-tags">
                ${(term.tags || []).slice(0, 3).map(tag => `<span class="term-tag">${escapeHtml(tag)}</span>`).join('')}
            </div>
            ${term.source_paper ? `<div class="term-source">来源: ${escapeHtml(term.source_paper)}</div>` : ''}
        </div>
    `).join('');

    // 绑定点击事件
    grid.querySelectorAll('.term-card').forEach(card => {
        card.addEventListener('click', () => {
            const termId = card.dataset.id;
            TermDetailModule.show(termId);
        });
        card.addEventListener('dblclick', () => {
            const termId = card.dataset.id;
            TermDetailModule.edit(termId);
        });
    });
}

function renderPagination() {
    const pagination = document.getElementById('pagination');
    if (!pagination) return;

    const { page, page_size, total } = AppState.pagination;
    const totalPages = Math.ceil(total / page_size);

    if (totalPages <= 1) {
        pagination.innerHTML = '';
        return;
    }

    let html = `
        <button class="pagination-btn" ${page === 1 ? 'disabled' : ''} data-page="${page - 1}">上一页</button>
        <span class="pagination-info">第 ${page} / ${totalPages} 页</span>
        <button class="pagination-btn" ${page === totalPages ? 'disabled' : ''} data-page="${page + 1}">下一页</button>
    `;

    pagination.innerHTML = html;

    pagination.querySelectorAll('.pagination-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const newPage = parseInt(btn.dataset.page);
            if (newPage > 0 && newPage <= totalPages) {
                AppState.pagination.page = newPage;
                loadTerms();
            }
        });
    });
}

// ============================================
// 筛选和搜索
// ============================================

async function loadFilterOptions() {
    try {
        const result = await apiRequest('/terms?page_size=1000');
        const terms = result.data.items || [];

        // 收集所有标签
        const tags = new Set();
        const sources = new Set();

        terms.forEach(term => {
            (term.tags || []).forEach(tag => tags.add(tag));
            if (term.source_paper) sources.add(term.source_paper);
        });

        // 更新标签筛选器
        const tagFilter = document.getElementById('tag-filter');
        if (tagFilter) {
            tagFilter.innerHTML = '<option value="">全部标签</option>' +
                [...tags].sort().map(tag => `<option value="${escapeHtml(tag)}" ${AppState.filters.tag === tag ? 'selected' : ''}>${escapeHtml(tag)}</option>`).join('');
        }

        // 更新来源筛选器
        const sourceFilter = document.getElementById('source-filter');
        if (sourceFilter) {
            sourceFilter.innerHTML = '<option value="">全部来源</option>' +
                [...sources].sort().map(src => `<option value="${escapeHtml(src)}" ${AppState.filters.source === src ? 'selected' : ''}>${escapeHtml(src)}</option>`).join('');
        }
    } catch (error) {
        console.error('加载筛选选项失败:', error);
    }
}

function handleSearch(e) {
    AppState.filters.search = e.target.value;
    AppState.pagination.page = 1;
    searchTerms(AppState.filters.search);
}

async function searchTerms(query) {
    if (!query.trim()) {
        await loadTerms();
        return;
    }

    try {
        showLoading();
        const result = await apiRequest(`/terms/search?q=${encodeURIComponent(query)}&limit=50`);
        AppState.terms = result.data || [];
        AppState.pagination.total = AppState.terms.length;
        renderTerms();
        renderPagination();
    } catch (error) {
        showToast('搜索失败: ' + error.message, 'error');
    } finally {
        hideLoading();
    }
}

function handleFilterChange(e) {
    const { id, value } = e.target;
    if (id === 'tag-filter') {
        AppState.filters.tag = value;
    } else if (id === 'source-filter') {
        AppState.filters.source = value;
    }
    AppState.pagination.page = 1;
    loadTerms();
}

// ============================================
// 导出功能
// ============================================

async function handleExport() {
    const selectedOption = document.querySelector('.export-option.selected');
    const format = selectedOption?.dataset.format;

    if (!format) {
        showToast('请选择导出格式', 'error');
        return;
    }

    const tag = document.getElementById('export-tag-filter')?.value;

    try {
        showLoading('导出中...');
        const params = new URLSearchParams();
        if (tag) params.set('tag', tag);

        const url = API_BASE + `/export/${format}?${params}`;

        const response = await fetch(url);
        if (!response.ok) {
            throw new Error('导出请求失败');
        }

        const blob = await response.blob();
        const contentDisp = response.headers.get('Content-Disposition');
        const filenameMatch = contentDisp?.match(/filename=(.+)/);
        const filename = filenameMatch ? filenameMatch[1] : `termblast-export.${format}`;

        // 创建下载链接
        const downloadUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(downloadUrl);

        showToast('导出成功', 'success');
    } catch (error) {
        showToast('导出失败: ' + error.message, 'error');
    } finally {
        hideLoading();
    }
}

async function loadExportFilterOptions() {
    try {
        const result = await apiRequest('/terms?page_size=1000');
        const terms = result.data.items || [];

        const tags = new Set();
        const sources = new Set();

        terms.forEach(term => {
            (term.tags || []).forEach(tag => tags.add(tag));
            if (term.source_paper) sources.add(term.source_paper);
        });

        const tagFilter = document.getElementById('export-tag-filter');
        const sourceFilter = document.getElementById('export-source-filter');

        if (tagFilter) {
            tagFilter.innerHTML = '<option value="">全部标签</option>' +
                [...tags].sort().map(tag => `<option value="${escapeHtml(tag)}">${escapeHtml(tag)}</option>`).join('');
        }

        if (sourceFilter) {
            sourceFilter.innerHTML = '<option value="">全部来源</option>' +
                [...sources].sort().map(src => `<option value="${escapeHtml(src)}">${escapeHtml(src)}</option>`).join('');
        }
    } catch (error) {
        console.error('加载导出筛选选项失败:', error);
    }
}

async function loadGraphFilterOptions() {
    try {
        const result = await apiRequest('/terms?page_size=1000');
        const terms = result.data.items || [];

        const tags = new Set();
        terms.forEach(term => {
            (term.tags || []).forEach(tag => tags.add(tag));
        });

        const tagFilter = document.getElementById('graph-tag-filter');
        if (tagFilter) {
            tagFilter.innerHTML = '<option value="">全部标签</option>' +
                [...tags].sort().map(tag => `<option value="${escapeHtml(tag)}">${escapeHtml(tag)}</option>`).join('');
        }
    } catch (error) {
        console.error('加载图谱筛选选项失败:', error);
    }
}

// ============================================
// 工具函数
// ============================================

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// ============================================
// 初始化
// ============================================

document.addEventListener('DOMContentLoaded', () => {
    // 初始化路由
    initRouter();

    // 绑定全局事件
    document.getElementById('btn-import')?.addEventListener('click', () => { showModal('import-modal'); UploadModule.init(); });

    // 弹窗关闭事件
    document.querySelectorAll('.modal-close, .modal-overlay').forEach(el => {
        el.addEventListener('click', (e) => {
            // 如果导入正在进行，不允许关闭
            if (window.UploadModule && window.UploadModule.isImporting) {
                return;
            }
            const modal = el.closest('.modal');
            if (modal) hideModal(modal.id);
        });
    });

    // 编辑弹窗取消按钮
    document.getElementById('edit-cancel-btn')?.addEventListener('click', () => hideModal('term-edit-modal'));

    // 导入弹窗关闭
    document.getElementById('import-modal-close')?.addEventListener('click', () => hideModal('import-modal'));

    // 术语详情弹窗关闭
    document.getElementById('detail-modal-close')?.addEventListener('click', () => hideModal('term-detail-modal'));

    // 初始化上传模块
    UploadModule.init();

    console.log('TermBlast 已初始化');
});