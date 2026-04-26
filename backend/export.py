"""
TermBlast - 导出模块
支持 JSON、CSV、Markdown 格式导出
"""
import json
import csv
import io
import zipfile
from datetime import datetime


def export_to_json(terms: list, include_links: bool = True) -> str:
    """
    导出为 JSON 格式
    可以完整还原数据库结构
    """
    from db import query

    result = {
        "export_time": datetime.now().isoformat(),
        "term_count": len(terms),
        "terms": terms
    }

    # 如果需要包含关联
    if include_links:
        links = query("term_links", "1=1")
        result["links"] = links

    return json.dumps(result, ensure_ascii=False, indent=2)


def export_to_csv(terms: list) -> str:
    """
    导出为 CSV 格式
    中文正常显示，添加 UTF-8 BOM 以兼容 Excel
    """
    output = io.StringIO()
    # 添加 UTF-8 BOM，让 Excel 正确识别编码
    output.write('\ufeff')
    writer = csv.writer(output, lineterminator='\n')

    # 写入表头
    writer.writerow([
        "英文术语",
        "中文翻译",
        "定义",
        "例句",
        "学术搭配",
        "同义词",
        "标签",
        "来源论文",
        "视角"
    ])

    # 写入数据
    for term in terms:
        # 解析 JSON 字段
        examples = _parse_json_field(term.get("examples", "[]"))
        collocations = _parse_json_field(term.get("collocations", "[]"))
        synonyms = _parse_json_field(term.get("synonyms", "[]"))
        tags = _parse_json_field(term.get("tags", "[]"))

        writer.writerow([
            term.get("title_en", ""),
            term.get("title_zh", ""),
            term.get("definition", ""),
            "; ".join(examples),
            "; ".join(collocations),
            "; ".join(synonyms),
            "; ".join(tags),
            term.get("source_paper", ""),
            term.get("perspective", "")
        ])

    return output.getvalue()


def export_to_markdown(terms: list) -> bytes:
    """
    导出为 Markdown ZIP 包
    每个术语一个 .md 文件
    [[related_term]] 语法保留（Obsidian 兼容）
    """
    from db import query

    # 获取所有关联，建立 term_name -> related_terms 映射
    links = query("term_links", "1=1")
    term_names = {t["id"]: t.get("title_en", "") for t in terms}

    # 构建关联映射
    related_map = {}  # term_id -> [related_term_names]
    for link in links:
        term_a_id = link["term_a_id"]
        term_b_id = link["term_b_id"]
        term_a = term_names.get(term_a_id, "")
        term_b = term_names.get(term_b_id, "")
        if term_a and term_b:
            if term_a_id not in related_map:
                related_map[term_a_id] = []
            if term_b_id not in related_map:
                related_map[term_b_id] = []
            related_map[term_a_id].append(term_b)
            related_map[term_b_id].append(term_a)

    # 创建 ZIP 文件
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for term in terms:
            # 解析 JSON 字段
            examples = _parse_json_field(term.get("examples", "[]"))
            collocations = _parse_json_field(term.get("collocations", "[]"))
            synonyms = _parse_json_field(term.get("synonyms", "[]"))
            tags = _parse_json_field(term.get("tags", "[]"))

            # 生成文件名
            title_en = term.get("title_en", "untitled")
            filename = f"{_sanitize_filename(title_en)}.md"

            # 构建 Markdown 内容
            content = _build_markdown(term, examples, collocations, synonyms, tags, related_map.get(term["id"], []))

            zip_file.writestr(filename, content.encode('utf-8'))

    return zip_buffer.getvalue()


def _parse_json_field(field):
    """解析 JSON 字段，返回列表"""
    if isinstance(field, list):
        return field
    if isinstance(field, str):
        try:
            return json.loads(field)
        except:
            return []
    return []


def _sanitize_filename(name: str) -> str:
    """sanitize 文件名，移除非法字符"""
    import re
    # 移除或替换非法字符
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    # 限制长度
    if len(name) > 100:
        name = name[:100]
    return name


def _build_markdown(term: dict, examples: list, collocations: list, synonyms: list, tags: list, related_terms: list) -> str:
    """构建单个术语的 Markdown 内容"""
    lines = []

    # 标题
    title_en = term.get("title_en", "")
    title_zh = term.get("title_zh", "")
    lines.append(f"# {title_en}")
    if title_zh:
        lines.append(f"**{title_zh}**")
    lines.append("")

    # 标签
    if tags:
        lines.append(f"**标签**: {', '.join(tags)}")
        lines.append("")

    # 定义
    definition = term.get("definition", "")
    if definition:
        lines.append(f"## 定义\n{definition}")
        lines.append("")

    # 公式
    formula = term.get("formula_latex", "")
    if formula:
        lines.append(f"## 公式\n```latex\n{formula}\n```")
        lines.append("")

    # 例句
    if examples:
        lines.append("## 例句")
        for ex in examples:
            lines.append(f"> {ex}")
        lines.append("")

    # 学术搭配
    if collocations:
        lines.append(f"## 学术搭配\n{', '.join(collocations)}")
        lines.append("")

    # 同义词
    if synonyms:
        lines.append(f"## 同义词\n{', '.join(synonyms)}")
        lines.append("")

    # 关联术语（Obsidian 兼容语法）
    if related_terms:
        lines.append("## 相关术语")
        for rt in related_terms:
            lines.append(f"- [[{rt}]]")
        lines.append("")

    # 来源
    source = term.get("source_paper", "")
    if source:
        lines.append(f"**来源**: {source}")

    # 视角
    perspective = term.get("perspective", "")
    if perspective:
        lines.append(f"**视角**: {perspective}")

    return "\n".join(lines)
