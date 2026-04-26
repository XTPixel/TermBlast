"""
TermBlast - PDF 文本预处理模块
学术论文深度优化：布局识别 + 分段提取 + 参考文献过滤
"""
import re
import pdfplumber
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def extract_paper_text(pdf_path: str) -> dict:
    """
    提取论文文本，支持双栏布局识别和参考文献过滤

    返回结构化文本分段：
    {
        "title": "...",
        "abstract": "...",
        "sections": {...},
        "filtered_text": "...",    # 过滤后的完整文本
        "priority_segments": ["abstract", "introduction", "conclusion"]
    }
    """
    with pdfplumber.open(pdf_path) as pdf:
        pages_text = []
        page_count = len(pdf.pages)

        for i, page in enumerate(pdf.pages):
            page_data = _extract_page_with_layout(page, i, page_count)
            pages_text.append(page_data)

        # 合并所有页面文本
        full_text = "\n\n".join([p["text"] for p in pages_text])

        # 检测标题（通常是第一行或第一个大字号文本）
        title = _extract_title(pages_text)

        # 提取摘要
        abstract = _extract_abstract(pages_text)

        # 按章节分割
        sections = _split_into_sections(pages_text)

        # 过滤参考文献
        filtered_text = _filter_references(full_text)

        # 识别优先级段落
        priority_segments = _identify_priority_segments(sections, abstract)

        return {
            "title": title,
            "abstract": abstract,
            "sections": sections,
            "filtered_text": filtered_text,
            "priority_segments": priority_segments,
            "page_count": page_count
        }


def _extract_page_with_layout(page, page_num: int, total_pages: int) -> dict:
    """
    提取单页文本，识别布局（单栏/双栏）
    """
    text = page.extract_text()

    if not text:
        return {"text": "", "layout": "unknown", "page_num": page_num}

    # 检测双栏布局
    # 方法：通过检查文本的 x 坐标分布
    chars = page.chars
    if chars:
        x_coords = [c["x0"] for c in chars]
        x_range = max(x_coords) - min(x_coords)
        page_width = page.width

        # 如果文本宽度占页面宽度不到 60%，可能是双栏
        if x_range < page_width * 0.6:
            layout = "double_column"
        elif x_range < page_width * 0.8:
            layout = "mixed"
        else:
            layout = "single_column"
    else:
        layout = "unknown"

    # 处理跨栏大表格和大公式
    processed_text = _process_page_elements(page, text, layout)

    return {
        "text": processed_text,
        "layout": layout,
        "page_num": page_num
    }


def _process_page_elements(page, text: str, layout: str) -> str:
    """
    处理跨栏表格和公式
    """
    # 提取表格
    tables = page.extract_tables()

    processed_text = text

    # 标记表格位置
    for idx, table in enumerate(tables if tables else []):
        # 检查表格是否跨栏（表格高度 > 页高 × 0.6）
        if table:
            table_str = f"[TABLE_{idx}_START]\n{str(table)}\n[TABLE_{idx}_END]"
            # 这里简单处理，实际可以更精细
            processed_text += f"\n{table_str}\n"

    return processed_text


def _extract_title(pages_text: List[dict]) -> str:
    """提取论文标题"""
    if not pages_text:
        return ""

    first_page_text = pages_text[0]["text"]
    lines = first_page_text.split("\n")

    # 标题通常是第一行或第二行，且较短
    for line in lines[:5]:
        line = line.strip()
        if len(line) > 5 and len(line) < 200:
            # 排除明显的作者信息和期刊信息
            if not any(kw in line.lower() for kw in ["author", "university", "department", "email", "©", "2024", "2025"]):
                return line

    return lines[0] if lines else ""


