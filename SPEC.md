# TermBlast — 学术术语词汇库管理工具

> _ Blast through your vocabulary, ignite your writing. _

---

## 1. 项目概述

### 1.1 背景与目标

学术写作中，术语表述的专业性直接影响论文质量。目前研究者普遍面临以下痛点：
- 术语表达靠「感觉」，不够专业
- 读论文时遇到好表达，但散落在各处，难以复用
- 写作用词单一，缺乏同义替换和语境积累

**TermBlast** 定位为一款面向研究者个人的**学术术语知识管理工具**，核心价值：
1. **积累** — 从论文中智能提取术语和表达，建立个人词汇库
2. **检索** — 随时查询已积累的表达，用于写作参考
3. **关联** — 词汇之间建立语义关联，形成知识网络
4. **导出** — 导出为标准格式，融入写作工作流
5. **融合** — 全局搜索悬浮窗，打通写作最后一公里

### 1.2 目标用户

- 母语非英语的中文研究者（中英文学术写作）
- 研究方向：语音/音频处理、TTS、深度伪造检测等
- 场景：读论文、整理术语、写作润色

### 1.3 项目约束

- **纯本地工具**：数据存储在本地（SQLite），无服务端依赖
- **轻量优先**：不引入重型框架，后端 Flask 单文件，前端纯 HTML/JS
- **可扩展性**：LLM provider 可配置，数据可迁移

---

## 2. 功能规格

### 2.0 功能总览

```
┌──────────────────────────────────────────────────────────────┐
│                        TermBlast 功能架构                          │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  [1] 论文导入 ──→ PDF解析(布局识别+分段) ──→ LLM分析 ──→ 术语入库   │
│       │                                                        │
│       ├── 自动去重 & 合并策略                                    │
│       └── 参考文献过滤 + 公式保护                                │
│                                                              │
│  [2] 历史记录 ──→ 操作快照 ──→ 一键回滚                          │
│                                                              │
│  [3] 词汇库管理 ──→ CRUD ──→ 详情查看 / 编辑 / 删除               │
│       │                                                        │
│       ├── 标签分类浏览                                          │
│       └── 来源论文筛选                                          │
│                                                              │
│  [4] 词汇关联 ──→ [[term]] 语法 ──→ 双向关联跳转                  │
│                                                              │
│  [5] 网络可视化 ──→ D3.js 力导向图                              │
│       ├── Ego Graph 视图（只显示二度关联节点）                    │
│       └── 标签聚类可视化                                        │
│                                                              │
│  [6] 导出 ──→ JSON / CSV / Markdown                           │
│                                                              │
│  [7] 全局搜索（Raycast模式）─→ 写作时快捷唤起，快速复制表达         │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

### 2.1 论文导入 & LLM 分析

#### 2.1.1 支持格式
PDF（.pdf）、Markdown（.md）、纯文本（.txt）

#### 2.1.2 PDF 文本预处理（学术深度优化）

**问题背景：** 学术论文通常采用双栏布局，且包含大量公式、图表和参考文献。直接提取全文会导致：语义断裂、参考文献干扰 Token 浪费。

**解决方案：**

| 优化项 | 实现方式 | 说明 |
|--------|----------|------|
| **布局识别** | 使用 `pdfplumber` 的布局分析 + 正则过滤参考文献 | 自动识别双栏排版，过滤 References 部分 |
| **分段优先提取** | 优先提取 `Abstract` / `Introduction` / `Conclusion` | 这些部分术语密度最高，Token 利用率最好 |
| **公式保护** | 提取公式 LaTeX 源码，作为术语「定义」的一部分保留 | 特别适合语音/信号处理论文 |
| **干扰信息过滤** | 过滤掉 `References`、`Acknowledgement`、`Appendix` 部分 | 节省 Token 成本 |

**提取顺序（按术语密度优先级）：**
```
Abstract → Introduction → Section 1-3 → Conclusion → References（丢弃）
```

#### 2.1.3 LLM 分段提取策略（成本控制）

| 论文长度 | 处理策略 |
|----------|----------|
| 短论文（< 8000 Token） | 一次性提取 |
| 中等论文（8000-30000 Token） | 按 Section 分段提取，结果合并去重 |
| 长论文（> 30000 Token） | 只提取 Abstract + Introduction + Conclusion + 各章小结 |

**LLM 调用时传入 `max_tokens` 限制，控制单次成本。**

#### 2.1.4 LLM 配置（用户自定义）

支持 providers，每种 provider 需要填写对应参数：

| Provider | API Endpoint | 关键参数 | 预设模型 |
|----------|-------------|---------|---------|
| OpenAI | `https://api.openai.com/v1` | api_key, model, base_url | GPT-4o / GPT-4o-mini |
| Anthropic | `https://api.anthropic.com/v1` | api_key, model, base_url | Claude 3.5 Sonnet / Claude 3 Opus |
| MiniMax | `https://api.minimax.chat/v1` | api_key, model, group_id | MiniMax-Text-01 / MiniMax-M2 |
| Deepseek | `https://api.deepseek.com/v1` | api_key, model, base_url | deepseek-chat / deepseek-coder |
| 硅基流动 | `https://api.siliconflow.cn/v1` | api_key, model, base_url | Qwen2.5 / GLM-4 |
| Groq | `https://api.groq.com/openai/v1` | api_key, model, base_url | Llama-3 / Mixtral |
| 通义千问 | `https://dashscope.aliyuncs.com/api/v1` | api_key, model, base_url | qwen-plus / qwen-max |
| 智谱 AI | `https://open.bigmodel.cn/api/paas/v4` | api_key, model, base_url | GLM-4 / GLM-4V |
| Ollama（本地） | `http://localhost:11434/v1` | api_key（任意）, model, base_url | llama3 / qwen2.5 |
| 自定义 | 用户指定 | 用户指定 | — |

