"""
TermBlast - 历史记录模块
操作快照 + 一键回滚
"""
import json
import uuid
from datetime import datetime
from typing import Optional, List, Dict


def save_snapshot(action_type: str, description: str, data_snapshot: dict = None) -> str:
    """
    保存操作快照到历史记录表

    参数:
    - action_type: 操作类型（IMPORT_PAPER, DELETE_TERM, MERGE_TERMS, UPDATE_TERM 等）
    - description: 描述性文字
    - data_snapshot: 操作前的完整数据快照

    返回: 历史记录 ID
    """
    from db import insert, get_all_terms

    record_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    # 如果没有提供快照，生成当前数据的快照
    if data_snapshot is None:
        result = get_all_terms(page_size=10000)
        data_snapshot = {
            "terms": result.get("items", []),
            "term_links": []
        }

    record = {
        "id": record_id,
        "action_type": action_type,
        "description": description,
        "snapshot": json.dumps(data_snapshot, ensure_ascii=False),
        "created_at": now,
        "is_rollback": 0
    }

    insert("history", record)
    return record_id


def get_history_list(limit: int = 100, offset: int = 0) -> List[Dict]:
    """
    获取历史记录列表

    返回:
    [{
        "id": "...",
        "action_type": "IMPORT_PAPER",
        "description": "导入了论文 xxx.pdf",
        "created_at": "2024-01-01T12:00:00",
        "is_rollback": 0
    }, ...]
    """
    from db import get_db_connection

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, action_type, description, created_at, is_rollback
        FROM history
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    """, [limit, offset])

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_history_detail(history_id: str) -> Optional[Dict]:
    """
    获取历史记录详情

    返回:
    {
        "id": "...",
        "action_type": "...",
        "description": "...",
        "snapshot": {...},
        "created_at": "...",
        "is_rollback": 0
    }
    """
    from db import get_db_connection

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, action_type, description, snapshot, created_at, is_rollback
        FROM history
        WHERE id = ?
    """, [history_id])

    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    result = dict(row)
    if result.get("snapshot"):
        try:
            result["snapshot"] = json.loads(result["snapshot"])
        except:
            result["snapshot"] = {}
    return result


def rollback(history_id: str) -> tuple:
    """
    回滚到指定历史点

    1. 获取历史快照
    2. 清空当前 terms 和 term_links 表
    3. 从快照恢复数据
    4. 标记该历史记录为回滚操作
    5. 保存回滚前的状态为新的历史记录

    返回: (success, message)
    """
    from db import get_db_connection, get_all_terms

    # 先保存当前状态（作为回滚前的快照）
    current_snapshot = {
        "terms": get_all_terms(page_size=10000).get("items", []),
        "term_links": []
    }
    save_snapshot("ROLLBACK", f"回滚到 {history_id}", current_snapshot)

    # 获取历史快照
    history = get_history_detail(history_id)
    if not history:
        return False, "历史记录不存在"

    snapshot = history.get("snapshot", {})
    terms_data = snapshot.get("terms", [])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 先硬删除所有软删除的术语（确保回滚时没有ID冲突）
        cursor.execute("DELETE FROM terms WHERE deleted_at IS NOT NULL")

        # 恢复快照中的术语
        for term in terms_data:
            # 移除 rowid 字段
            term_clean = {k: v for k, v in term.items() if k != "rowid"}
            term_clean["updated_at"] = datetime.now().isoformat()

            # 解析 JSON 字段
            for field in ["examples", "collocations", "synonyms", "tags", "views"]:
                if field in term_clean and isinstance(term_clean[field], str):
                    try:
                        term_clean[field] = json.dumps(json.loads(term_clean[field]), ensure_ascii=False)
                    except:
                        term_clean[field] = json.dumps([], ensure_ascii=False)

            # 使用 INSERT OR REPLACE 来处理可能的 ID 冲突
            cursor.execute("""
                INSERT OR REPLACE INTO terms (id, title_en, title_zh, definition, formula_latex,
                                   examples, collocations, synonyms, tags, source_paper,
                                   perspective, views, created_at, updated_at, deleted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                term_clean.get("id", str(uuid.uuid4())),
                term_clean.get("title_en", ""),
                term_clean.get("title_zh", ""),
                term_clean.get("definition", ""),
                term_clean.get("formula_latex"),
                term_clean.get("examples", "[]"),
                term_clean.get("collocations", "[]"),
                term_clean.get("synonyms", "[]"),
                term_clean.get("tags", "[]"),
                term_clean.get("source_paper", ""),
                term_clean.get("perspective", ""),
                term_clean.get("views", "[]"),
                term_clean.get("created_at", datetime.now().isoformat()),
                term_clean.get("updated_at", datetime.now().isoformat()),
                None  # deleted_at = None，表示恢复
            ])

        conn.commit()
        conn.close()

        # 标记该历史记录为回滚操作
        from db import get_db_connection as db_get_conn
        conn2 = db_get_conn()
        cursor2 = conn2.cursor()
        cursor2.execute("UPDATE history SET is_rollback = 1 WHERE id = ?", [history_id])
        conn2.commit()
        conn2.close()

        return True, f"成功回滚到 {history['created_at']}"

    except Exception as e:
        conn.rollback()
        conn.close()
        return False, f"回滚失败: {str(e)}"


def record_delete_term(term_data: dict) -> str:
    """记录删除术语操作"""
    return save_snapshot(
        "DELETE_TERM",
        f"删除了术语: {term_data.get('title_en', '未知')}",
        {"terms": [term_data]}
    )


def record_import_paper(paper_name: str, stats: dict) -> str:
    """记录导入论文操作"""
    description = f"导入了论文: {paper_name}"
    if stats.get("new_added", 0) > 0:
        description += f"，新增 {stats['new_added']} 条术语"
    if stats.get("duplicates_skipped", 0) > 0:
        description += f"，跳过 {stats['duplicates_skipped']} 条重复"
    return save_snapshot("IMPORT_PAPER", description)


def record_merge_terms(existing_term: dict, new_term: dict, strategy: str) -> str:
    """记录合并术语操作"""
    description = f"合并术语: {existing_term.get('title_en')} + {new_term.get('title_en')}，策略: {strategy}"
    return save_snapshot(
        "MERGE_TERMS",
        description,
        {"terms": [existing_term, new_term]}
    )


if __name__ == "__main__":
    # 测试
    from db import init_database, get_all_terms

    init_database()

    # 测试保存快照
    snapshot_id = save_snapshot("TEST", "测试操作", {"test": "data"})
    print(f"Saved snapshot: {snapshot_id}")

    # 测试获取列表
    history_list = get_history_list()
    print(f"History list: {len(history_list)} items")

    # 测试获取详情
    if history_list:
        detail = get_history_detail(history_list[0]["id"])
        print(f"History detail: {detail['action_type']}")