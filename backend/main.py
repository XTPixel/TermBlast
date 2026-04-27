"""
TermBlast - Flask 后端入口
"""
import os
import sys
from pathlib import Path

# 添加 backend 目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
import json

from db import init_database, get_all_terms, query, insert, update, delete, search_terms, get_llm_configs, get_active_llm_config, set_active_llm_config, save_llm_config, delete_llm_config
from llm import extract_terms_with_llm
from pdf_parser import extract_paper_text, get_priority_text, estimate_tokens
from term_processor import detect_duplicates, merge_terms as processor_merge_terms, link_terms, unlink_terms, migrate_links_after_merge
from history import save_snapshot, get_history_list, get_history_detail as history_get_detail, rollback, record_delete_term, record_import_paper, record_merge_terms

app = Flask(__name__)
CORS(app)

# 确保数据目录存在
DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# 前端目录
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"


@app.route("/")
def index():
    """主页 - 返回前端页面"""
    return send_file(str(FRONTEND_DIR / "index.html"))


@app.route("/css/<path:filename>")
def serve_css(filename):
    """提供 CSS 文件"""
    return send_from_directory(str(FRONTEND_DIR / "css"), filename)


@app.route("/js/<path:filename>")
def serve_js(filename):
    """提供 JS 文件"""
    return send_from_directory(str(FRONTEND_DIR / "js"), filename)


@app.route("/assets/<path:filename>")
def serve_assets(filename):
    """提供静态资源文件"""
    return send_from_directory(str(FRONTEND_DIR / "assets"), filename)


@app.route("/popup.html")
def serve_popup():
    """提供全局搜索悬浮窗页面"""
    return send_file(str(FRONTEND_DIR / "popup.html"))


@app.route("/api/terms", methods=["GET"])
def get_terms():
    """获取术语列表，支持筛选和分页"""
    tags = request.args.get("tag")
    source = request.args.get("source")
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 50))

    result = get_all_terms(tags=tags, source=source, page=page, page_size=page_size)

    # 转换 JSON 字符串字段
    for item in result["items"]:
        for field in ["examples", "collocations", "synonyms", "tags", "views"]:
            if item.get(field) and isinstance(item[field], str):
                try:
                    item[field] = json.loads(item[field])
                except:
                    item[field] = []

    return jsonify({
        "code": 0,
        "message": "success",
        "data": result
    })


@app.route("/api/terms/<term_id>", methods=["GET"])
def get_term(term_id):
    """获取术语详情"""
    terms = query("terms", "id=? AND deleted_at IS NULL", [term_id])
    if not terms:
        return jsonify({"code": 404, "message": "术语不存在"}), 404

    term = dict(terms[0])
    for field in ["examples", "collocations", "synonyms", "tags", "views"]:
        if term.get(field) and isinstance(term[field], str):
            try:
                term[field] = json.loads(term[field])
            except:
                term[field] = []

    # 获取关联术语（从 term_links 表）
    from term_processor import get_related_terms
    term["linked_terms"] = get_related_terms(term_id)

    return jsonify({
        "code": 0,
        "message": "success",
        "data": term
    })


@app.route("/api/terms", methods=["POST"])
def create_term():
    """添加术语"""
    data = request.get_json()

    # 生成 ID 和时间戳
    from datetime import datetime
    import uuid

    term_data = {
        "id": str(uuid.uuid4()),
        "title_en": data.get("title_en", ""),
        "title_zh": data.get("title_zh", ""),
        "definition": data.get("definition", ""),
        "formula_latex": data.get("formula_latex"),
        "examples": json.dumps(data.get("examples", []), ensure_ascii=False),
        "collocations": json.dumps(data.get("collocations", []), ensure_ascii=False),
        "synonyms": json.dumps(data.get("synonyms", []), ensure_ascii=False),
        "tags": json.dumps(data.get("tags", []), ensure_ascii=False),
        "source_paper": data.get("source_paper", ""),
        "perspective": data.get("perspective", ""),
        "views": json.dumps(data.get("views", []), ensure_ascii=False),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "deleted_at": None
    }

    insert("terms", term_data)

    # 返回完整对象
    term_data["examples"] = data.get("examples", [])
    term_data["collocations"] = data.get("collocations", [])
    term_data["synonyms"] = data.get("synonyms", [])
    term_data["tags"] = data.get("tags", [])
    term_data["views"] = data.get("views", [])

    return jsonify({
        "code": 0,
        "message": "success",
        "data": term_data
    })