#### 2.1.5 LLM Prompt 模板

```
SYSTEM PROMPT:
你是一位专业的学术术语分析师，擅长从学术论文中提取高质量的术语和表达。
请从用户提供的论文文本中提取信息，保持学术严谨性。

分析要求：
1. 优先提取【研究背景】、【引言】、【结论】部分的术语（术语密度最高）
2. 识别并保留核心公式 LaTeX 作为术语定义的一部分
3. 过滤掉【参考文献】部分的术语（无新增语义信息）
4. 对同一术语在不同论文中的不同侧重点，记录为"视角变体"

返回格式：
{
  "terms": [
    {
      "title_en": "英文术语（精确）",
      "title_zh": "中文翻译（精确）",
      "definition": "学术定义（含公式 LaTeX 源码）",
      "examples": ["原文例句（保留完整，带出处）"],
      "collocations": ["学术搭配（高频短语）"],
      "synonyms": ["同一概念的其他英文表述"],
      "tags": ["核心概念", "检测方法", ...],
      "source_paper": "论文标题",
      "perspective": "该术语在此论文中的侧重点（可选）",
      "related_terms": ["关联术语列表"]
    }
  ]
}

请返回纯 JSON，不要包含 markdown 代码块或其他解释文字。
```

#### 2.1.6 术语去重与合并策略

**去重逻辑：** 以 `title_en`（英文术语）为主键进行相似度匹配。

| 冲突类型 | 检测方式 | 处理策略 |
|----------|----------|----------|
| **完全重复** | 精确匹配 `title_en`（忽略大小写） | 自动跳过，不重复入库 |
| **部分重复** | 模糊匹配（如 "Neural Codec" vs "Neural Codec Language Model"） | 提示用户选择 |
| **视角差异** | 同一术语，不同 `perspective` | 追加到同一术语的「视角变体」字段 |

**合并策略（用户可选择）：**

| 策略 | 说明 |
|------|------|
| **追加模式（推荐）** | 新论文中的例句、视角追加到已有术语，不覆盖定义 |
| **覆盖模式** | 新论文的定义覆盖旧版本（适合权威论文更正旧表述） |
| **新建变体** | 保留两个版本，但标记为「视角变体」，用户可切换查看 |
| **手动确认** | 发现冲突时弹窗询问用户选择 |

