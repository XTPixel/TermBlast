# TermBlast

学术术语词汇管理工具，支持 PDF 论文导入、术语关联图谱、全局搜索（Raycast 模式）。

## 功能特性

- **术语管理**：增删改查、标签分类、多视角变体
- **PDF 导入**：自动解析论文、LLM 智能提取术语
- **去重合并**：智能检测重复术语，提供多种合并策略
- **术语关联**：双向关联、Ego Graph 局部视图、D3.js 力导向图全局视图
- **导出功能**：支持 JSON、CSV（UTF-8 BOM）、Markdown ZIP 三种格式
- **全局搜索**：Ctrl+Shift+Space 唤起悬浮搜索窗口，一键复制术语
- **历史回滚**：支持撤销危险操作、恢复历史状态

## 技术栈

- 后端：Python Flask + SQLite (FTS5 全文搜索)
- 前端：原生 HTML/CSS/JavaScript + D3.js
- PDF 解析：pdfplumber
- LLM：支持 OpenAI、DeepSeek、Anthropic、硅基流动等 Provider
- 系统集成：pystray (托盘)、keyboard (全局热键)

## 目录结构

```
TermBlast/
├── backend/              # Flask 后端
│   ├── main.py          # 主入口
│   ├── db.py            # 数据库操作
│   ├── pdf_parser.py    # PDF 解析
│   ├── llm.py           # LLM API 封装
│   ├── term_processor.py # 术语处理、去重、关联
│   ├── export.py        # 导出模块
│   ├── tray.py          # 系统托盘和全局热键
│   └── history.py        # 历史记录
├── frontend/            # 前端页面
│   ├── index.html       # 主界面
│   ├── popup.html       # 全局搜索悬浮窗
│   ├── css/style.css    # 样式
│   └── js/
│       ├── app.js       # 主应用逻辑
│       └── graph.js     # D3 图谱可视化
├── data/                # 数据目录
│   └── vocab.db         # SQLite 数据库
├── research_test_samples/ # 测试用论文 PDF
└── requirements.txt     # Python 依赖
```

## 安装

### 1. 克隆项目

```bash
cd TermBlast
```

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

依赖列表：
- flask>=3.0
- flask-cors>=4.0
- pdfplumber>=0.11
- requests>=2.31
- pystray>=0.19
- Pillow>=10.0
- keyboard>=0.13

### 3. 启动服务

```bash
cd backend
python3 main.py
```

访问 http://localhost:5000

### 4. 全局热键（可选，需要 root 权限）

Linux/macOS 需要 sudo 运行：
```bash
sudo python3 backend/tray.py
```

Windows 用户可以直接运行，会自动注册热键。

## 使用指南

### 导入论文

1. 点击侧边栏「词汇库」
2. 点击「导入论文」按钮
3. 选择 PDF 文件上传
4. 配置 LLM Provider（首次使用需在设置中添加 API Key）
5. 等待 LLM 分析完成，术语自动入库

### 术语关联

1. 打开任意术语详情
2. 在「关联术语」区域点击「添加关联」
3. 搜索并选择要关联的术语
4. 关联自动双向建立

### 知识图谱

- **全局视图**：显示所有术语及其关联（弱关联自动过滤）
- **Ego Graph**：点击任意节点进入局部视图，只显示该术语及其一级关联
- **交互**：拖拽节点、缩放平移、点击查看详情

### 全局搜索

1. 按 `Ctrl+Shift+Space` 唤起搜索窗口
2. 输入关键词实时搜索
3. 按 `Enter` 复制英文术语
4. 按 `Tab` 再按 `Enter` 复制例句
5. 按 `Esc` 关闭窗口

### 导出

支持三种格式：
- **JSON**：完整数据库结构，可还原
- **CSV**：UTF-8 BOM 编码，Excel 兼容
- **Markdown**：ZIP 包，每个术语一个 .md 文件，Obsidian 兼容

## 快捷键

| 热键 | 功能 |
|------|------|
| Ctrl+Shift+Space | 唤起全局搜索窗口 |
| Esc | 关闭搜索窗口 |

## 数据库

数据库位于 `data/vocab.db`，包含以下表：

- `terms`：术语主表
- `term_links`：术语关联表
- `history`：历史记录表
- `llm_config`：LLM 配置表
- `dedup_cache`：去重缓存表
- `terms_fts`：FTS5 全文搜索索引

## 配置说明

### LLM Provider 配置

支持多种 Provider：

| Provider | API Key | Base URL | Model |
|----------|---------|----------|-------|
| OpenAI | api_key | api.openai.com/v1 | gpt-4 |
| DeepSeek | api_key | api.deepseek.com | deepseek-chat |
| Anthropic | api_key | api.anthropic.com | claude-3 |
| 硅基流动 | api_key | api.siliconflow.cn | - |

### 全局热键

默认热键：`Ctrl+Shift+Space`

修改热键请编辑 `backend/tray.py` 中的 `HOTKEY` 常量。

## 常见问题

### 全局热键需要 root 权限

Linux/macOS 上全局热键需要 root 权限：
```bash
sudo python3 backend/tray.py
```

### keyboard 库不可用

确保已安装：`pip install keyboard`

Windows 上可能需要管理员权限。

### FTS 搜索降级

如果 FTS5 全文索引出现错误（如 "database disk image is malformed"），搜索会自动降级为 LIKE 模糊搜索，功能不受影响。

可通过重建索引修复：
```python
import sqlite3
conn = sqlite3.connect('data/vocab.db')
conn.execute("INSERT INTO terms_fts(terms_fts) VALUES('rebuild')")
conn.commit()
conn.close()
```

## License

MIT