@app.route("/api/terms/<term_id>", methods=["PUT"])
def update_term(term_id):
    """更新术语"""
    data = request.get_json()

    update_data = {}
    for field in ["title_en", "title_zh", "definition", "formula_latex", "source_paper", "perspective"]:
        if field in data:
            update_data[field] = data[field]

    for field in ["examples", "collocations", "synonyms", "tags", "views"]:
        if field in data:
            update_data[field] = json.dumps(data[field], ensure_ascii=False)

    update("terms", term_id, update_data)

    # 返回更新后的数据
    terms = query("terms", "id=?", [term_id])
    if terms:
        term = dict(terms[0])
        for field in ["examples", "collocations", "synonyms", "tags", "views"]:
            if term.get(field) and isinstance(term[field], str):
                try:
                    term[field] = json.loads(term[field])
                except:
                    term[field] = []
        return jsonify({"code": 0, "message": "success", "data": term})

    return jsonify({"code": 404, "message": "术语不存在"}), 404


@app.route("/api/terms/<term_id>", methods=["DELETE"])
def delete_term(term_id):
    """删除术语（软删除）"""
    # 先获取术语数据用于历史记录
    terms = query("terms", "id=? AND deleted_at IS NULL", [term_id])
    if terms:
        term_data = dict(terms[0])
        # 移除 rowid
        term_data.pop("rowid", None)
        # 记录历史
        record_delete_term(term_data)

    success = delete("terms", term_id, soft=True)
    if success:
        return jsonify({"code": 0, "message": "success"})
    return jsonify({"code": 404, "message": "术语不存在"}), 404


@app.route("/api/terms/search", methods=["GET"])
def search():
    """全文搜索术语"""
    q = request.args.get("q", "")
    if not q:
        return jsonify({"code": 0, "message": "success", "data": []})

    limit = int(request.args.get("limit", 20))
    results = search_terms(q, limit)

    for item in results:
        for field in ["examples", "collocations", "synonyms", "tags", "views"]:
            if item.get(field) and isinstance(item[field], str):
                try:
                    item[field] = json.loads(item[field])
                except:
                    item[field] = []

    return jsonify({
        "code": 0,
        "message": "success",
        "data": results
    })


# ============================================
# 论文导入接口（Phase 2）
# ============================================

@app.route("/api/terms/import", methods=["POST"])
def import_paper():
    """上传论文 + LLM 分析 + 去重入库（支持单文件和批量）"""
    from datetime import datetime
    import uuid
    import tempfile
    import os

    # 支持两种格式：
    # 1. 单文件：request.files['file']
    # 2. 批量：request.files.getlist('files[]')
    files = request.files.getlist('files[]')
    if not files or len(files) == 0:
        # 兼容单文件格式
        if 'file' in request.files:
            files = [request.files['file']]
        else:
            return jsonify({"code": 400, "message": "没有上传文件"}), 400

    # 过滤空文件名
    files = [f for f in files if f.filename and f.filename.strip()]
    if not files:
        return jsonify({"code": 400, "message": "文件名为空"}), 400

    # 获取合并策略
    merge_strategy = request.form.get('merge_strategy', 'append')

    # 批量处理
    if len(files) > 1:
        return _import_batch_files(files, merge_strategy)

    # 单文件处理
    return _import_single_file(files[0], merge_strategy)