**术语的「视角变体」存储：**
```json
{
  "title_en": "Neural Codec",
  "views": [
    {
      "perspective": "从 TTS 生成角度",
      "definition": "...",
      "examples": ["...from TTS perspective..."],
      "source_paper": "Du et al. 2024"
    },
    {
      "perspective": "从语音编码角度",
      "definition": "...",
      "examples": ["...as a speech codec..."],
      "source_paper": "Zhang et al. 2025"
    }
  ]
}
```

#### 2.1.7 交互要求

- 上传时显示进度条（文件名 → PDF 解析中 → LLM 分析中）
- LLM 分析时显示 loading 状态和当前处理进度
- 分析完成后显示：提取了多少条、新增多少条、跳过多少条（重复）
- 发现重复时弹出合并策略选择框
- 若 LLM 调用失败，显示错误信息，允许重试

---

### 2.2 历史记录 & 回溯

**记录内容：**
- 操作类型：`IMPORT_PAPER` / `ADD_TERM` / `UPDATE_TERM` / `DELETE_TERM` / `LINK_TERMS` / `MERGE_TERMS` / `ROLLBACK`
- 操作时间（ISO8601）
- 操作详情（描述性文字）
- 受影响的数据快照（JSON）

**回滚功能：**
- 每次危险操作（删除、批量导入、合并）自动保存数据快照
- 用户可选择回滚到任意历史时间点
- 回滚后记录仍保留，标记为 `rolled_back`

**界面入口：**
- 侧边栏「历史记录」面板
- 支持按时间范围、操作类型筛选
- 每条记录可展开查看详情

---

### 2.3 词汇库管理

**列表视图：**
- 卡片列表 + 表格视图（可切换）
- 支持按标签、来源论文、创建时间筛选
- 支持搜索（中英文全文搜索，SQLite FTS5）
- 每个术语卡片显示：英文名、中文名、标签、来源论文

**详情查看：**
- 弹窗展示术语完整信息
- 包含：英文名、中文名、定义、例句、搭配、同义替换、标签、来源、相关术语、视角变体

**视角变体切换：**
- 同一术语若有多个视角变体，可在详情页顶部切换视图

**编辑功能：**
- 双击术语卡片进入编辑模式
- 所有字段均可修改
- 保存后更新索引

**删除功能：**
- 单条删除 + 批量删除
- 删除前二次确认
- 删除后自动记录到历史（可回滚）

---

### 2.4 词汇关联

**关联语法：`[[term-name]]`**
- 在术语的 `related_terms` 字段中填入 `[[另一个术语]]` 格式即可建立关联
- 系统自动解析，生成双向链接

**关联跳转：**
- 在详情页中，关联术语可点击跳转
- 在搜索结果中，关联术语高亮显示

**自动推荐：**
- LLM 分析时可自动推荐相关术语（由 LLM 给出 `related_terms` 字段）
- 用户也可手动添加/移除关联

---

### 2.5 词汇网络可视化

#### 2.5.1 全局视图（Hairball 问题 → 降噪处理）

**问题：** 当术语达到 500+ 时，全局力导向图会变成一团乱麻（Hairball）。

**解决方案：聚类 + 分区**

| 优化方式 | 说明 |
|----------|------|
| **标签聚类分区** | 根据术语标签（如「编码器」「特征提取」「水印鲁棒性」）自动区域划分 |
| **区域着色** | 同一标签的节点同色，区域边界清晰 |
| **弱关联过滤** | 过滤掉共现次数 < 2 的弱关联边 |

#### 2.5.2 Ego Graph 视图（推荐默认视图）

**点击任意节点 → 进入 Ego Graph 视图：**
- 只显示该术语的**一级关联节点**（直接相连）
- 可选：显示**二级关联节点**（通过一级节点相连）
- 二级节点用虚线表示

**优势：** 彻底避免 Hairball，每次只关注一个术语的局部网络。

#### 2.5.3 D3.js 力导向图交互

