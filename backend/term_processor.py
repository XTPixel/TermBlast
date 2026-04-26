"""
TermBlast - 术语处理模块
去重检测 + 合并策略 + 术语关联
"""
import unicodedata
import re
from typing import List, Dict, Optional, Tuple


def normalize_term(term: str) -> str:
    """
    标准化：小写 + 去除停用词
    用于精确匹配检测
    """
    stopwords = {'a', 'an', 'the', 'of', 'in', 'on', 'at', 'to', 'for', 'and', 'or'}
    words = term.lower().split()
    return ' '.join(w for w in words if w not in stopwords)


def normalize_for_comparison(term: str) -> str:
    """
    深度标准化：用于模糊匹配检测全称/缩写关联
    - 去除所有空格和连字符
    - 元音字母去除（Levenshtein 前置处理）
    示例: "FFT" -> "fft", "Fast.Fourier.Transform" -> "fstfrtrnsfrm"
    """
    term = term.lower().replace(" ", "").replace("-", "").replace(".", "")
    vowels = 'aeiou'
    return ''.join(c for c in unicodedata.normalize('NFKD', term)
                   if c not in vowels and c.isascii())


def detect_duplicates(new_term_en: str, all_terms: list) -> List[Dict]:
    """
    检测疑似重复术语

    返回疑似重复列表，每项包含：
    - existing_term_id
    - existing_term title_en
    - new_term
    - match_type: 'exact' | 'partial' | 'abbreviation' | 'view_variant'
    - existing_source
    """
    duplicates = []
    new_norm = normalize_term(new_term_en)
    new_deep = normalize_for_comparison(new_term_en)

    for term in all_terms:
        existing_en = term.get("title_en", "")
        if not existing_en:
            continue

        existing_norm = normalize_term(existing_en)
        existing_deep = normalize_for_comparison(existing_en)

        match_type = None

        # 1. 精确匹配（忽略大小写）
        if new_norm == existing_norm:
            match_type = "exact"

        # 2. 部分匹配（A 包含 B 或 B 包含 A）
        elif new_norm in existing_norm or existing_norm in new_norm:
            match_type = "partial"

        # 3. 缩写/全称匹配
        elif new_deep == existing_deep and new_deep:
            match_type = "abbreviation"

        # 4. 视角差异（同一术语，不同 perspective）
        # 这个在合并时处理

        if match_type:
            duplicates.append({
                "existing_term_id": term["id"],
                "existing_term": existing_en,
                "existing_term_zh": term.get("title_zh", ""),
                "existing_source": term.get("source_paper", ""),
                "existing_perspective": term.get("perspective", ""),
                "existing_views": term.get("views", "[]"),
                "new_term": new_term_en,
                "match_type": match_type
            })

    return duplicates


