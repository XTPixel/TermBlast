"""
TermBlast - 数据库模块
SQLite 数据库操作封装
"""
import sqlite3
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List

DATABASE_PATH = Path(__file__).parent.parent / "data" / "vocab.db"


def get_db_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """初始化数据库，创建所有表"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 术语表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS terms (
            id TEXT PRIMARY KEY,
            title_en TEXT NOT NULL,
            title_zh TEXT,
            definition TEXT,
            formula_latex TEXT,
            examples TEXT,
            collocations TEXT,
            synonyms TEXT,
            tags TEXT,
            source_paper TEXT,
            perspective TEXT,
            views TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            deleted_at TEXT
        )
    """)

    # 术语关联表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS term_links (
            id TEXT PRIMARY KEY,
            term_a_id TEXT NOT NULL,
            term_b_id TEXT NOT NULL,
            link_type TEXT DEFAULT 'related',
            weight INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            FOREIGN KEY (term_a_id) REFERENCES terms(id),
            FOREIGN KEY (term_b_id) REFERENCES terms(id)
        )
    """)

    # 历史记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id TEXT PRIMARY KEY,
            action_type TEXT NOT NULL,
            description TEXT NOT NULL,
            snapshot TEXT,
            created_at TEXT NOT NULL,
            is_rollback INTEGER DEFAULT 0
        )
    """)

    # LLM 配置表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS llm_config (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            provider TEXT NOT NULL,
            api_key TEXT,
            base_url TEXT,
            model TEXT,
            extra_params TEXT,
            is_active INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    # 去重记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dedup_cache (
            id TEXT PRIMARY KEY,
            paper_hash TEXT NOT NULL,
            term_en_norm TEXT NOT NULL,
            term_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # 全文搜索索引
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS terms_fts USING fts5(
            title_en, title_zh, definition, examples, collocations, tags,
            content='terms',
            content_rowid='rowid'
        )
    """)

    conn.commit()
    conn.close()


def insert(table: str, data: dict) -> str:
    """插入数据，返回ID"""
    if "id" not in data:
        data["id"] = str(uuid.uuid4())

    conn = get_db_connection()
    cursor = conn.cursor()

    columns = list(data.keys())
    placeholders = ["?" for _ in columns]
    values = [json.dumps(v) if isinstance(v, (list, dict)) else v for v in data.values()]

    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
    cursor.execute(sql, values)
    conn.commit()

    # 同步 FTS 索引
    if table == "terms":
        sync_fts_index(cursor.lastrowid, data)

    conn.close()
    return data["id"]


def update(table: str, id: str, data: dict) -> bool:
    """更新数据"""
    conn = get_db_connection()
    cursor = conn.cursor()

    data["updated_at"] = datetime.now().isoformat()

    # 处理嵌套数据结构
    def serialize_value(v):
        if isinstance(v, (list, dict)):
            return json.dumps(v)
        return v

    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    values = [serialize_value(v) for v in data.values()] + [id]

    sql = f"UPDATE {table} SET {set_clause} WHERE id = ?"
    cursor.execute(sql, values)
    conn.commit()

    # 同步 FTS 索引
    if table == "terms":
        term = query("terms", "id=?", [id])
        if term:
            sync_fts_index(term[0]["rowid"], dict(term[0]))

    conn.close()
    return cursor.rowcount > 0


def query(table: str, where: str, args: list = None, order_by: str = None, limit: int = None, offset: int = None):
    """查询数据"""
    conn = get_db_connection()
    cursor = conn.cursor()

    sql = f"SELECT rowid, * FROM {table} WHERE {where}"
    if order_by:
        sql += f" ORDER BY {order_by}"
    if limit:
        sql += f" LIMIT {limit}"
    if offset:
        sql += f" OFFSET {offset}"

    cursor.execute(sql, args or [])
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def delete(table: str, id: str, soft: bool = True) -> bool:
    """删除数据（软删除或硬删除）"""
    conn = get_db_connection()
    cursor = conn.cursor()

    if soft and table == "terms":
        # 软删除：设置 deleted_at
        sql = f"UPDATE {table} SET deleted_at = ? WHERE id = ?"
        cursor.execute(sql, [datetime.now().isoformat(), id])
    else:
        sql = f"DELETE FROM {table} WHERE id = ?"
        cursor.execute(sql, [id])

    conn.commit()
    conn.close()
    return cursor.rowcount > 0


def sync_fts_index(rowid: int, data: dict):
    """同步 FTS 索引"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 先删除可能存在的旧索引（容错处理）
        try:
            cursor.execute("DELETE FROM terms_fts WHERE rowid = ?", [rowid])
        except:
            pass  # 忽略删除错误

        # 插入新索引
        title_en = data.get("title_en", "") or ""
        title_zh = data.get("title_zh", "") or ""
        definition = data.get("definition", "") or ""

        # 处理可能已经是 JSON 字符串的字段
        examples = data.get("examples", [])
        if isinstance(examples, str):
            try:
                examples = json.loads(examples)
            except:
                examples = []
        examples = " ".join(examples) if isinstance(examples, list) else str(examples)

        collocations = data.get("collocations", [])
        if isinstance(collocations, str):
            try:
                collocations = json.loads(collocations)
            except:
                collocations = []
        collocations = " ".join(collocations) if isinstance(collocations, list) else str(collocations)

        tags = data.get("tags", [])
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except:
                tags = []
        tags = " ".join(tags) if isinstance(tags, list) else str(tags)

        cursor.execute("""
            INSERT INTO terms_fts (rowid, title_en, title_zh, definition, examples, collocations, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [rowid, title_en, title_zh, definition, examples, collocations, tags])

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"FTS 索引同步失败（不影响主操作）: {e}")


def search_terms(query_str: str, limit: int = 20):
    """全文搜索术语"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 尝试使用 FTS5 全文搜索
        cursor.execute("""
            SELECT t.rowid, t.* FROM terms t
            JOIN terms_fts fts ON t.rowid = fts.rowid
            WHERE terms_fts MATCH ? AND t.deleted_at IS NULL
            ORDER BY rank
            LIMIT ?
        """, [query_str, limit])
        rows = cursor.fetchall()
    except Exception as e:
        # FTS 搜索失败时，降级为 LIKE 搜索
        print(f"FTS search failed, falling back to LIKE: {e}")
        cursor.execute("""
            SELECT rowid, * FROM terms
            WHERE deleted_at IS NULL
            AND (title_en LIKE ? OR title_zh LIKE ? OR definition LIKE ?)
            LIMIT ?
        """, [f"%{query_str}%", f"%{query_str}%", f"%{query_str}%", limit])
        rows = cursor.fetchall()

    conn.close()
    return [dict(row) for row in rows]


def get_all_terms(tags=None, source=None, page=1, page_size=50):
    """获取术语列表，支持筛选和分页"""
    conn = get_db_connection()
    cursor = conn.cursor()

    where_clauses = ["deleted_at IS NULL"]
    args = []

    if tags:
        where_clauses.append("tags LIKE ?")
        args.append(f"%{tags}%")

    if source:
        where_clauses.append("source_paper LIKE ?")
        args.append(f"%{source}%")

    where_sql = " AND ".join(where_clauses)
    offset = (page - 1) * page_size

    cursor.execute(f"""
        SELECT rowid, * FROM terms
        WHERE {where_sql}
        ORDER BY updated_at DESC
        LIMIT ? OFFSET ?
    """, args + [page_size, offset])

    rows = cursor.fetchall()

    # 获取总数
    cursor.execute(f"SELECT COUNT(*) FROM terms WHERE {where_sql}", args)
    total = cursor.fetchone()[0]

    conn.close()

    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


# ============================================
# LLM 配置操作
# ============================================

def get_llm_configs() -> list:
    """获取所有 LLM 配置"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT rowid, * FROM llm_config ORDER BY is_active DESC, created_at DESC")
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_active_llm_config() -> Optional[dict]:
    """获取当前激活的 LLM 配置"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT rowid, * FROM llm_config WHERE is_active = 1 LIMIT 1")
    row = cursor.fetchone()
    conn.close()

    return dict(row) if row else None