| 交互 | 效果 |
|------|------|
| 拖拽节点 | 调整布局位置 |
| 悬停节点 | 显示术语名称 + 标签 |
| 点击节点 | 打开术语详情弹窗 |
| 框选节点 | 批量选中，导出选中术语 |
| 缩放/平移 | 探索局部区域 |
| 标签过滤 | 显示/隐藏特定标签的节点 |

**视图切换：**
- 全局视图：显示所有术语（降噪后）
- Ego Graph：选择术语，只显示其局部网络

---

### 2.6 导出功能

| 格式 | 内容 | 用途 |
|------|------|------|
| JSON | 完整数据结构（术语 + 元数据 + 关联 + 视角变体） | 数据备份 / 迁移 |
| CSV | 表格（英文名、中文名、标签、来源、例句） | Excel 分析 |
| Markdown | 每个术语一个 .md 文件（Obsidian 兼容格式） | Obsidian 导入 |

**导出选项：**
- 全部导出 / 按标签筛选导出 / 按来源论文筛选导出
- Markdown 导出保持 `[[关联]]` 语法
- 视角变体导出为 Obsidian 的笔记嵌入块

---

### 2.7 全局搜索悬浮窗（Raycast 模式）

**目标：** 打通写作「最后一公里」——用户在 Overleaf / Word 写作时，无需切换窗口即可查询词汇库。

#### 2.7.1 功能入口

| 触发方式 | 快捷键 |
|----------|--------|
| 全局热键 | `Ctrl+Shift+Space`（Windows） / `Cmd+Shift+Space`（macOS） |
| 系统托盘图标 | 点击唤起搜索窗口 |

#### 2.7.2 搜索窗口

- 居中悬浮，不遮挡当前窗口
- 搜索框自动聚焦
- 输入关键词，实时显示候选结果（前 5 条）
- 上下箭头键选择，回车键复制到剪贴板

**候选结果显示格式：**
```
[ 英文术语 ]  中文翻译
[例句] ...the duration predictor estimates the number of frames...
[搭配] duration misprediction / duration modeling
[来源] Chen et al. 2025
```

#### 2.7.3 一键复制

| 按键 | 复制内容 |
|------|----------|
| `Enter` | 复制英文术语 |
| `Tab` → `Enter` | 复制例句 |
| `Ctrl+Enter` | 复制搭配列表 |

复制后自动关闭窗口，可直接粘贴到写作软件。

---

## 3. 数据规格

### 3.1 数据库设计（SQLite）

```sql
-- 术语表
CREATE TABLE terms (
    id              TEXT PRIMARY KEY,        -- UUID
    title_en        TEXT NOT NULL,           -- 英文术语
    title_zh        TEXT,                     -- 中文术语
    definition      TEXT,                     -- 学术定义
    formula_latex   TEXT,                     -- LaTeX 公式（可选）
    examples        TEXT,                     -- JSON数组: ["例句1", "例句2"]
    collocations    TEXT,                     -- JSON数组: ["搭配1", "搭配2"]
    synonyms        TEXT,                     -- JSON数组: ["同义1", "同义2"]
    tags            TEXT,                     -- JSON数组: ["标签1", "标签2"]
    source_paper    TEXT,                     -- 来源论文
    perspective     TEXT,                     -- 该术语在此论文中的侧重点
    views           TEXT,                     -- JSON数组: [{"perspective":"...","definition":"...","examples":[...]}, ...] 视角变体
    created_at      TEXT NOT NULL,            -- ISO8601
    updated_at      TEXT NOT NULL,
    deleted_at      TEXT                      -- 软删除标记
);

-- 术语关联表
CREATE TABLE term_links (
    id          TEXT PRIMARY KEY,
    term_a_id  TEXT NOT NULL,
    term_b_id  TEXT NOT NULL,
    link_type  TEXT DEFAULT 'related',
    weight     INTEGER DEFAULT 1,             -- 关联权重（共同出现次数）
    created_at  TEXT NOT NULL,
    FOREIGN KEY (term_a_id) REFERENCES terms(id),
    FOREIGN KEY (term_b_id) REFERENCES terms(id)
);

-- 历史记录表
CREATE TABLE history (
    id          TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    description TEXT NOT NULL,
    snapshot    TEXT,                         -- 操作前的完整数据快照（JSON）
    created_at  TEXT NOT NULL,
    is_rollback INTEGER DEFAULT 0             -- 是否为回滚操作
);

-- LLM 配置表
CREATE TABLE llm_config (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    provider    TEXT NOT NULL,
    api_key     TEXT,
    base_url    TEXT,
    model       TEXT,
    extra_params TEXT,                        -- JSON: {temperature, top_p, max_tokens...}
    is_active   INTEGER DEFAULT 0,
    created_at  TEXT NOT NULL
);

-- 去重记录表（用于记录已处理过的论文+术语组合）
CREATE TABLE dedup_cache (
    id          TEXT PRIMARY KEY,
    paper_hash  TEXT NOT NULL,               -- 论文内容hash
    term_en_norm TEXT NOT NULL,               -- 标准化后的英文术语
    term_id     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
```