def _import_single_file(file, merge_strategy='append'):
    """导入单个文件"""
    from datetime import datetime
    import uuid
    import tempfile
    import os

    filename = file.filename

    # 保存上传的文件到临时目录
    suffix = Path(filename).suffix.lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        file.save(tmp.name)
        tmp_path = tmp.name

    try:
        # 检查是否有激活的 LLM 配置
        llm_cfg = get_active_llm_config()
        if not llm_cfg:
            return jsonify({"code": 400, "message": "请先配置 LLM（设置 > LLM 配置）"}), 400

        # 提取论文文本
        if suffix == '.pdf':
            paper_data = extract_paper_text(tmp_path)
        elif suffix in ['.md', '.txt']:
            with open(tmp_path, 'r', encoding='utf-8') as f:
                text = f.read()
            paper_data = {
                "title": Path(filename).stem,
                "abstract": "",
                "sections": {},
                "filtered_text": text,
                "priority_segments": []
            }
        else:
            return jsonify({"code": 400, "message": "不支持的文件格式"}), 400

        # 估算 token 数量
        full_text = paper_data.get("filtered_text", "")
        estimated_tokens = estimate_tokens(full_text)

        # 根据 token 数量决定处理策略
        if estimated_tokens < 8000:
            text_for_analysis = full_text
        elif estimated_tokens < 30000:
            text_for_analysis = get_priority_text(paper_data, max_tokens=15000)
        else:
            text_for_analysis = get_priority_text(paper_data, max_tokens=10000)

        # 调用 LLM 提取术语
        try:
            result = extract_terms_with_llm(text_for_analysis, llm_cfg)
        except Exception as e:
            return jsonify({"code": 500, "message": f"LLM 分析失败: {str(e)}"}), 500

        terms = result.get("terms", [])
        source_paper = paper_data.get("title", filename)

        # 去重和入库
        total_extracted = len(terms)
        new_added = 0
        duplicates_skipped = 0
        conflicts = []
        new_term_relations = []

        for term_data in terms:
            title_en = term_data.get("title_en", "").strip()
            if not title_en:
                continue

            normalized = normalize_term(title_en)

            existing = query("terms", "deleted_at IS NULL", [])
            existing_terms = []
            for t in existing:
                t_en = t.get("title_en", "")
                if normalize_term(t_en) == normalized:
                    existing_terms.append(t)

            if existing_terms:
                duplicates_skipped += 1
                if merge_strategy == 'append':
                    existing_term = existing_terms[0]
                    existing_examples = json.loads(existing_term.get("examples", "[]"))
                    new_examples = term_data.get("examples", [])
                    all_examples = list(set(existing_examples + new_examples))
                    update("terms", existing_term["id"], {
                        "examples": json.dumps(all_examples, ensure_ascii=False)
                    })
                elif merge_strategy == 'override':
                    existing_term = existing_terms[0]
                    update_fields = {
                        "definition": term_data.get("definition", ""),
                        "title_zh": term_data.get("title_zh", ""),
                    }
                    update("terms", existing_term["id"], update_fields)
            else:
                term_id = str(uuid.uuid4())
                new_term = {
                    "id": term_id,
                    "title_en": title_en,
                    "title_zh": term_data.get("title_zh", ""),
                    "definition": term_data.get("definition", ""),
                    "formula_latex": term_data.get("formula_latex"),
                    "examples": json.dumps(term_data.get("examples", []), ensure_ascii=False),
                    "collocations": json.dumps(term_data.get("collocations", []), ensure_ascii=False),
                    "synonyms": json.dumps(term_data.get("synonyms", []), ensure_ascii=False),
                    "tags": json.dumps(term_data.get("tags", []), ensure_ascii=False),
                    "source_paper": source_paper,
                    "perspective": term_data.get("perspective", ""),
                    "views": json.dumps([], ensure_ascii=False),
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat(),
                    "deleted_at": None
                }
                insert("terms", new_term)
                new_added += 1

                related_terms = term_data.get("related_terms", [])
                if related_terms:
                    new_term_relations.append((title_en, term_id, related_terms))

        # 创建术语关联
        links_created = 0
        if new_term_relations:
            all_terms = query("terms", "deleted_at IS NULL", [])
            title_to_id = {}
            for t in all_terms:
                t_en = t.get("title_en", "").strip()
                if t_en:
                    title_to_id[normalize_term(t_en)] = t["id"]

            for title_en, term_id, related_terms in new_term_relations:
                for related_en in related_terms:
                    related_normalized = normalize_term(related_en.strip())
                    related_id = title_to_id.get(related_normalized)
                    if related_id and related_id != term_id:
                        success, _ = link_terms(term_id, related_id, "related")
                        if success:
                            links_created += 1

        os.unlink(tmp_path)

        result_data = {
            "total_extracted": total_extracted,
            "new_added": new_added,
            "duplicates_skipped": duplicates_skipped,
            "conflicts": conflicts,
            "links_created": links_created,
            "filename": filename
        }
        record_import_paper(filename, result_data)

        return jsonify({
            "code": 0,
            "message": "success",
            "data": result_data
        })

    except Exception as e:
        if 'tmp_path' in locals():
            os.unlink(tmp_path)
        import traceback
        traceback.print_exc()
        return jsonify({"code": 500, "message": f"导入失败: {str(e)}"}), 500