def merge_terms(existing_id: str, new_term_data: Dict, strategy: str, all_terms: list) -> Tuple[bool, str]:
    """
    执行合并策略

    参数:
    - existing_id: 现有术语 ID
    - new_term_data: 新术语数据
    - strategy: 'append' | 'override' | 'new_variant' | 'skip'
    - all_terms: 所有术语列表（用于查找 existing）

    返回: (success, message)
    """
    from db import update, query, insert
    import json
    from datetime import datetime
    import uuid

    # 查找现有术语
    existing_list = [t for t in all_terms if t["id"] == existing_id]
    if not existing_list:
        return False, "找不到现有术语"

    existing = existing_list[0]

    if strategy == "append":
        # 追加模式：新例句追加到现有术语，不覆盖定义
        existing_examples = json.loads(existing.get("examples", "[]"))
        existing_collocations = json.loads(existing.get("collocations", "[]"))
        existing_synonyms = json.loads(existing.get("synonyms", []))

        new_examples = new_term_data.get("examples", [])
        new_collocations = new_term_data.get("collocations", [])
        new_synonyms = new_term_data.get("synonyms", [])

        # 合并去重
        all_examples = list(set(existing_examples + new_examples))
        all_collocations = list(set(existing_collocations + new_collocations))
        all_synonyms = list(set(existing_synonyms + new_synonyms))

        update_fields = {
            "examples": json.dumps(all_examples, ensure_ascii=False),
            "collocations": json.dumps(all_collocations, ensure_ascii=False),
            "synonyms": json.dumps(all_synonyms, ensure_ascii=False)
        }

        # 如果新术语有 perspective，追加到现有视角
        new_perspective = new_term_data.get("perspective", "")
        if new_perspective:
            views = json.loads(existing.get("views", "[]"))
            views.append({
                "perspective": new_perspective,
                "definition": new_term_data.get("definition", ""),
                "examples": new_examples,
                "collocations": new_collocations,
                "source_paper": new_term_data.get("source_paper", "")
            })
            update_fields["views"] = json.dumps(views, ensure_ascii=False)

        update("terms", existing_id, update_fields)
        return True, "追加成功"

    elif strategy == "override":
        # 覆盖模式：用新定义覆盖旧定义
        update_fields = {
            "definition": new_term_data.get("definition", ""),
            "title_zh": new_term_data.get("title_zh", ""),
            "perspective": new_term_data.get("perspective", ""),
            "formula_latex": new_term_data.get("formula_latex", "")
        }

        # 追加例句
        existing_examples = json.loads(existing.get("examples", "[]"))
        new_examples = new_term_data.get("examples", [])
        all_examples = list(set(existing_examples + new_examples))
        update_fields["examples"] = json.dumps(all_examples, ensure_ascii=False)

        update("terms", existing_id, update_fields)
        return True, "覆盖成功"

    elif strategy == "new_variant":
        # 新建变体模式
        views = json.loads(existing.get("views", "[]"))

        # 添加现有术语为一个视角
        if not views:
            views.append({
                "perspective": existing.get("perspective", "原始视角"),
                "definition": existing.get("definition", ""),
                "examples": json.loads(existing.get("examples", "[]")),
                "collocations": json.loads(existing.get("collocations", "[]")),
                "source_paper": existing.get("source_paper", "")
            })

        # 添加新术语为新视角
        views.append({
            "perspective": new_term_data.get("perspective", "新视角"),
            "definition": new_term_data.get("definition", ""),
            "examples": new_term_data.get("examples", []),
            "collocations": new_term_data.get("collocations", []),
            "source_paper": new_term_data.get("source_paper", "")
        })

        update_fields = {
            "views": json.dumps(views, ensure_ascii=False),
            "definition": f"[多视角术语] - 当前显示: {new_term_data.get('perspective', '新视角')}"
        }
        update("terms", existing_id, update_fields)
        return True, "新建变体成功"

    elif strategy == "skip":
        return True, "已跳过"

    return False, "未知策略"


def get_related_terms(term_id: str) -> List[Dict]:
    """获取术语的所有关联"""
    from db import query

    links = query("term_links", "term_a_id = ? OR term_b_id = ?", [term_id, term_id])

    related = []
    for link in links:
        related_id = link["term_a_id"] if link["term_b_id"] == term_id else link["term_b_id"]
        related_terms = query("terms", "id = ? AND deleted_at IS NULL", [related_id])
        if related_terms:
            related.append({
                "id": related_id,
                "title_en": related_terms[0]["title_en"],
                "title_zh": related_terms[0].get("title_zh", ""),
                "link_type": link.get("link_type", "related"),
                "weight": link.get("weight", 1)
            })

    return related


def link_terms(term_a_id: str, term_b_id: str, link_type: str = "related") -> Tuple[bool, str]:
    """关联两个术语"""
    from db import insert, query
    import uuid
    from datetime import datetime

    if term_a_id == term_b_id:
        return False, "不能关联自身"

    # 检查是否已存在关联
    existing = query("term_links",
                     "(term_a_id = ? AND term_b_id = ?) OR (term_a_id = ? AND term_b_id = ?)",
                     [term_a_id, term_b_id, term_b_id, term_a_id])

    if existing:
        # 增加权重
        link = existing[0]
        new_weight = link.get("weight", 1) + 1
        from db import update, get_db_connection
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE term_links SET weight = ? WHERE id = ?", [new_weight, link["id"]])
        conn.commit()
        conn.close()
        return True, "关联已存在，权重+1"

    # 创建双向关联
    link_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    # 关联 A -> B
    insert("term_links", {
        "id": link_id,
        "term_a_id": term_a_id,
        "term_b_id": term_b_id,
        "link_type": link_type,
        "weight": 1,
        "created_at": now
    })

    return True, "关联成功"