### 3.2 全文搜索索引

```sql
CREATE VIRTUAL TABLE terms_fts USING fts5(
    title_en, title_zh, definition, examples, collocations, tags,
    content='terms',
    content_rowid='rowid'
);
```

---

## 4. 技术架构

### 4.1 项目结构

```
TermBlast/
├── SPEC.md
├── README.md
├── requirements.txt            # Python 依赖
├── backend/
│   ├── main.py                 # Flask 入口
│   ├── db.py                  # SQLite 数据库操作
│   ├── llm.py                 # LLM API 调用（多 provider）
│   ├── pdf_parser.py           # PDF 解析（布局识别 + 分段）
│   ├── term_processor.py       # 术语 CRUD + 去重 + 合并
│   ├── history.py              # 历史记录 + 回滚
│   ├── export.py               # 导出功能
│   ├── global_hotkey.py        # 全局快捷键（Raycast 模式）
│   └── tray.py                # 系统托盘
├── frontend/
│   ├── index.html              # 主页面
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   ├── app.js             # 主逻辑
│   │   ├── upload.js          # 文件上传
│   │   ├── term-list.js       # 词汇列表
│   │   ├── term-detail.js     # 术语详情
│   │   ├── term-merge.js      # 去重合并弹窗
│   │   ├── history.js         # 历史记录
│   │   ├── graph.js           # D3.js 网络图
│   │   └── settings.js        # LLM 配置
│   └── assets/
│       └── logo.svg
├── data/
│   ├── vocab.db                # SQLite 数据库
│   └── exports/               # 导出文件目录
└── global_window/
    └── popup.html             # 全局搜索悬浮窗页面
```

### 4.2 后端技术选型

| 组件 | 技术 |
|------|------|
| Web 框架 | Flask |
| 数据库 | SQLite（内置）+ FTS5 |
| PDF 解析 | `pdfplumber` |
| 系统托盘/热键 | `pystray` + `keyboard`（Windows）|
| LLM 调用 | `requests`（通用 HTTP 客户端） |
| CORS | Flask-CORS |

### 4.3 前端技术选型

| 组件 | 技术 |
|------|------|
| 框架 | 原生 HTML/CSS/JS（零依赖） |
| 图表可视化 | D3.js v7（CDN 引入） |
| Markdown 渲染 | `marked.js`（CDN 引入） |

### 4.4 Python 依赖

```
flask>=3.0
flask-cors>=4.0
pdfplumber>=0.11
requests>=2.31
pystray>=0.19
Pillow>=10.0
keyboard>=0.13
```

---

## 5. API 设计

### 5.1 端点总览