def _import_batch_files(files, merge_strategy='append'):
    """批量导入多个文件"""
    import time

    results = []
    total_extracted = 0
    total_new_added = 0
    total_duplicates = 0
    total_links = 0
    errors = []

    for i, file in enumerate(files):
        filename = file.filename
        print(f"[批量导入] ({i+1}/{len(files)}) 处理中: {filename}")

        try:
            result = _import_single_file(file, merge_strategy)
            data = result.get_json()

            if data.get("code") == 0:
                d = data.get("data", {})
                total_extracted += d.get("total_extracted", 0)
                total_new_added += d.get("new_added", 0)
                total_duplicates += d.get("duplicates_skipped", 0)
                total_links += d.get("links_created", 0)
                results.append({
                    "filename": filename,
                    "status": "success",
                    "data": d
                })
            else:
                errors.append({"filename": filename, "error": data.get("message", "未知错误")})
                results.append({
                    "filename": filename,
                    "status": "error",
                    "error": data.get("message", "未知错误")
                })

        except Exception as e:
            errors.append({"filename": filename, "error": str(e)})
            results.append({
                "filename": filename,
                "status": "error",
                "error": str(e)
            })

        # 文件间稍作延迟，避免 LLM 请求过于密集
        if i < len(files) - 1:
            time.sleep(0.5)

    summary = {
        "total_files": len(files),
        "success_count": len(files) - len(errors),
        "error_count": len(errors),
        "total_extracted": total_extracted,
        "total_new_added": total_new_added,
        "total_duplicates_skipped": total_duplicates,
        "total_links_created": total_links,
        "results": results,
        "errors": errors
    }

    return jsonify({
        "code": 0,
        "message": "success",
        "data": summary
    })


def normalize_term(term: str) -> str:
    """标准化术语：小写 + 去除停用词"""
    stopwords = {'a', 'an', 'the', 'of', 'in', 'on', 'at', 'to', 'for', 'and', 'or'}
    words = term.lower().split()
    return ' '.join(w for w in words if w not in stopwords)


# ============================================
# LLM 配置接口
# ============================================

@app.route("/api/settings/llm", methods=["GET"])
def get_llm_configs_api():
    """获取所有 LLM 配置"""
    configs = get_llm_configs()

    # 隐藏 API Key
    for cfg in configs:
        if cfg.get("api_key"):
            cfg["api_key"] = mask_api_key(cfg["api_key"])

    return jsonify({
        "code": 0,
        "message": "success",
        "data": configs
    })


@app.route("/api/settings/llm", methods=["POST"])
def save_llm_config_api():
    """保存 LLM 配置"""
    data = request.get_json()

    if not data.get("name"):
        return jsonify({"code": 400, "message": "配置名称不能为空"}), 400

    if not data.get("provider"):
        return jsonify({"code": 400, "message": "请选择 Provider"}), 400

    if not data.get("api_key"):
        return jsonify({"code": 400, "message": "API Key 不能为空"}), 400

    # 处理 extra_params
    if "extra_params" in data and isinstance(data["extra_params"], dict):
        data["extra_params"] = json.dumps(data["extra_params"], ensure_ascii=False)

    config_id = save_llm_config(data)

    return jsonify({
        "code": 0,
        "message": "success",
        "data": {"id": config_id}
    })


@app.route("/api/settings/llm/<config_id>/activate", methods=["POST"])
def activate_llm_config(config_id):
    """激活 LLM 配置"""
    success = set_active_llm_config(config_id)
    if success:
        return jsonify({"code": 0, "message": "激活成功"})
    return jsonify({"code": 404, "message": "配置不存在"}), 404


@app.route("/api/settings/llm/<config_id>", methods=["DELETE"])
def delete_llm_config_api(config_id):
    """删除 LLM 配置"""
    success = delete_llm_config(config_id)
    if success:
        return jsonify({"code": 0, "message": "删除成功"})
    return jsonify({"code": 404, "message": "配置不存在"}), 404


def mask_api_key(api_key: str) -> str:
    """隐藏 API Key 中间部分"""
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return api_key[:4] + "*" * (len(api_key) - 8) + api_key[-4:]


# ============================================
# 去重与合并接口（Phase 3）
# ============================================

