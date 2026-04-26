/**
 * TermBlast - D3.js 知识图谱模块
 */

// 确保 D3 已加载
if (typeof d3 === 'undefined') {
    console.error('D3.js 未加载!');
}

const GraphModule = {
    svg: null,
    simulation: null,
    nodes: [],
    links: [],
    currentView: 'global',

    async init() {
        if (typeof d3 === 'undefined') {
            console.error('D3 未定义，请刷新页面重试');
            return;
        }

        const container = document.getElementById('graph-container');
        const svgElement = document.getElementById('graph-svg');

        if (!container || !svgElement) {
            console.error('Graph: container or svg not found');
            return;
        }

        // 设置 SVG 尺寸
        const rect = container.getBoundingClientRect();
        const width = rect.width || 800;
        const height = rect.height || 600;
        svgElement.setAttribute('width', width);
        svgElement.setAttribute('height', height);

        // 初始化 D3 选择
        this.svg = d3.select(svgElement);
        console.log('D3 initialized, SVG:', this.svg);

        // 初始化力导向图
        this.simulation = d3.forceSimulation()
            .force("link", d3.forceLink().id(d => d.id).distance(80))
            .force("charge", d3.forceManyBody().strength(-200))
            .force("center", d3.forceCenter(width / 2, height / 2));

        // 绑定控制按钮事件
        document.getElementById('btn-global-graph')?.addEventListener('click', () => this.loadGlobalGraph());
        document.getElementById('btn-ego-graph')?.addEventListener('click', () => this.showEgoGraphPrompt());

        // 标签筛选
        document.getElementById('graph-tag-filter')?.addEventListener('change', (e) => {
            this.filterByTag(e.target.value);
        });

        // 加载全局图
        await this.loadGlobalGraph();
    },

    async loadGlobalGraph() {
        this.currentView = 'global';

        try {
            showLoading('加载图谱...');
            const result = await apiRequest('/terms/graph');

            console.log('Graph API result:', result);

            if (result.data && result.data.nodes && result.data.nodes.length > 0) {
                this.nodes = result.data.nodes;
                this.links = result.data.links || [];
                console.log('Nodes:', this.nodes.length, 'Links:', this.links.length);
                this.renderGraph();
            } else {
                console.log('No nodes to display');
                this.showEmptyGraph();
            }
        } catch (error) {
            console.error('加载图谱失败:', error);
            this.showEmptyGraph();
        } finally {
            hideLoading();
        }
    },


    async loadEgoGraph(termId, depth = 1) {
        this.currentView = 'ego';

        try {
            showLoading('加载 Ego Graph...');
            const result = await apiRequest(`/terms/ego_graph/${termId}?depth=${depth}`);

            if (result.data && result.data.nodes && result.data.nodes.length > 0) {
                this.nodes = result.data.nodes;
                this.links = result.data.links || [];
                this.renderGraph();
            } else {
                showToast('未找到相关节点', 'error');
            }
        } catch (error) {
            showToast('加载 Ego Graph 失败', 'error');
        } finally {
            hideLoading();
        }
    },

    renderGraph() {
        try {
            const svg = this.svg;
            const container = document.getElementById('graph-container');
            const width = container.clientWidth || 800;
            const height = container.clientHeight || 600;

            console.log('Rendering graph with', this.nodes.length, 'nodes');

            // 清空现有内容
            svg.selectAll('*').remove();

            // 创建缩放行为
            const zoom = d3.zoom()
                .scaleExtent([0.1, 4])
                .on('zoom', (event) => {
                    g.attr('transform', event.transform);
                });

            // 应用缩放行为到 SVG
            svg.call(zoom);

            // 创建主容器
            const g = svg.append('g');

            // 标签颜色映射
            const tagColors = {
                "核心概念": "#4a90e2",
                "检测方法": "#e24a4a",
                "鲁棒性攻击": "#e2a04a",
                "数据处理": "#4ae2a1"
            };

            const colorScale = (tags) => {
                if (!tags || tags.length === 0) return "#999";
                return tagColors[tags[0]] || "#999";
            };

            // 绘制连线
            const link = g.append('g')
                .selectAll('line')
                .data(this.links)
                .enter()
                .append('line')
                .attr('stroke', '#999')
                .attr('stroke-width', d => Math.max(1, d.weight || 1));

            // 绘制节点
            const node = g.append('g')
                .selectAll('circle')
                .data(this.nodes)
                .enter()
                .append('circle')
                .attr('r', 10)
                .attr('fill', d => colorScale(d.tags))
                .attr('stroke', '#fff')
                .attr('stroke-width', 2)
                .style('cursor', 'pointer')
                .on('click', (event, d) => this.onNodeClick(event, d));

            // 节点标签（文字）
            const labels = g.append('g')
                .selectAll('text')
                .data(this.nodes)
                .enter()
                .append('text')
                .attr('font-size', '11px')
                .attr('fill', '#333')
                .attr('text-anchor', 'middle')
                .attr('dy', 25)
                .text(d => this.truncateText(d.title_en || '', 15));

            // 鼠标悬停显示完整名称
            node.append('title')
                .text(d => d.title_en || '');

            // 更新力导向图
            this.simulation.nodes(this.nodes);
            this.simulation.force("link").links(this.links);
            this.simulation.force("center").x(width / 2).y(height / 2);

            this.simulation.on("tick", () => {
                link
                    .attr("x1", d => d.source.x)
                    .attr("y1", d => d.source.y)
                    .attr("x2", d => d.target.x)
                    .attr("y2", d => d.target.y);

                node
                    .attr("cx", d => d.x)
                    .attr("cy", d => d.y);

                labels
                    .attr("x", d => d.x)
                    .attr("y", d => d.y);
            });

            // 初始布局
            this.simulation.alpha(1).restart();
            console.log('Graph rendered successfully');

        } catch (error) {
            console.error('renderGraph error:', error);
        }
    },

    dragStarted(event, d) {
        if (!event.active) this.simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
    },

    dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    },

    dragEnded(event, d) {
        if (!event.active) this.simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
    },

    onNodeClick(event, d) {
        TermDetailModule.show(d.id);
    },

    filterByTag(tag) {
        if (!tag) {
            this.svg.selectAll('circle').style('opacity', 1);
        } else {
            this.svg.selectAll('circle').style('opacity', d => {
                return (d.tags && d.tags.includes(tag)) ? 1 : 0.2;
            });
        }
    },

    truncateText(text, maxLength) {
        return text.length > maxLength ? text.substring(0, maxLength) + '...' : text;
    },

    showEmptyGraph() {
        const svg = this.svg;
        svg.selectAll('*').remove();
        svg.append('text')
            .attr('x', (svg.attr('width') || 800) / 2)
            .attr('y', (svg.attr('height') || 600) / 2)
            .attr('text-anchor', 'middle')
            .attr('fill', '#999')
            .text('暂无图谱数据');
    },

    destroy() {
        if (this.simulation) {
            this.simulation.stop();
        }
    }
};

window.addEventListener('beforeunload', () => {
    GraphModule.destroy();
});