def unlink_terms(term_a_id: str, term_b_id: str) -> Tuple[bool, str]:
    """解除两个术语的关联"""
    from db import get_db_connection

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM term_links
        WHERE (term_a_id = ? AND term_b_id = ?) OR (term_a_id = ? AND term_b_id = ?)
    """, [term_a_id, term_b_id, term_b_id, term_a_id])

    conn.commit()
    affected = cursor.rowcount
    conn.close()

    if affected > 0:
        return True, "解除关联成功"
    return False, "关联不存在"


def migrate_links_after_merge(source_id: str, target_id: str):
    """
    合并术语后，迁移关联关系
    将指向源术语的关联重指向目标术语
    """
    from db import get_db_connection

    conn = get_db_connection()
    cursor = conn.cursor()

    # 更新所有指向 source_id 的关联到 target_id
    # 避免创建重复关联
    cursor.execute("""
        UPDATE OR IGNORE term_links
        SET term_a_id = ?
        WHERE term_a_id = ? AND term_b_id != ?
    """, [target_id, source_id, target_id])

    cursor.execute("""
        UPDATE OR IGNORE term_links
        SET term_b_id = ?
        WHERE term_b_id = ? AND term_a_id != ?
    """, [target_id, source_id, target_id])

    # 删除可能产生冲突的重复关联
    cursor.execute("""
        DELETE FROM term_links
        WHERE (term_a_id = ? AND term_b_id = ?) OR (term_a_id = ? AND term_b_id = ?)
    """, [source_id, target_id, target_id, source_id])

    # 删除剩余的指向已合并术语的关联
    cursor.execute("""
        DELETE FROM term_links
        WHERE term_a_id = ? OR term_b_id = ?
    """, [source_id, source_id])

    conn.commit()
    conn.close()


def get_graph_data(min_weight: int = 2) -> Dict:
    """
    获取全局图数据

    降噪策略：
    1. weight < min_weight 的边过滤（弱关联过滤）
    2. 孤立节点（无任何关联）不显示

    返回格式：
    {
        "nodes": [{"id": "uuid", "title_en": "...", "title_zh": "...", "tags": [...], "link_count": 5}, ...],
        "links": [{"source": "uuid-a", "target": "uuid-b", "weight": 3, "type": "related"}, ...]
    }
    """
    from db import query

    # 获取所有未删除的术语
    terms = query("terms", "deleted_at IS NULL", order_by="title_en")
    term_ids = {t["id"] for t in terms}

    # 构建 term_id -> term 映射
    term_map = {t["id"]: t for t in terms}

    # 获取所有关联（过滤弱关联）
    all_links = query("term_links", "weight >= ?", [min_weight])

    # 统计每个术语的连接数
    link_count = {}
    nodes_data = []

    for term in terms:
        tid = term["id"]
        # 统计连接数
        count = sum(1 for link in all_links
                    if link["term_a_id"] == tid or link["term_b_id"] == tid)
        link_count[tid] = count

        # 解析 JSON 字段
        import json
        try:
            tags = json.loads(term.get("tags", "[]"))
        except:
            tags = []

        nodes_data.append({
            "id": tid,
            "title_en": term.get("title_en", ""),
            "title_zh": term.get("title_zh", ""),
            "tags": tags,
            "link_count": count
        })

    # 过滤孤立节点（没有任何关联的节点）
    linked_term_ids = set()
    links_data = []

    for link in all_links:
        source = link["term_a_id"]
        target = link["term_b_id"]

        # 只包含两边都在 term_ids 中的关联
        if source in term_ids and target in term_ids:
            links_data.append({
                "source": source,
                "target": target,
                "weight": link.get("weight", 1),
                "type": link.get("link_type", "related")
            })
            linked_term_ids.add(source)
            linked_term_ids.add(target)

    # 只返回有连接的节点
    nodes_data = [n for n in nodes_data if n["id"] in linked_term_ids]

    return {
        "nodes": nodes_data,
        "links": links_data
    }


def get_ego_graph_data(term_id: str, depth: int = 1) -> Dict:
    """
    获取指定术语的 Ego Graph

    depth=1: 只显示该术语及其一级关联
    depth=2: 额外显示二级关联（二级节点用虚线标记）

    返回格式：
    {
        "nodes": [...],
        "links": [...],
        "root_id": "uuid"
    }
    """
    from db import get_db_connection

    if depth < 1:
        depth = 1
    if depth > 3:
        depth = 3  # 限制最大深度

    conn = get_db_connection()
    cursor = conn.cursor()

    # 获取术语本身
    cursor.execute("SELECT rowid, * FROM terms WHERE id = ? AND deleted_at IS NULL", (term_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return {"nodes": [], "links": [], "root_id": term_id}

    term = dict(row)
    import json
    try:
        tags = json.loads(term.get("tags", "[]"))
    except:
        tags = []

    # BFS 获取指定深度内的所有术语
    visited = {term_id: 0}
    to_visit = [term_id]
    levels = {term_id: 0}  # 0 = root, 1 = 一级, 2 = 二级

    while to_visit:
        current = to_visit.pop(0)
        current_level = levels[current]

        if current_level >= depth:
            continue

        # 查找当前术语的关联
        cursor.execute("""
            SELECT term_a_id, term_b_id, link_type, weight
            FROM term_links
            WHERE term_a_id = ? OR term_b_id = ?
        """, (current, current))

        for link_row in cursor.fetchall():
            neighbor = link_row["term_a_id"] if link_row["term_b_id"] == current else link_row["term_b_id"]
            if neighbor not in visited:
                visited[neighbor] = current_level + 1
                levels[neighbor] = current_level + 1
                to_visit.append(neighbor)

    # 获取所有相关术语的信息
    if not visited:
        conn.close()
        return {"nodes": [], "links": [], "root_id": term_id}

    placeholders = ",".join("?" * len(visited))
    cursor.execute(f"""
        SELECT rowid, * FROM terms
        WHERE id IN ({placeholders}) AND deleted_at IS NULL
    """, list(visited.keys()))

    nodes_data = []
    term_map = {}

    for row in cursor.fetchall():
        term = dict(row)
        tid = term["id"]
        term_map[tid] = term

        try:
            tags = json.loads(term.get("tags", "[]"))
        except:
            tags = []

        nodes_data.append({
            "id": tid,
            "title_en": term.get("title_en", ""),
            "title_zh": term.get("title_zh", ""),
            "tags": tags,
            "level": levels.get(tid, 0)  # 0=root, 1=一级, 2=二级
        })

    # 获取所有相关联
    cursor.execute(f"""
        SELECT term_a_id, term_b_id, link_type, weight
        FROM term_links
        WHERE term_a_id IN ({placeholders}) AND term_b_id IN ({placeholders})
    """, list(visited.keys()) * 2)

    links_data = []
    for link_row in cursor.fetchall():
        link = dict(link_row)
        source = link["term_a_id"]
        target = link["term_b_id"]
        # 只包含在 visited 中的关联
        if source in visited and target in visited:
            links_data.append({
                "source": source,
                "target": target,
                "weight": link.get("weight", 1),
                "type": link.get("link_type", "related"),
                "level": max(levels.get(source, 0), levels.get(target, 0))
            })

    conn.close()

    return {
        "nodes": nodes_data,
        "links": links_data,
        "root_id": term_id
    }


if __name__ == "__main__":
    # 测试去重检测
    test_terms = [
        {"id": "1", "title_en": "Neural Codec", "title_zh": "神经编解码"},
        {"id": "2", "title_en": "FFT", "title_zh": "快速傅里叶变换"},
        {"id": "3", "title_en": "Fast Fourier Transform", "title_zh": "快速傅里叶变换"},
    ]

    # 测试精确匹配
    result = detect_duplicates("Neural Codec", test_terms)
    print("Test 1 (exact match):", result)

    # 测试缩写匹配
    result = detect_duplicates("Fast Fourier Transform", test_terms)
    print("Test 2 (abbreviation):", result)

    # 测试部分匹配
    result = detect_duplicates("Codec Model", test_terms)
    print("Test 3 (partial):", result)