@app.route("/api/terms/duplicates", methods=["POST"])
def check_duplicates():
    """检测疑似重复术语"""
    data = request.get_json()
    new_term_en = data.get("title_en", "")

    if not new_term_en:
        return jsonify({"code": 400, "message": "术语名称不能为空"}), 400

    # 获取所有现有术语
    all_terms = get_all_terms(page_size=10000).get("items", [])

    # 检测重复
    duplicates = detect_duplicates(new_term_en, all_terms)

    return jsonify({
        "code": 0,
        "message": "success",
        "data": duplicates
    })


@app.route("/api/terms/merge", methods=["POST"])
def merge_terms():
    """执行合并策略"""
    data = request.get_json()

    existing_id = data.get("existing_id")
    new_term_data = data.get("new_term_data", {})
    strategy = data.get("strategy", "skip")

    if not existing_id:
        return jsonify({"code": 400, "message": "缺少 existing_id"}), 400

    if strategy not in ["append", "override", "new_variant", "skip"]:
        return jsonify({"code": 400, "message": "无效的合并策略"}), 400

    # 获取所有术语用于合并
    all_terms = get_all_terms(page_size=10000).get("items", [])

    # 执行合并
    success, message = processor_merge_terms(existing_id, new_term_data, strategy, all_terms)

    if success:
        # 记录历史
        existing_terms = [t for t in all_terms if t["id"] == existing_id]
        if existing_terms:
            record_merge_terms(existing_terms[0], new_term_data, strategy)

        return jsonify({"code": 0, "message": message})
    else:
        return jsonify({"code": 500, "message": message}), 500


# ============================================
# 历史记录接口（Phase 3）
# ============================================

@app.route("/api/history", methods=["GET"])
def get_history():
    """获取历史记录列表"""
    limit = int(request.args.get("limit", 100))
    offset = int(request.args.get("offset", 0))

    history_list = get_history_list(limit=limit, offset=offset)

    return jsonify({
        "code": 0,
        "message": "success",
        "data": history_list
    })


@app.route("/api/history/<history_id>", methods=["GET"])
def get_history_detail(history_id):
    """获取历史记录详情"""
    detail = history_get_detail(history_id)

    if detail:
        return jsonify({"code": 0, "message": "success", "data": detail})
    return jsonify({"code": 404, "message": "历史记录不存在"}), 404


@app.route("/api/history/rollback/<history_id>", methods=["POST"])
def rollback_to(history_id):
    """回滚到指定历史点"""
    success, message = rollback(history_id)

    if success:
        return jsonify({"code": 0, "message": message})
    else:
        return jsonify({"code": 500, "message": message}), 500


# ============================================
# 术语关联接口（Phase 4）
# ============================================

@app.route("/api/terms/<term_id>/link", methods=["POST"])
def create_link(term_id):
    """关联两个术语"""
    data = request.get_json()
    target_id = data.get("target_id")
    link_type = data.get("link_type", "related")

    if not target_id:
        return jsonify({"code": 400, "message": "缺少 target_id"}), 400

    success, message = link_terms(term_id, target_id, link_type)

    if success:
        return jsonify({"code": 0, "message": message})
    else:
        return jsonify({"code": 500, "message": message}), 500


@app.route("/api/terms/<term_id>/link/<target_id>", methods=["DELETE"])
def delete_link(term_id, target_id):
    """解除术语关联"""
    success, message = unlink_terms(term_id, target_id)

    if success:
        return jsonify({"code": 0, "message": message})
    else:
        return jsonify({"code": 404, "message": message}), 404


@app.route("/api/terms/<term_id>/links", methods=["GET"])
def get_term_links(term_id):
    """获取术语的所有关联"""
    from term_processor import get_related_terms
    related = get_related_terms(term_id)

    return jsonify({
        "code": 0,
        "message": "success",
        "data": related
    })


@app.route("/api/links", methods=["GET"])
def get_all_links():
    """获取所有术语关联"""
    from db import query

    links = query("term_links", "1=1", order_by="created_at DESC")

    # 填充术语详情
    result = []
    term_ids = set()
    for link in links:
        term_ids.add(link["term_a_id"])
        term_ids.add(link["term_b_id"])

    if term_ids:
        placeholders = ",".join("?" * len(term_ids))
        terms = query("terms", f"id IN ({placeholders})", list(term_ids))
        term_map = {t["id"]: t for t in terms}

        for link in links:
            term_a = term_map.get(link["term_a_id"], {})
            term_b = term_map.get(link["term_b_id"], {})
            result.append({
                "id": link["id"],
                "term_a_id": link["term_a_id"],
                "term_b_id": link["term_b_id"],
                "term_a_title": term_a.get("title_en", ""),
                "term_a_title_zh": term_a.get("title_zh", ""),
                "term_b_title": term_b.get("title_en", ""),
                "term_b_title_zh": term_b.get("title_zh", ""),
                "link_type": link.get("link_type", "related"),
                "weight": link.get("weight", 1),
                "created_at": link.get("created_at", "")
            })

    return jsonify({
        "code": 0,
        "message": "success",
        "data": result
    })


