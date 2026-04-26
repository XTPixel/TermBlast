/**
 * TermBlast - 术语详情模块
 */

const TermDetailModule = {
    currentTerm: null,

    async show(termId) {
        try {
            showLoading();
            const result = await apiRequest(`/terms/${termId}`);

            if (result.code !== 0) {
                throw new Error(result.message);
            }

            this.currentTerm = result.data;
            this.renderDetail(result.data);
            showModal('term-detail-modal');

        } catch (error) {
            showToast('加载术语详情失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    renderDetail(term) {
        const title = document.getElementById('detail-term-title');
        const body = document.getElementById('detail-modal-body');

        if (title) title.textContent = term.title_en || '术语详情';
        if (!body) return;

        const tags = (term.tags || []).map(t => `<span class="term-tag">${escapeHtml(t)}</span>`).join('');
        const examples = (term.examples || []).map(e => `<div class="example-item">${escapeHtml(e)}</div>`).join('');
        const collocations = (term.collocations || []).map(c => `<div class="collocation-item">${escapeHtml(c)}</div>`).join('');
        const synonyms = (term.synonyms || []).map(s => `<div class="synonym-item">${escapeHtml(s)}</div>`).join('');
        const views = term.views || [];

        // 计算关联术语（来自 term_links 表的关联）
        let linkedTermsHtml = '';
        if (term.linked_terms && term.linked_terms.length > 0) {
            linkedTermsHtml = `
                <div class="term-detail-section">
                    <h3>关联术语 <button class="btn btn-outline btn-tiny" onclick="TermDetailModule.addLink()">+ 添加</button></h3>
                    <div class="term-tags">
                        ${term.linked_terms.map(t => `<span class="term-tag term-link-tag" style="cursor:pointer" data-id="${escapeHtml(t.id)}">[[${escapeHtml(t.title_en)}]]<span class="link-remove" data-id="${escapeHtml(t.id)}" onclick="event.stopPropagation(); TermDetailModule.removeLink('${escapeHtml(t.id)}')">×</span></span>`).join('')}
                    </div>
                </div>
            `;
        } else {
            linkedTermsHtml = `
                <div class="term-detail-section">
                    <h3>关联术语 <button class="btn btn-outline btn-tiny" onclick="TermDetailModule.addLink()">+ 添加</button></h3>
                    <p style="color: #999; font-size: 13px;">暂无关联术语</p>
                </div>
            `;
        }

        // 计算 LLM 识别的相关术语（来自 related_terms 字段）
        let relatedTermsHtml = '';
        if (term.related_terms && term.related_terms.length > 0) {
            relatedTermsHtml = `
                <div class="term-detail-section">
                    <h3>相关术语</h3>
                    <div class="term-tags">
                        ${term.related_terms.map(t => `<span class="term-tag" style="cursor:pointer" onclick="TermDetailModule.showByTitle('${escapeHtml(t)}')">[[${escapeHtml(t)}]]</span>`).join('')}
                    </div>
                </div>
            `;
        }

        body.innerHTML = `
            <div class="term-detail-view">
                <div class="term-detail-header">
                    <div class="term-detail-title">
                        <h2>${escapeHtml(term.title_en || '')}</h2>
                        ${term.title_zh ? `<span class="zh">${escapeHtml(term.title_zh)}</span>` : ''}
                    </div>
                    <div class="term-tags" style="margin-top: 12px;">
                        ${tags}
                    </div>
                    <div style="margin-top: 12px;">
                        <button class="btn btn-secondary btn-small" onclick="TermDetailModule.showGraph('${term.id}')">
                            查看知识图谱
                        </button>
                    </div>
                </div>

                ${term.definition ? `
                <div class="term-detail-section">
                    <h3>定义</h3>
                    <p>${escapeHtml(term.definition)}</p>
                </div>
                ` : ''}

                ${term.formula_latex ? `
                <div class="term-detail-section">
                    <h3>公式</h3>
                    <div class="formula-latex" style="background: #f5f5f5; padding: 12px; border-radius: 4px; font-family: monospace;">
                        ${escapeHtml(term.formula_latex)}
                    </div>
                </div>
                ` : ''}

                ${examples ? `
                <div class="term-detail-section">
                    <h3>例句</h3>
                    ${examples}
                </div>
                ` : ''}

                ${collocations ? `
                <div class="term-detail-section">
                    <h3>学术搭配</h3>
                    ${collocations}
                </div>
                ` : ''}

                ${synonyms ? `
                <div class="term-detail-section">
                    <h3>同义替换</h3>
                    ${synonyms}
                </div>
                ` : ''}

                ${linkedTermsHtml}

                ${relatedTermsHtml}

                ${term.source_paper ? `
                <div class="term-detail-section">
                    <h3>来源</h3>
                    <p>${escapeHtml(term.source_paper)}</p>
                </div>
                ` : ''}

                ${term.perspective ? `
                <div class="term-detail-section">
                    <h3>视角</h3>
                    <p>${escapeHtml(term.perspective)}</p>
                </div>
                ` : ''}

                ${views.length > 0 ? `
                <div class="term-detail-section">
                    <h3>视角变体 (${views.length})</h3>
                    <div class="views-list">
                        ${views.map((v, i) => `
                            <div class="view-item" style="margin-bottom: 12px; padding: 12px; background: #f9f9f9; border-radius: 4px;">
                                <div style="font-weight: 600; margin-bottom: 4px;">${escapeHtml(v.perspective || '视角 ' + (i+1))}</div>
                                ${v.definition ? `<p style="font-size: 13px; color: #666;">${escapeHtml(v.definition)}</p>` : ''}
                                ${v.source_paper ? `<p style="font-size: 12px; color: #999; margin-top: 4px;">来源: ${escapeHtml(v.source_paper)}</p>` : ''}
                            </div>
                        `).join('')}
                    </div>
                </div>
                ` : ''}
            </div>
        `;
    },

    async edit(termId) {
        hideModal('term-detail-modal');

        try {
            const result = await apiRequest(`/terms/${termId}`);
            if (result.code !== 0) {
                throw new Error(result.message);
            }

            this.currentTerm = result.data;
            this.renderEditForm(result.data);
            showModal('term-edit-modal');

        } catch (error) {
            showToast('加载术语失败: ' + error.message, 'error');
        }
    },

    renderEditForm(term) {
        const title = document.getElementById('edit-modal-title');
        const body = document.getElementById('edit-modal-body');

        if (title) title.textContent = '编辑术语';
        if (!body) return;

        const parseJsonField = (val) => {
            if (Array.isArray(val)) return val;
            if (typeof val === 'string') {
                try {
                    return JSON.parse(val);
                } catch {
                    return [];
                }
            }
            return [];
        };

        body.innerHTML = `
            <form id="term-edit-form">
                <input type="hidden" name="id" value="${term.id}">

                <div class="form-group">
                    <label class="form-label">英文术语 *</label>
                    <input type="text" class="form-input" name="title_en" value="${escapeHtml(term.title_en || '')}" required>
                </div>

                <div class="form-group">
                    <label class="form-label">中文翻译</label>
                    <input type="text" class="form-input" name="title_zh" value="${escapeHtml(term.title_zh || '')}">
                </div>

                <div class="form-group">
                    <label class="form-label">定义</label>
                    <textarea class="form-textarea" name="definition" rows="3">${escapeHtml(term.definition || '')}</textarea>
                </div>

                <div class="form-group">
                    <label class="form-label">公式 LaTeX</label>
                    <textarea class="form-textarea" name="formula_latex" rows="2">${escapeHtml(term.formula_latex || '')}</textarea>
                </div>

                <div class="form-group">
                    <label class="form-label">例句（每行一个）</label>
                    <textarea class="form-textarea" name="examples" rows="3" placeholder="每行一个例句">${(parseJsonField(term.examples)).join('\n')}</textarea>
                </div>

                <div class="form-group">
                    <label class="form-label">学术搭配（每行一个）</label>
                    <textarea class="form-textarea" name="collocations" rows="3" placeholder="每行一个搭配">${(parseJsonField(term.collocations)).join('\n')}</textarea>
                </div>

                <div class="form-group">
                    <label class="form-label">同义替换（每行一个）</label>
                    <textarea class="form-textarea" name="synonyms" rows="3" placeholder="每行一个同义词">${(parseJsonField(term.synonyms)).join('\n')}</textarea>
                </div>

                <div class="form-group">
                    <label class="form-label">标签（逗号分隔）</label>
                    <input type="text" class="form-input" name="tags" value="${(parseJsonField(term.tags)).join(', ')}" placeholder="核心概念, 检测方法">
                </div>

                <div class="form-group">
                    <label class="form-label">来源论文</label>
                    <input type="text" class="form-input" name="source_paper" value="${escapeHtml(term.source_paper || '')}">
                </div>

                <div class="form-group">
                    <label class="form-label">视角</label>
                    <input type="text" class="form-input" name="perspective" value="${escapeHtml(term.perspective || '')}" placeholder="该术语在此论文中的侧重点">
                </div>
            </form>
        `;
    },

    async save() {
        const form = document.getElementById('term-edit-form');
        if (!form) return;

        const formData = new FormData(form);
        const data = {};

        formData.forEach((value, key) => {
            if (value.trim()) {
                if (key === 'examples' || key === 'collocations' || key === 'synonyms' || key === 'tags') {
                    data[key] = value.split('\n').map(v => v.trim()).filter(v => v);
                } else {
                    data[key] = value;
                }
            }
        });

        try {
            showLoading();
            const termId = formData.get('id');
            const result = await apiRequest(`/terms/${termId}`, {
                method: 'PUT',
                body: JSON.stringify(data)
            });

            if (result.code !== 0) {
                throw new Error(result.message);
            }

            hideModal('term-edit-modal');
            showToast('保存成功', 'success');

            // 刷新列表
            loadTerms();

        } catch (error) {
            showToast('保存失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    async delete(termId) {
        if (!confirm('确定要删除这条术语吗？删除后可从历史记录恢复。')) {
            return;
        }

        try {
            showLoading();
            const result = await apiRequest(`/terms/${termId}`, {
                method: 'DELETE'
            });

            if (result.code !== 0) {
                throw new Error(result.message);
            }

            hideModal('term-detail-modal');
            showToast('删除成功', 'success');

            // 刷新列表
            loadTerms();

        } catch (error) {
            showToast('删除失败: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    },

    async showByTitle(titleEn) {
        try {
            const result = await apiRequest(`/terms/search?q=${encodeURIComponent(titleEn)}&limit=1`);
            if (result.data && result.data.length > 0) {
                this.show(result.data[0].id);
            } else {
                showToast('未找到术语', 'error');
            }
        } catch (error) {
            showToast('搜索失败', 'error');
        }
    },

    async addLink() {
        const termId = this.currentTerm?.id;
        if (!termId) return;

        const targetTitle = prompt('请输入要关联的术语名称（英文）:');
        if (!targetTitle) return;

        try {
            // 先搜索术语
            const searchResult = await apiRequest(`/terms/search?q=${encodeURIComponent(targetTitle)}&limit=10`);
            const terms = searchResult.data?.items || searchResult.data || [];

            if (terms.length === 0) {
                showToast('未找到术语: ' + targetTitle, 'error');
                return;
            }

            // 如果找到多个，让用户选择
            let targetId;
            if (terms.length === 1) {
                targetId = terms[0].id;
            } else {
                const choice = prompt(`找到多个术语:\n${terms.map((t, i) => `${i + 1}. ${t.title_en} (${t.title_zh || '-'})`).join('\n')}\n\n请输入序号:`);
                if (!choice) return;
                const idx = parseInt(choice) - 1;
                if (idx < 0 || idx >= terms.length) {
                    showToast('无效的选择', 'error');
                    return;
                }
                targetId = terms[idx].id;
            }

            if (targetId === termId) {
                showToast('不能关联自身', 'error');
                return;
            }

            // 创建关联
            const linkResult = await apiRequest(`/terms/${termId}/link`, {
                method: 'POST',
                body: JSON.stringify({ target_id: targetId, link_type: 'related' })
            });

            if (linkResult.code !== 0) {
                throw new Error(linkResult.message);
            }

            showToast('关联成功', 'success');
            // 刷新详情
            this.show(termId);

        } catch (error) {
            showToast('添加关联失败: ' + error.message, 'error');
        }
    },

    async removeLink(targetId) {
        const termId = this.currentTerm?.id;
        if (!termId || !targetId) return;

        if (!confirm('确定要解除此关联吗？')) return;

        try {
            const result = await apiRequest(`/terms/${termId}/link/${targetId}`, {
                method: 'DELETE'
            });

            if (result.code !== 0) {
                throw new Error(result.message);
            }

            showToast('已解除关联', 'success');
            // 刷新详情
            this.show(termId);

        } catch (error) {
            showToast('解除关联失败: ' + error.message, 'error');
        }
    },

    async showGraph(termId) {
        // 隐藏当前弹窗
        hideModal('term-detail-modal');
        // 跳转到图谱视图
        window.location.hash = '#/graph';
        // 等待视图加载后加载 ego graph
        setTimeout(async () => {
            if (typeof GraphModule !== 'undefined') {
                await GraphModule.loadEgoGraph(termId, 1);
            }
        }, 300);
    }
};

// 绑定事件
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('detail-edit-btn')?.addEventListener('click', () => {
        if (TermDetailModule.currentTerm) {
            TermDetailModule.edit(TermDetailModule.currentTerm.id);
        }
    });

    document.getElementById('detail-delete-btn')?.addEventListener('click', () => {
        if (TermDetailModule.currentTerm) {
            TermDetailModule.delete(TermDetailModule.currentTerm.id);
        }
    });

    document.getElementById('edit-save-btn')?.addEventListener('click', () => {
        TermDetailModule.save();
    });

    // 关联术语点击事件（使用事件委托）
    document.getElementById('detail-modal-body')?.addEventListener('click', (e) => {
        if (e.target.classList.contains('term-link-tag')) {
            const termId = e.target.dataset.id;
            if (termId) {
                TermDetailModule.show(termId);
            }
        }
    });
});