| Method | Path | 功能 |
|--------|------|------|
| `GET` | `/api/terms` | 获取术语列表（支持筛选、分页） |
| `GET` | `/api/terms/<id>` | 获取术语详情 |
| `POST` | `/api/terms` | 手动添加术语 |
| `PUT` | `/api/terms/<id>` | 更新术语 |
| `DELETE` | `/api/terms/<id>` | 删除术语（软删除） |
| `GET` | `/api/terms/search?q=` | 全文搜索 |
| `POST` | `/api/terms/import` | 上传论文 + LLM 分析 + 去重入库 |
| `GET` | `/api/terms/duplicates` | 获取疑似重复术语列表 |
| `POST` | `/api/terms/merge` | 执行合并策略 |
| `GET` | `/api/terms/graph` | 获取图数据 |
| `GET` | `/api/terms/ego_graph/<id>?depth=2` | 获取指定术语的 Ego Graph |
| `POST` | `/api/terms/<id>/link` | 关联两个术语 |
| `GET` | `/api/history` | 获取历史记录 |
| `POST` | `/api/history/rollback/<id>` | 回滚到指定历史点 |
| `GET` | `/api/export/<format>` | 导出（json/csv/markdown） |
| `GET/POST` | `/api/settings/llm` | 获取/保存 LLM 配置 |
| `POST` | `/api/global-hotkey` | 唤起全局搜索窗口 |

### 5.2 API 响应格式

```json
{
  "code": 0,
  "message": "success",
  "data": { ... }
}
```

错误时 `code != 0`，`message` 包含错误描述，`details` 包含技术细节（可选）。

### 5.3 导入接口详情

**POST `/api/terms/import`**

Request (multipart/form-data):
```
file: <PDF file>
merge_strategy: "append" | "override" | "new_variant" | "ask"  # 合并策略
```

Response:
```json
{
  "code": 0,
  "data": {
    "total_extracted": 12,
    "new_added": 8,
    "duplicates_skipped": 2,
    "conflicts": [
      {
        "existing_term_id": "uuid-xxx",
        "existing_term": "Neural Codec",
        "new_term": "Neural Codec Language Model",
        "type": "partial_duplicate"
      }
    ]
  }
}
```

---

## 6. 验收标准

### 6.1 功能验收

| 功能 | 验收条件 |
|------|---------|
| PDF 布局处理 | 能正确处理双栏 PDF，过滤 References 部分 |
| 分段 LLM 提取 | 长论文按 Section 分段提取，控制单次 Token 消耗 |
| 术语去重 | 精确重复自动跳过，部分重复弹出合并策略选择框 |
| 视角变体 | 同一术语的不同侧重点可切换查看 |
| 术语搜索 | 输入中/英文关键词，200ms 内返回相关结果 |
| 术语编辑 | 修改保存后，列表和详情页均反映最新数据 |
| 历史回滚 | 删除术语后，可回滚恢复到删除前状态 |
| 词汇关联 | 两个术语建立关联后，详情页显示双向链接，可跳转 |
| Ego Graph | 点击节点只显示二度关联以内节点，不出现 Hairball |
| 聚类可视化 | 同标签节点同色，区域边界清晰 |
| 导出 JSON | 导出文件可完整还原数据库 |
| 导出 CSV | 表格内容与网页端一致 |
| 导出 Markdown | 生成 Obsidian 兼容的 `.md` 文件，`[[关联]]` 语法保留 |
| LLM 配置 | 用户可添加/切换不同 provider 的配置 |
| 全局搜索 | 全局热键唤起搜索窗口，复制结果到剪贴板 |

### 6.2 非功能验收

| 指标 | 要求 |
|------|------|
| 首次加载时间 | < 2 秒 |
| 搜索响应时间 | < 200ms（本地 SQLite FTS） |
| 术语数量上限 | 支持至少 10,000 条术语无性能问题 |
| 全局热键 | 在任意应用前台均可触发响应 |
| 离线可用性 | 数据存储在本地，关闭网络后仍可查询已有数据 |

---

## 7. 开发计划

### Phase 1：核心框架（第 1 天）
- [ ] 项目初始化，目录结构建立
- [ ] Flask 后端骨架 + SQLite 数据库初始化（含建表脚本）
- [ ] 前端 HTML/CSS/JS 骨架（侧边栏 + 主内容区）
- [ ] 术语 CRUD API + 前端列表展示