@app.route("/api/terms/graph", methods=["GET"])
def get_graph():
    """获取全局图数据"""
    try:
        min_weight = int(request.args.get("min_weight", 1))
    except ValueError:
        min_weight = 1

    try:
        from term_processor import get_graph_data
        graph_data = get_graph_data(min_weight=min_weight)
        return jsonify({
            "code": 0,
            "message": "success",
            "data": graph_data
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"code": 500, "message": f"获取图数据失败: {str(e)}"}), 500


@app.route("/api/terms/ego_graph/<term_id>", methods=["GET"])
def get_ego_graph(term_id):
    """获取指定术语的 Ego Graph"""
    try:
        depth = int(request.args.get("depth", 1))
    except ValueError:
        depth = 1

    if depth < 1:
        depth = 1
    if depth > 3:
        depth = 3

    try:
        from term_processor import get_ego_graph_data
        graph_data = get_ego_graph_data(term_id, depth=depth)
        return jsonify({
            "code": 0,
            "message": "success",
            "data": graph_data
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"code": 500, "message": f"获取 Ego Graph 失败: {str(e)}"}), 500


@app.route("/api/export/<format>", methods=["GET"])
def export_data(format):
    """
    导出数据

    支持格式:
    - json: 完整 JSON 数据
    - csv: CSV 格式表格
    - markdown: ZIP 包，每个术语一个 md 文件

    查询参数:
    - tag: 按标签筛选
    """
    from datetime import datetime
    from export import export_to_json, export_to_csv, export_to_markdown

    tag_filter = request.args.get("tag", "")

    # 获取术语列表
    if tag_filter:
        terms = query("terms", "deleted_at IS NULL", [])
        filtered_terms = []
        for term in terms:
            import json
            try:
                tags = json.loads(term.get("tags", "[]"))
                if tag_filter in tags:
                    filtered_terms.append(term)
            except:
                pass
        terms = filtered_terms
    else:
        terms = query("terms", "deleted_at IS NULL", [])

    if not terms:
        return jsonify({"code": 400, "message": "没有可导出的术语"}), 400

    try:
        if format == "json":
            data = export_to_json(terms)
            return data, 200, {
                "Content-Type": "application/json; charset=utf-8",
                "Content-Disposition": f"attachment; filename=termblast_export_{datetime.now().strftime('%Y%m%d')}.json"
            }

        elif format == "csv":
            data = export_to_csv(terms)
            return data, 200, {
                "Content-Type": "text/csv; charset=utf-8",
                "Content-Disposition": f"attachment; filename=termblast_export_{datetime.now().strftime('%Y%m%d')}.csv"
            }

        elif format == "markdown":
            data = export_to_markdown(terms)
            return data, 200, {
                "Content-Type": "application/zip",
                "Content-Disposition": f"attachment; filename=termblast_export_{datetime.now().strftime('%Y%m%d')}.zip"
            }

        else:
            return jsonify({"code": 400, "message": f"不支持的格式: {format}"}), 400

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"code": 500, "message": f"导出失败: {str(e)}"}), 500


@app.route("/api/global-hotkey", methods=["POST"])
def trigger_global_hotkey():
    """
    唤起全局搜索窗口
    前端通过打开 popup.html 唤起搜索
    """
    import subprocess
    import webbrowser

    try:
        # 打开默认浏览器到 popup 页面
        popup_url = "http://localhost:5000/popup.html"
        webbrowser.open(popup_url)
        return jsonify({"code": 0, "message": "已唤起全局搜索"})
    except Exception as e:
        return jsonify({"code": 500, "message": f"唤起失败: {str(e)}"}), 500


if __name__ == "__main__":
    # 初始化数据库
    init_database()
    print("TermBlast 服务已启动，访问 http://localhost:5000")

    # 运行 Flask 服务
    app.run(host="0.0.0.0", port=5000, debug=True)