def _extract_abstract(pages_text: List[dict]) -> str:
    """提取摘要部分"""
    full_text = "\n".join([p["text"] for p in pages_text])

    # 多种摘要标记方式
    abstract_patterns = [
        r"abstract[:\s]*(.*?)(?=\n\n|introduction|keywords|\d+\. )",
        r"摘要[:\s]*(.*?)(?=关键词|引言|\d+\. )",
        r"summary[:\s]*(.*?)(?=introduction|keywords|\d+\. )",
    ]

    for pattern in abstract_patterns:
        match = re.search(pattern, full_text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()

    return ""


def _split_into_sections(pages_text: List[dict]) -> Dict[str, str]:
    """
    将论文分割成不同章节
    """
    full_text = "\n".join([p["text"] for p in pages_text])

    sections = {}

    # 常见章节标题模式
    section_patterns = [
        (r"1\.\s*(?:introduction|Introduction|引言)", "1. Introduction"),
        (r"2\.\s*(?:related\s*work|Related\s*Work|相关工作)", "2. Related Work"),
        (r"3\.\s*(?:background|Background|背景)", "3. Background"),
        (r"4\.\s*(?:method|Method|方法|methodology|Methodology)", "4. Method"),
        (r"5\.\s*(?:experiment|Experiment|实验|results|Results)", "5. Experiments"),
        (r"6\.\s*(?:conclusion|Conclusion|结论)", "6. Conclusion"),
        (r"references|References|参考文献", "References"),
    ]

    # 简化处理：按数字或关键词分割
    lines = full_text.split("\n")
    current_section = "Preamble"
    current_content = []

    section_keywords = ["1. ", "2. ", "3. ", "4. ", "5. ", "6. ", "7. ", "8. "]

    for line in lines:
        line_stripped = line.strip()

        # 检测新章节开始
        is_new_section = False
        for kw in section_keywords:
            if line_stripped.startswith(kw):
                # 保存上一个章节
                if current_content:
                    sections[current_section] = "\n".join(current_content)
                current_section = line_stripped[:50]
                current_content = []
                is_new_section = True
                break

        if not is_new_section:
            current_content.append(line)

    # 保存最后一个章节
    if current_content:
        sections[current_section] = "\n".join(current_content)

    return sections


def _filter_references(text: str) -> str:
    """
    过滤参考文献部分
    """
    # 参考文献开始标记
    ref_start_patterns = [
        r"references?\s*[\n:]",
        r"参考文献\s*[\n:]",
        r"bibliography\s*[\n:]",
        r"acknowledgement?s?\s*[\n:]",
        r"appendix\s*[\n:]",
    ]

    filtered_text = text
    for pattern in ref_start_patterns:
        match = re.search(pattern, filtered_text, re.IGNORECASE)
        if match:
            # 保留参考文献之前的内容
            filtered_text = filtered_text[:match.start()]
            break

    return filtered_text


def _identify_priority_segments(sections: Dict[str, str], abstract: str) -> List[str]:
    """
    识别优先级段落（术语密度最高的部分）
    """
    priority = []

    # 摘要优先
    if abstract:
        priority.append("abstract")

    # 引言通常术语密度高
    for key in sections:
        if "introduction" in key.lower() or "引言" in key:
            priority.append(key)
            break

    # 前几个章节
    count = 0
    for key in sorted(sections.keys()):
        if count >= 3:
            break
        if key.lower() not in ["preamble", "references"]:
            priority.append(key)
            count += 1

    # 结论
    for key in sections:
        if "conclusion" in key.lower() or "结论" in key:
            priority.append(key)
            break

    return priority


def get_priority_text(paper_data: dict, max_tokens: int = 6000) -> str:
    """
    获取优先级文本，用于 LLM 分析

    按优先级拼接文本，控制总 token 数
    """
    texts = []
    total_chars = 0
    max_chars = max_tokens * 3  # 粗略估算：1 token ≈ 3-4 字符

    # 按优先级添加文本
    priority_keys = paper_data.get("priority_segments", [])

    # 先添加摘要
    if paper_data.get("abstract"):
        abstract = paper_data["abstract"]
        abstract_len = len(abstract)
        if total_chars + abstract_len < max_chars:
            texts.append(f"[Abstract]\n{abstract}")
            total_chars += abstract_len

    # 添加各章节
    sections = paper_data.get("sections", {})
    for key in priority_keys:
        if key in sections and key not in ["abstract", "Preamble", "References"]:
            section_text = sections[key]
            section_len = len(section_text)
            # 预留一些空间给其他内容
            if total_chars + section_len < max_chars * 0.8:
                texts.append(f"[{key}]\n{section_text}")
                total_chars += section_len

    # 如果还没超过限制，添加其他内容
    remaining_chars = max_chars - total_chars
    for key, text in sections.items():
        if key not in priority_keys and key not in ["Preamble", "References"]:
            if remaining_chars > 500:  # 至少还有500字符空间
                # 截断文本
                truncated = text[:remaining_chars]
                texts.append(f"[{key}]\n{truncated}")
                remaining_chars -= len(truncated)

    return "\n\n".join(texts)


def estimate_tokens(text: str) -> int:
    """
    估算 token 数量
    - 中文：1 token ≈ 1.5 字符
    - 英文：1 token ≈ 0.75 词
    """
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    english_words = len(re.findall(r'[a-zA-Z]+', text))
    other = len(text) - chinese_chars - english_words

    return int(chinese_chars / 1.5 + english_words / 0.75 + other / 2)


if __name__ == "__main__":
    # 测试
    import sys
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        result = extract_paper_text(pdf_path)
        print(f"Title: {result['title'][:100]}")
        print(f"Priority segments: {result['priority_segments']}")
        print(f"Filtered text length: {len(result['filtered_text'])}")
        print(f"Estimated tokens: {estimate_tokens(result['filtered_text'])}")