def set_active_llm_config(config_id: str) -> bool:
    """设置激活的 LLM 配置"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 先取消所有激活状态
    cursor.execute("UPDATE llm_config SET is_active = 0")

    # 设置新的激活状态
    cursor.execute("UPDATE llm_config SET is_active = 1 WHERE id = ?", [config_id])

    conn.commit()
    affected = cursor.rowcount
    conn.close()

    return affected > 0


def save_llm_config(data: dict) -> str:
    """保存 LLM 配置"""
    import uuid
    from datetime import datetime

    conn = get_db_connection()
    cursor = conn.cursor()

    config_id = data.get("id") or str(uuid.uuid4())
    now = datetime.now().isoformat()

    # 检查是否存在
    cursor.execute("SELECT id FROM llm_config WHERE id = ?", [config_id])
    exists = cursor.fetchone() is not None

    if exists:
        # 更新
        sql = """
            UPDATE llm_config SET
                name = ?, provider = ?, api_key = ?, base_url = ?,
                model = ?, extra_params = ?, is_active = ?
            WHERE id = ?
        """
        cursor.execute(sql, [
            data.get("name", ""),
            data.get("provider", ""),
            data.get("api_key", ""),
            data.get("base_url", ""),
            data.get("model", ""),
            data.get("extra_params", "{}"),
            data.get("is_active", 0),
            config_id
        ])
    else:
        # 新增
        sql = """
            INSERT INTO llm_config (id, name, provider, api_key, base_url, model, extra_params, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        cursor.execute(sql, [
            config_id,
            data.get("name", ""),
            data.get("provider", ""),
            data.get("api_key", ""),
            data.get("base_url", ""),
            data.get("model", ""),
            data.get("extra_params", "{}"),
            data.get("is_active", 0),
            now
        ])

    conn.commit()
    conn.close()

    return config_id


def delete_llm_config(config_id: str) -> bool:
    """删除 LLM 配置"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM llm_config WHERE id = ?", [config_id])
    conn.commit()
    affected = cursor.rowcount > 0
    conn.close()

    return affected


if __name__ == "__main__":
    # 初始化数据库
    init_database()
    print(f"数据库初始化完成: {DATABASE_PATH}")