"""飞书多维表格服务 - 知识库/错题库/学情数据同步"""
import json
import requests
import time
from config import FEISHU_APP_ID, FEISHU_APP_SECRET

# ─── 常量 ───

BASE_URL = "https://open.feishu.cn/open-apis"

# 数据表名称
TABLE_KNOWLEDGE = "📚 知识库"
TABLE_ERROR_BANK = "❌ 错题库"
TABLE_LEARNING = "📊 学情数据"

# ─── Token 管理 ───

_token_cache = {"token": None, "expires_at": 0}


def get_access_token():
    """获取 tenant_access_token（带缓存）"""
    now = time.time()
    if _token_cache["token"] and now < _token_cache["expires_at"] - 60:
        return _token_cache["token"]

    if not FEISHU_APP_ID or not FEISHU_APP_SECRET:
        return None

    try:
        resp = requests.post(
            f"{BASE_URL}/auth/v3/tenant_access_token/internal",
            json={"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET},
            timeout=30
        )
        data = resp.json()
        if data.get("code") == 0:
            token = data["tenant_access_token"]
            expire = data.get("expire", 7200)
            _token_cache["token"] = token
            _token_cache["expires_at"] = now + expire
            return token
        return None
    except Exception as e:
        print(f"[Feishu] get_access_token error: {e}")
        return None


def _headers():
    """请求头"""
    token = get_access_token()
    if not token:
        return None
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ─── 多维表格管理 ───

def list_bitables():
    """列出所有多维表格"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    resp = requests.get(f"{BASE_URL}/bitable/v1/apps", headers=h, timeout=30)
    return resp.json()


def get_bitable_info(app_token):
    """获取多维表格信息"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    resp = requests.get(f"{BASE_URL}/bitable/v1/apps/{app_token}", headers=h, timeout=30)
    return resp.json()


def list_tables(app_token):
    """列出数据表"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    resp = requests.get(
        f"{BASE_URL}/bitable/v1/apps/{app_token}/tables",
        headers=h, timeout=30
    )
    return resp.json()


def create_table(app_token, name, fields):
    """创建数据表"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    payload = {
        "table": {
            "name": name,
            "fields": fields
        }
    }
    resp = requests.post(
        f"{BASE_URL}/bitable/v1/apps/{app_token}/tables",
        headers=h, json=payload, timeout=30
    )
    return resp.json()


def add_records(app_token, table_id, records):
    """批量添加记录（每次最多 500 条）"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    # 分批处理
    batch_size = 500
    results = []
    for i in range(0, len(records), batch_size):
        batch = records[i:i+batch_size]
        payload = {"records": [{"fields": r} for r in batch]}
        try:
            resp = requests.post(
                f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_create",
                headers=h, json=payload, timeout=30
            )
            results.append(resp.json())
        except Exception as e:
            results.append({"error": str(e)})

    return {"success": True, "batch_count": len(results), "details": results}


def clear_records(app_token, table_id):
    """清空数据表（分页删除所有记录）"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    # 先列出所有记录
    page_token = None
    all_ids = []

    while True:
        params = {"page_size": 500}
        if page_token:
            params["page_token"] = page_token

        resp = requests.get(
            f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records",
            headers=h, params=params, timeout=30
        )
        data = resp.json()
        if data.get("code") != 0:
            break

        items = data.get("data", {}).get("items", [])
        all_ids.extend([item["record_id"] for item in items])

        page_token = data.get("data", {}).get("page_token")
        if not page_token:
            break

    # 分批删除
    batch_size = 500
    for i in range(0, len(all_ids), batch_size):
        batch = all_ids[i:i+batch_size]
        try:
            requests.delete(
                f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_delete",
                headers=h, json={"records": batch}, timeout=30
            )
        except Exception:
            pass

    return {"deleted": len(all_ids)}


# ─── 字段定义 ───

KNOWLEDGE_FIELDS = [
    {"field_name": "知识点名称", "type": 1, "property": {}},          # 文本
    {"field_name": "描述", "type": 1, "property": {}},               # 文本
    {"field_name": "重要程度", "type": 3, "property": {}},            # 单选
    {"field_name": "所属章节", "type": 1, "property": {}},            # 文本
    {"field_name": "分类", "type": 3, "property": {}},               # 单选
    {"field_name": "关联资料", "type": 1, "property": {}},            # 文本
    {"field_name": "同步时间", "type": 5, "property": {}},            # 日期
]