### Phase 2：PDF 解析 + LLM（第 2 天）
- [ ] PDF 布局识别 + 参考文献过滤（pdfplumber）
- [ ] 分段提取策略实现
- [ ] LLM API 调用封装（支持所有 providers，含 DeepSeek）
- [ ] LLM 配置管理界面（增删改切换）

### Phase 3：去重 & 合并 + 历史（第 3 天）
- [ ] 术语去重检测（精确 + 模糊匹配）
- [ ] 合并策略选择弹窗（Append / Override / New Variant / Ask）
- [ ] 视角变体数据结构 + 详情页切换
- [ ] 历史记录表 + 回滚 API

### Phase 4：关联 & 可视化（第 4 天）
- [ ] 术语关联 API（双向链接 + [[term]] 语法解析）
- [ ] D3.js 力导向图（全局视图 + Ego Graph 视图）
- [ ] 聚类可视化（标签分区 + 弱关联过滤）
- [ ] 关联点击跳转

### Phase 5：导出 + 全局搜索（第 5 天）
- [ ] 三种格式导出功能
- [ ] 系统托盘图标 + 全局热键注册
- [ ] 悬浮搜索窗口页面
- [ ] 一键复制到剪贴板

### Phase 6：测试 & 优化（第 6-7 天）
- [ ] 完整流程测试
- [ ] Bug 修复
- [ ] README 编写 + 使用文档

---

## 8. 附录

### 8.1 LLM Prompt 模板

```
SYSTEM PROMPT:
你是一位专业的学术术语分析师，擅长从学术论文中提取高质量的术语和表达。
请从用户提供的论文文本中提取信息，保持学术严谨性。

分析要求：
1. 优先提取【研究背景】、【引言】、【结论】部分的术语（术语密度最高）
2. 识别并保留核心公式 LaTeX 作为术语定义的一部分
3. 过滤掉【参考文献】部分的术语（无新增语义信息）
4. 对同一术语在不同论文中的不同侧重点，记录为"视角变体"

USER PROMPT:
请分析以下论文文本，提取所有相关术语。

论文文本：
{extracted_text}

请返回纯 JSON，不要包含 markdown 代码块或其他解释文字。
```

### 8.2 去重检测算法

**标准化函数（用于去重匹配）：**
```python
def normalize_term(term: str) -> str:
    """标准化英文术语：小写 + 去除冠词/介词/连词"""
    stopwords = {'a', 'an', 'the', 'of', 'in', 'on', 'at', 'to', 'for', 'and', 'or'}
    words = term.lower().split()
    return ' '.join(w for w in words if w not in stopwords)

# 例: "A Neural Vocoder" → "neural vocoder"
# 例: "Neural Vocoder" → "neural vocoder"  （相同）
```

### 8.3 视角变体存储结构

```json
{
  "title_en": "Neural Codec",
  "views": [
    {
      "perspective": "从 TTS 生成角度",
      "definition": "A neural codec model that encodes speech into discrete tokens for synthesis.",
      "formula_latex": null,
      "examples": [
        "\"...CosyVoice 2 leverages a neural codec language model...\" (Du et al. 2024)"
      ],
      "collocations": ["neural codec model", "codec language model"],
      "source_paper": "CosyVoice 2 (Du et al. 2024)"
    },
    {
      "perspective": "从语音压缩角度",
      "definition": "A neural network-based audio codec that compresses speech signals.",
      "formula_latex": null,
      "examples": [
        "\"...the neural codec achieves 6.4x compression ratio...\""
      ],
      "collocations": ["neural codec encoding", "codec compression"],
      "source_paper": "DAC (Kumar et al. 2023)"
    }
  ]
}
```

### 8.4 全局热键配置

| 平台 | 快捷键 | 说明 |
|------|--------|------|
| Windows | `Ctrl+Shift+Space` | 唤起 TermBlast 搜索窗口 |
| macOS | `Cmd+Shift+Space` | 同上 |
| Linux | `Super+Shift+Space` | （备选） |

热键在 TermBlast 启动时自动注册，关闭时注销。

---

_本文档为 TermBlast 开发规格，若有变更需经用户确认后更新。_
_最后更新：2026-04-21_
