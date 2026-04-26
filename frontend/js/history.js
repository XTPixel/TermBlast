/**
 * TermBlast - 历史记录模块
 */

const HistoryModule = {
    async load() {
        try {
            showLoading();
            const result = await apiRequest('/history');

            const list = document.getElementById('history-list');
            if (!list) return;

            if (result.data && result.data.length > 0) {
                list.innerHTML = result.data.map(item => `
                    <div class="history-item" data-id="${item.id}">
                        <div class="history-header">
                            <span class="history-type ${item.action_type.toLowerCase()}">${item.action_type}</span>
                            <span class="history-time">${formatTime(item.created_at)}</span>
                        </div>
                        <div class="history-description">${escapeHtml(item.description || '')}</div>
                    </div>
                `).join('');

                // 绑定点击事件
                list.querySelectorAll('.history-item').forEach(item => {
                    item.addEventListener('click', () => {
                        this.showDetail(item.dataset.id);
                    });
                });
            } else {
                list.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">📜</div>
                        <div class="empty-title">暂无历史记录</div>
                        <div class="empty-description">导入论文或删除术语后会生成历史记录</div>
                    </div>
                `;
            }
        } catch (error) {
            showToast('加载历史记录失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    async showDetail(historyId) {
        try {
            const result = await apiRequest(`/history/${historyId}`);
            if (result.code !== 0) {
                throw new Error(result.message);
            }

            const data = result.data;
            const snapshot = data.snapshot || {};

            // 创建详情弹窗
            const modal = document.createElement('div');
            modal.className = 'modal active';
            modal.id = 'history-detail-modal';
            modal.innerHTML = `
                <div class="modal-overlay"></div>
                <div class="modal-content modal-large">
                    <div class="modal-header">
                        <h2 class="modal-title">历史详情</h2>
                        <button class="modal-close" onclick="this.closest('.modal').remove()">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="history-detail-info">
                            <div class="detail-row">
                                <span class="detail-label">操作类型</span>
                                <span class="history-type ${data.action_type.toLowerCase()}">${data.action_type}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">描述</span>
                                <span class="detail-value">${escapeHtml(data.description || '')}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">时间</span>
                                <span class="detail-value">${formatTime(data.created_at)}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">回滚状态</span>
                                <span class="detail-value">${data.is_rollback ? '已回滚' : '正常'}</span>
                            </div>
                        </div>
                        ${snapshot.terms && snapshot.terms.length > 0 ? `
                        <div class="history-snapshot">
                            <h3 style="margin: 16px 0 12px; font-size: 14px; color: #666;">快照数据（受影响术语）</h3>
                            <div class="snapshot-terms">
                                ${snapshot.terms.map(term => `
                                    <div class="snapshot-term-item">
                                        <div class="snapshot-term-header">
                                            <span class="snapshot-term-title">${escapeHtml(term.title_en || '')}</span>
                                            ${term.title_zh ? `<span class="snapshot-term-zh">${escapeHtml(term.title_zh)}</span>` : ''}
                                        </div>
                                        ${term.definition ? `<p class="snapshot-term-def">${escapeHtml(term.definition)}</p>` : ''}
                                        ${term.source_paper ? `<p class="snapshot-term-source">来源: ${escapeHtml(term.source_paper)}</p>` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                        ` : ''}
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">关闭</button>
                        <button class="btn btn-danger" onclick="HistoryModule.rollback('${historyId}'); this.closest('.modal').remove();">回滚到此版本</button>
                    </div>
                </div>
            `;

            document.body.appendChild(modal);
            modal.querySelector('.modal-overlay')?.addEventListener('click', () => modal.remove());

        } catch (error) {
            showToast('加载详情失败: ' + error.message, 'error');
        }
    },

    async rollback(historyId) {
        if (!confirm('确定要回滚到此时间点吗？当前数据将被替换。')) {
            return;
        }

        try {
            showLoading('回滚中...');
            const result = await apiRequest(`/history/rollback/${historyId}`, {
                method: 'POST'
            });

            if (result.code === 0) {
                showToast('回滚成功', 'success');
                this.load();
                loadTerms();
            } else {
                throw new Error(result.message);
            }
        } catch (error) {
            showToast('回滚失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }
};

function formatTime(isoString) {
    if (!isoString) return '';
    const date = new Date(isoString);
    return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}