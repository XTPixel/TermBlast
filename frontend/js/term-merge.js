/**
 * TermBlast - 术语合并模块
 */

const TermMergeModule = {
    conflicts: [],

    async checkDuplicates(termData) {
        try {
            const result = await apiRequest('/terms/duplicates', {
                method: 'POST',
                body: JSON.stringify(termData)
            });

            if (result.data && result.data.length > 0) {
                this.conflicts = result.data;
                this.showMergeDialog(result.data);
                return true;
            }

            return false;
        } catch (error) {
            console.error('检查重复失败:', error);
            return false;
        }
    },

    showMergeDialog(conflicts) {
        const mergeStrategy = document.getElementById('merge-strategy');
        const footer = document.getElementById('import-modal-footer');

        if (!mergeStrategy || !footer) return;

        const conflict = conflicts[0];

        mergeStrategy.innerHTML = `
            <p>发现疑似重复术语：</p>
            <div style="background: #f5f5f5; padding: 12px; border-radius: 4px; margin-bottom: 12px;">
                <div style="font-weight: 600;">现有术语: ${escapeHtml(conflict.existing_term || '')}</div>
                <div style="font-size: 12px; color: #666; margin-top: 4px;">来源: ${escapeHtml(conflict.existing_source || '')}</div>
            </div>
            <div style="background: #e8f4fd; padding: 12px; border-radius: 4px; margin-bottom: 12px;">
                <div style="font-weight: 600;">新术语: ${escapeHtml(conflict.new_term || '')}</div>
                <div style="font-size: 12px; color: #666; margin-top: 4px;">匹配类型: ${conflict.match_type || 'partial'}</div>
            </div>
            <p style="margin-bottom: 12px;">请选择合并策略：</p>
            <div class="strategy-buttons">
                <button class="strategy-btn" data-strategy="append">
                    <h4>追加模式</h4>
                    <p>新例句追加到现有术语，不覆盖定义</p>
                </button>
                <button class="strategy-btn" data-strategy="override">
                    <h4>覆盖模式</h4>
                    <p>用新定义覆盖旧定义（适合权威论文）</p>
                </button>
                <button class="strategy-btn" data-strategy="new_variant">
                    <h4>新建变体</h4>
                    <p>保留两个版本，作为视角变体</p>
                </button>
                <button class="strategy-btn" data-strategy="skip">
                    <h4>跳过</h4>
                    <p>不导入此术语</p>
                </button>
            </div>
        `;

        mergeStrategy.style.display = 'block';
        footer.style.display = 'flex';

        // 绑定策略按钮事件
        mergeStrategy.querySelectorAll('.strategy-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const strategy = btn.dataset.strategy;
                this.applyMergeStrategy(strategy, conflict);
            });
        });
    },

    async applyMergeStrategy(strategy, conflict) {
        if (strategy === 'skip') {
            showToast('已跳过此术语');
            return;
        }

        try {
            const result = await apiRequest('/terms/merge', {
                method: 'POST',
                body: JSON.stringify({
                    existing_id: conflict.existing_term_id,
                    new_term: conflict.new_term_data,
                    strategy: strategy
                })
            });

            if (result.code === 0) {
                showToast('合并成功', 'success');
            } else {
                throw new Error(result.message);
            }
        } catch (error) {
            showToast('合并失败: ' + error.message, 'error');
        }
    }
};