ERROR_BANK_FIELDS = [
    {"field_name": "题目", "type": 1, "property": {}},
    {"field_name": "题型", "type": 3, "property": {}},
    {"field_name": "你的答案", "type": 1, "property": {}},
    {"field_name": "正确答案", "type": 1, "property": {}},
    {"field_name": "错误原因", "type": 1, "property": {}},
    {"field_name": "关联知识点", "type": 1, "property": {}},
    {"field_name": "学习建议", "type": 1, "property": {}},
    {"field_name": "关联资料", "type": 1, "property": {}},
    {"field_name": "同步时间", "type": 5, "property": {}},
]

LEARNING_FIELDS = [
    {"field_name": "资料名称", "type": 1, "property": {}},
    {"field_name": "知识点总数", "type": 2, "property": {}},          # 数字
    {"field_name": "习题总数", "type": 2, "property": {}},
    {"field_name": "正确数", "type": 2, "property": {}},
    {"field_name": "正确率", "type": 1, "property": {}},
    {"field_name": "薄弱知识点", "type": 1, "property": {}},
    {"field_name": "分析时间", "type": 5, "property": {}},
]


# ─── 创建学习用多维表格 ───

def create_study_bitable(filename="学习资料"):
    """创建多维表格，包含 3 个数据表"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    # 创建多维表格
    try:
        resp = requests.post(
            f"{BASE_URL}/bitable/v1/apps",
            headers=h,
            json={"name": f"🎓 {filename} - 学习分析"},
            timeout=30
        )
        data = resp.json()
        if data.get("code") != 0:
            return {"error": f"创建多维表格失败: {data.get('msg', data)}"}

        app_info = data.get("data", {}).get("app", {})
        app_token = app_info.get("app_token")
        if not app_token:
            return {"error": f"创建多维表格返回格式异常: {data}"}

        default_table_id = app_info.get("default_table_id", "")
        app_url = app_info.get("url", f"https://bytedance.feishu.cn/base/{app_token}")
    except Exception as e:
        return {"error": f"创建多维表格失败: {e}"}

    # 创建 3 个数据表
    table_map = {}
    for table_name, fields in [
        (TABLE_KNOWLEDGE, KNOWLEDGE_FIELDS),
        (TABLE_ERROR_BANK, ERROR_BANK_FIELDS),
        (TABLE_LEARNING, LEARNING_FIELDS),
    ]:
        r = create_table(app_token, table_name, fields)
        if r.get("code") == 0:
            table_map[table_name] = r["data"]["table_id"]

    return {
        "app_token": app_token,
        "app_url": app_url,
        "tables": table_map,
    }


# ─── 初始化/获取数据表 ID ───

def ensure_tables(app_token):
    """确保 3 个数据表存在，返回 {表名: table_id}"""
    h = _headers()
    if not h:
        return {"error": "Feishu 未配置"}

    result = list_tables(app_token)
    if result.get("code") != 0:
        return {"error": f"获取数据表列表失败: {result}"}

    existing = {}
    for t in result.get("data", {}).get("items", []):
        existing[t["name"]] = t["table_id"]

    table_map = {}

    # 知识库
    if TABLE_KNOWLEDGE in existing:
        table_map["knowledge"] = existing[TABLE_KNOWLEDGE]
    else:
        r = create_table(app_token, TABLE_KNOWLEDGE, KNOWLEDGE_FIELDS)
        if r.get("code") == 0:
            table_map["knowledge"] = r["data"]["table_id"]

    # 错题库
    if TABLE_ERROR_BANK in existing:
        table_map["error_bank"] = existing[TABLE_ERROR_BANK]
    else:
        r = create_table(app_token, TABLE_ERROR_BANK, ERROR_BANK_FIELDS)
        if r.get("code") == 0:
            table_map["error_bank"] = r["data"]["table_id"]

    # 学情数据
    if TABLE_LEARNING in existing:
        table_map["learning"] = existing[TABLE_LEARNING]
    else:
        r = create_table(app_token, TABLE_LEARNING, LEARNING_FIELDS)
        if r.get("code") == 0:
            table_map["learning"] = r["data"]["table_id"]

    return table_map


# ─── 同步知识库 ───

def sync_knowledge(app_token, knowledge_data, source_filename):
    """同步知识点到飞书知识库"""
    table_map = ensure_tables(app_token)
    if "error" in table_map:
        return table_map
    if "knowledge" not in table_map:
        return {"error": "无法创建知识库数据表"}

    table_id = table_map["knowledge"]

    # 清空旧数据
    clear_records(app_token, table_id)

    # 构造记录
    kp_list = knowledge_data.get("knowledge_points", [])
    now_ts = int(time.time() * 1000)  # 飞书日期字段需要毫秒级时间戳

    records = []
    for i, kp in enumerate(kp_list):
        records.append({
            "知识点名称": kp.get("name", ""),
            "描述": kp.get("description", ""),
            "重要程度": kp.get("importance", "⭐"),
            "所属章节": kp.get("chapter", ""),
            "分类": kp.get("category", "其他"),
            "关联资料": source_filename,
            "同步时间": now_ts,
        })

    if not records:
        return {"success": True, "count": 0, "message": "无知识点可同步"}

    result = add_records(app_token, table_id, records)
    # 检查是否有错误
    if isinstance(result, dict) and result.get("details"):
        for batch in result["details"]:
            if isinstance(batch, dict) and batch.get("code") != 0 and batch.get("code") is not None:
                return {"error": f"写入记录失败: {batch.get('msg', batch)}"}
    return result


# ─── 同步错题库 ───

def sync_error_bank(app_token, exercises_data, grade_result, source_filename):
    """同步错题到飞书错题库"""
    table_map = ensure_tables(app_token)
    if "error" in table_map:
        return table_map
    if "error_bank" not in table_map:
        return {"error": "无法创建错题库数据表"}

    table_id = table_map["error_bank"]
    exercises = exercises_data.get("exercises", [])
    results = grade_result.get("results", [])
    now_ts = int(time.time() * 1000)

    type_map = {"choice": "选择题", "judge": "判断题", "short_answer": "简答题"}

    records = []
    for r in results:
        if r.get("is_correct", True):
            continue  # 只同步错题
        ex = exercises[r["index"]] if r["index"] < len(exercises) else {}

        records.append({
            "题目": ex.get("question", ""),
            "题型": type_map.get(ex.get("type", ""), "未知"),
            "你的答案": r.get("student_answer", ""),
            "正确答案": r.get("correct_answer", ex.get("answer", "")),
            "错误原因": r.get("explanation", ""),
            "关联知识点": ex.get("knowledge_point", ""),
            "学习建议": r.get("suggestion", ""),
            "关联资料": source_filename,
            "同步时间": now_ts,
        })

    if not records:
        return {"success": True, "count": 0, "message": "没有错题，太棒了！"}

    return add_records(app_token, table_id, records)


# ─── 同步学情数据 ───

def sync_learning_status(app_token, source_filename, knowledge_data,
                         exercises_data=None, grade_result=None):
    """同步学情数据"""
    table_map = ensure_tables(app_token)
    if "error" in table_map:
        return table_map
    if "learning" not in table_map:
        return {"error": "无法创建学情数据表"}

    table_id = table_map["learning"]
    now_ts = int(time.time() * 1000)

    # 清空旧数据
    clear_records(app_token, table_id)

    kp_count = len(knowledge_data.get("knowledge_points", [])) if knowledge_data else 0

    # 计算习题统计
    ex_total = 0
    ex_correct = 0
    weak_points = []

    if grade_result:
        summary = grade_result.get("summary", {})
        ex_total = summary.get("total", 0)
        ex_correct = summary.get("correct", 0)
        weak_points = summary.get("weak_points", [])
    elif exercises_data:
        ex_total = exercises_data.get("total", 0)

    accuracy = f"{round(ex_correct / ex_total * 100)}%" if ex_total > 0 else "暂无数据"

    record = {
        "资料名称": source_filename,
        "知识点总数": kp_count,
        "习题总数": ex_total,
        "正确数": ex_correct,
        "正确率": accuracy,
        "薄弱知识点": "、".join(weak_points) if weak_points else "暂无",
        "分析时间": now_ts,
    }

    return add_records(app_token, table_id, [record])
