/**
 * TermBlast - LLM 设置模块
 */

const SettingsModule = {
    configs: [],

    async load() {
        try {
            const result = await apiRequest('/settings/llm');

            const list = document.getElementById('llm-config-list');
            if (!list) return;

            if (result.data && result.data.length > 0) {
                this.configs = result.data;
                this.renderConfigs(result.data);
            }
        } catch (error) {
            console.error('加载 LLM 配置失败:', error);
        } finally {
            // 绑定添加按钮（无论成功失败都要绑定）
            const addBtn = document.getElementById('add-llm-btn');
            if (addBtn) {
                addBtn.addEventListener('click', () => this.showAddDialog());
            }
        }
    },

    renderConfigs(configs) {
        const list = document.getElementById('llm-config-list');

        list.innerHTML = configs.map(config => `
            <div class="llm-config-item" data-id="${config.id}">
                <div class="llm-config-info">
                    <div class="llm-config-name">
                        ${escapeHtml(config.name || '未命名')}
                        ${config.is_active ? '<span class="active-badge">使用中</span>' : ''}
                    </div>
                    <div class="llm-config-model">
                        ${escapeHtml(config.provider || '')} / ${escapeHtml(config.model || '')}
                    </div>
                </div>
                <div class="llm-config-actions">
                    <button class="btn btn-secondary btn-sm" onclick="SettingsModule.setActive('${config.id}')">设为默认</button>
                    <button class="btn btn-secondary btn-sm" onclick="SettingsModule.edit('${config.id}')">编辑</button>
                    <button class="btn btn-danger btn-sm" onclick="SettingsModule.delete('${config.id}')">删除</button>
                </div>
            </div>
        `).join('');
    },

    showAddDialog() {
        const modal = document.createElement('div');
        modal.className = 'modal active';
        modal.id = 'llm-add-modal';
        modal.innerHTML = `
            <div class="modal-overlay"></div>
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2 class="modal-title">添加 LLM 配置</h2>
                    <button class="modal-close" onclick="this.closest('.modal').remove()">×</button>
                </div>
                <div class="modal-body">
                    <form id="llm-add-form">
                        <div class="form-group">
                            <label class="form-label">配置名称 *</label>
                            <input type="text" class="form-input" name="name" placeholder="例如: DeepSeek API" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Provider *</label>
                            <select class="form-select" name="provider" required>
                                <option value="">选择提供商</option>
                                <option value="openai">OpenAI</option>
                                <option value="anthropic">Anthropic</option>
                                <option value="deepseek">DeepSeek</option>
                                <option value="minimax">MiniMax</option>
                                <option value="siliconflow">硅基流动</option>
                                <option value="groq">Groq</option>
                                <option value="qwen">通义千问</option>
                                <option value="zhipu">智谱 AI</option>
                                <option value="ollama">Ollama（本地）</option>
                                <option value="custom">自定义</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label class="form-label">API Key *</label>
                            <input type="password" class="form-input" name="api_key" placeholder="输入 API Key" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Base URL</label>
                            <input type="text" class="form-input" name="base_url" placeholder="留空则使用默认值">
                        </div>

                        <div class="form-group">
                            <label class="form-label">模型</label>
                            <input type="text" class="form-input" name="model" placeholder="例如: deepseek-chat">
                        </div>

                        <div class="form-group">
                            <label class="form-label">额外参数（JSON）</label>
                            <textarea class="form-textarea" name="extra_params" rows="2" placeholder='{"temperature": 0.7, "max_tokens": 2048}'></textarea>
                        </div>
                    </form>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">取消</button>
                    <button class="btn btn-primary" onclick="SettingsModule.save()">保存</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        // 点击遮罩关闭
        modal.querySelector('.modal-overlay')?.addEventListener('click', () => modal.remove());
    },

    async save() {
        const form = document.getElementById('llm-add-form');
        if (!form) return;

        const formData = new FormData(form);
        const data = {};

        formData.forEach((value, key) => {
            if (value.trim()) {
                data[key] = value;
            }
        });

        // 解析 extra_params
        if (data.extra_params) {
            try {
                data.extra_params = JSON.stringify(JSON.parse(data.extra_params));
            } catch {
                data.extra_params = '{}';
            }
        }

        try {
            showLoading();
            const result = await apiRequest('/settings/llm', {
                method: 'POST',
                body: JSON.stringify(data)
            });

            if (result.code === 0) {
                showToast('保存成功', 'success');
                document.getElementById('llm-add-modal')?.remove();
                await this.load();
            } else {
                throw new Error(result.message);
            }
        } catch (error) {
            showToast('保存失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    async setActive(id) {
        try {
            const result = await apiRequest(`/settings/llm/${id}/activate`, {
                method: 'POST'
            });

            if (result.code === 0) {
                showToast('已设为默认', 'success');
                await this.load();
            } else {
                throw new Error(result.message);
            }
        } catch (error) {
            showToast('设置失败: ' + error.message, 'error');
        }
    },

    async edit(id) {
        const config = this.configs.find(c => c.id === id);
        if (!config) return;

        // 显示编辑弹窗（类似添加弹窗，但填充现有数据）
        const modal = document.createElement('div');
        modal.className = 'modal active';
        modal.id = 'llm-edit-modal';
        modal.innerHTML = `
            <div class="modal-overlay"></div>
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2 class="modal-title">编辑 LLM 配置</h2>
                    <button class="modal-close" onclick="this.closest('.modal').remove()">×</button>
                </div>
                <div class="modal-body">
                    <form id="llm-edit-form">
                        <input type="hidden" name="id" value="${config.id}">
                        <div class="form-group">
                            <label class="form-label">配置名称 *</label>
                            <input type="text" class="form-input" name="name" value="${escapeHtml(config.name || '')}" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Provider *</label>
                            <select class="form-select" name="provider" required>
                                <option value="openai" ${config.provider === 'openai' ? 'selected' : ''}>OpenAI</option>
                                <option value="anthropic" ${config.provider === 'anthropic' ? 'selected' : ''}>Anthropic</option>
                                <option value="deepseek" ${config.provider === 'deepseek' ? 'selected' : ''}>DeepSeek</option>
                                <option value="minimax" ${config.provider === 'minimax' ? 'selected' : ''}>MiniMax</option>
                                <option value="siliconflow" ${config.provider === 'siliconflow' ? 'selected' : ''}>硅基流动</option>
                                <option value="groq" ${config.provider === 'groq' ? 'selected' : ''}>Groq</option>
                                <option value="qwen" ${config.provider === 'qwen' ? 'selected' : ''}>通义千问</option>
                                <option value="zhipu" ${config.provider === 'zhipu' ? 'selected' : ''}>智谱 AI</option>
                                <option value="ollama" ${config.provider === 'ollama' ? 'selected' : ''}>Ollama（本地）</option>
                                <option value="custom" ${config.provider === 'custom' ? 'selected' : ''}>自定义</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">API Key *</label>
                            <input type="password" class="form-input" name="api_key" value="${escapeHtml(config.api_key || '')}" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Base URL</label>
                            <input type="text" class="form-input" name="base_url" value="${escapeHtml(config.base_url || '')}">
                        </div>
                        <div class="form-group">
                            <label class="form-label">模型</label>
                            <input type="text" class="form-input" name="model" value="${escapeHtml(config.model || '')}">
                        </div>
                        <div class="form-group">
                            <label class="form-label">额外参数（JSON）</label>
                            <textarea class="form-textarea" name="extra_params" rows="2">${escapeHtml(config.extra_params || '{}')}</textarea>
                        </div>
                    </form>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">取消</button>
                    <button class="btn btn-primary" onclick="SettingsModule.update()">保存</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        modal.querySelector('.modal-overlay')?.addEventListener('click', () => modal.remove());
    },

    async update() {
        const form = document.getElementById('llm-edit-form');
        if (!form) return;

        const formData = new FormData(form);
        const data = {};

        formData.forEach((value, key) => {
            if (value.trim()) {
                data[key] = value;
            }
        });

        try {
            showLoading();
            const result = await apiRequest('/settings/llm', {
                method: 'POST',
                body: JSON.stringify(data)
            });

            if (result.code === 0) {
                showToast('更新成功', 'success');
                document.getElementById('llm-edit-modal')?.remove();
                await this.load();
            }
        } catch (error) {
            showToast('更新失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    async delete(id) {
        if (!confirm('确定要删除此配置吗？')) return;

        try {
            const result = await apiRequest(`/settings/llm/${id}`, {
                method: 'DELETE'
            });

            if (result.code === 0) {
                showToast('删除成功', 'success');
                await this.load();
            }
        } catch (error) {
            showToast('删除失败: ' + error.message, 'error');
        }
    }
};