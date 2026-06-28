"""大学生学习助手 - Flask Web 应用"""
import os
import json
import markdown
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, send_file, send_from_directory
import config
from services.file_parser import allowed_file, parse_file
from services.knowledge_service import (
    process_upload, run_extraction, run_mindmap, run_exam_focus,
    run_exercise_generation, run_exercise_grading,
    get_session_data, get_history
)
from services.feishu_service import (
    sync_knowledge, sync_error_bank, sync_learning_status,
    ensure_tables
)
from services.export_service import (
    export_knowledge_markdown, export_exam_focus_markdown
)

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["UPLOAD_FOLDER"] = config.UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(config.DATA_FOLDER, exist_ok=True)


# ─── 首页 ───

@app.route("/")
def index():
    """首页：上传面板 + 历史记录"""
    processing = request.args.get("processing", False)
    sid = request.args.get("session_id", "")
    history = get_history()
    return render_template("index.html",
                         processing=processing,
                         session_id=sid,
                         history=history)


# ─── 文件上传 ───

@app.route("/upload", methods=["POST"])
def upload_file():
    """上传文件（仅解析，AI 提取由用户手动触发）"""
    if "file" not in request.files:
        return redirect(url_for("index"))

    file = request.files["file"]
    if file.filename == "" or not allowed_file(file.filename):
        return redirect(url_for("index"))

    # 保存上传文件
    filename = file.filename
    filepath = os.path.join(config.UPLOAD_FOLDER, filename)
    file.save(filepath)

    # 仅解析文件，不自动调用 AI
    session_id = process_upload(filepath)

    return redirect(url_for("knowledge_page",
                          session_id=session_id))


# ─── 知识点页面 ───

@app.route("/knowledge/<session_id>")
def knowledge_page(session_id):
    """知识点展示页"""
    data = get_session_data(session_id)
    if not data["source"]:
        return redirect(url_for("index"))

    error = request.args.get("error", "")
    return render_template("knowledge.html",
                         session_id=session_id,
                         source=data["source"],
                         knowledge=data["knowledge"],
                         status=data["status"],
                         error=error)


@app.route("/knowledge/<session_id>/refresh")
def refresh_knowledge(session_id):
    """重新提取知识点"""
    # 检查 API Key 是否已配置
    from config import DEEPSEEK_API_KEY
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == "sk-YOUR_API_KEY_HERE":
        return redirect(url_for("knowledge_page", session_id=session_id,
                              error="请先点击右上角 ⚙️ 设置，配置 DeepSeek API Key"))

    result = run_extraction(session_id)
    if "error" in result:
        return redirect(url_for("knowledge_page", session_id=session_id,
                              error=result["error"]))
    # 自动触发思维导图和考试重点
    run_mindmap(session_id)
    run_exam_focus(session_id)
    return redirect(url_for("knowledge_page", session_id=session_id))


# ─── 思维导图页面 ───

@app.route("/mindmap/<session_id>")
def mindmap_page(session_id):
    """思维导图展示页"""
    data = get_session_data(session_id)
    if not data["source"]:
        return redirect(url_for("index"))

    # 自动生成思维导图（如果还没有）
    if not data["mindmap"] and data["knowledge"]:
        run_mindmap(session_id)
        data = get_session_data(session_id)

    return render_template("mindmap.html",
                         session_id=session_id,
                         source=data["source"],
                         mindmap=data["mindmap"],
                         knowledge=data["knowledge"])


# ─── 考试重点页面 ───

@app.route("/exam_focus/<session_id>")
def exam_focus_page(session_id):
    """考试重点展示页"""
    data = get_session_data(session_id)
    if not data["source"]:
        return redirect(url_for("index"))

    # 自动生成考试重点（如果还没有）
    if not data["exam_focus"] and data["knowledge"]:
        run_exam_focus(session_id)
        data = get_session_data(session_id)

    # 渲染 Markdown 为 HTML
    exam_focus_html = ""
    if data["exam_focus"] and data["exam_focus"].get("raw_markdown"):
        exam_focus_html = markdown.markdown(
            data["exam_focus"]["raw_markdown"],
            extensions=["extra", "codehilite"]
        )

    return render_template("exam_focus.html",
                         session_id=session_id,
                         source=data["source"],
                         exam_focus=data["exam_focus"],
                         exam_focus_html=exam_focus_html)


@app.route("/generate/exam_focus/<session_id>")
def generate_exam_focus(session_id):
    """手动触发生成考试重点"""
    run_exam_focus(session_id)
    return redirect(url_for("exam_focus_page", session_id=session_id))


# ─── 知识点连连看游戏 ───

@app.route("/game/<session_id>")
def game_page(session_id):
    """连连看游戏页"""
    data = get_session_data(session_id)
    if not data["source"]:
        return redirect(url_for("index"))
    return render_template("game.html",
                         session_id=session_id,
                         source=data["source"],
                         knowledge=data["knowledge"])


@app.route("/api/knowledge/<session_id>")
def api_knowledge(session_id):
    """返回知识点 JSON 数据供游戏使用"""
    data = get_session_data(session_id)
    kp = data.get("knowledge")
    if not kp or not kp.get("knowledge_points"):
        return jsonify({"error": "暂无知识点数据", "points": []})
    return jsonify({
        "points": kp["knowledge_points"],
        "total": kp.get("total", 0)
    })


# ─── 习题练习 ───

@app.route("/exercises/<session_id>")
def exercises_page(session_id):
    """习题练习页面"""
    data = get_session_data(session_id)
    if not data["source"]:
        return redirect(url_for("index"))
    return render_template("exercises.html",
                         session_id=session_id,
                         source=data["source"],
                         exercises=data["exercises"],
                         exercise_result=data["exercise_result"],
                         knowledge=data["knowledge"])


@app.route("/generate/exercises/<session_id>", methods=["POST"])
def generate_exercises_route(session_id):
    """生成习题"""
    from config import DEEPSEEK_API_KEY
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == "sk-YOUR_API_KEY_HERE":
        return jsonify({"success": False, "error": "请先配置 DeepSeek API Key"})

    data = get_session_data(session_id)
    if not data["knowledge"]:
        return jsonify({"success": False, "error": "请先提取知识点"})

    result = run_exercise_generation(session_id)
    if "error" in result:
        return jsonify({"success": False, "error": result["error"]})
    return jsonify({"success": True, "data": result["data"]})


@app.route("/grade/exercises/<session_id>", methods=["POST"])
def grade_exercises_route(session_id):
    """提交批改"""
    from config import DEEPSEEK_API_KEY
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == "sk-YOUR_API_KEY_HERE":
        return jsonify({"success": False, "error": "请先配置 DeepSeek API Key"})

    answers = request.get_json()
    if not answers or "answers" not in answers:
        return jsonify({"success": False, "error": "请提交答题数据"})

    result = run_exercise_grading(session_id, answers["answers"])
    if "error" in result:
        return jsonify({"success": False, "error": result["error"]})
    return jsonify({"success": True, "data": result["data"]})

# ─── 飞书多维表格同步 ───

@app.route("/feishu/config", methods=["POST"])
def save_feishu_config():
    """保存飞书配置"""
    try:
        data = request.get_json()
        app_id = data.get("app_id", "").strip()
        app_secret = data.get("app_secret", "").strip()
        bitable_token = data.get("bitable_token", "").strip()

        if not app_id or not app_secret:
            return jsonify({"success": False, "error": "App ID 和 App Secret 不能为空"})

        # 写入 .env 文件
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.startswith("FEISHU_"):
                        lines.append(line)
        lines.append(f"FEISHU_APP_ID={app_id}\n")
        lines.append(f"FEISHU_APP_SECRET={app_secret}\n")
        if bitable_token:
            lines.append(f"FEISHU_BITABLE_TOKEN={bitable_token}\n")

        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(lines)

        # 更新当前进程
        os.environ["FEISHU_APP_ID"] = app_id
        os.environ["FEISHU_APP_SECRET"] = app_secret
        if bitable_token:
            os.environ["FEISHU_BITABLE_TOKEN"] = bitable_token
        import importlib
        importlib.reload(config)

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/feishu/sync/knowledge/<session_id>", methods=["POST"])
def feishu_sync_knowledge(session_id):
    """同步知识点到飞书知识库"""
    from config import FEISHU_APP_ID, FEISHU_BITABLE_TOKEN
    if not FEISHU_APP_ID:
        return jsonify({"success": False, "error": "请先配置飞书 App ID"})

    data = get_session_data(session_id)
    if not data["knowledge"]:
        return jsonify({"success": False, "error": "请先提取知识点"})

    app_token = FEISHU_BITABLE_TOKEN
    if not app_token:
        # 首次使用，创建新的多维表格
        from services.feishu_service import create_study_bitable
        result = create_study_bitable(data["source"]["filename"])
        if "error" in result:
            return jsonify({"success": False, "error": result["error"]})
        app_token = result["app_token"]
        # 持久化保存
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        with open(env_path, "a", encoding="utf-8") as f:
            f.write(f"FEISHU_BITABLE_TOKEN={app_token}\n")
        os.environ["FEISHU_BITABLE_TOKEN"] = app_token

    result = sync_knowledge(app_token, data["knowledge"], data["source"]["filename"])
    if "error" in result:
        return jsonify({"success": False, "error": result["error"], "detail": str(result)})

    count = result.get("count", 0) if isinstance(result, dict) and "count" in result else \
            sum(b.get("code") == 0 for b in result.get("details", [{}])[0].get("data", {}).get("records", [])) \
            if result.get("details") else 0

    return jsonify({"success": True, "count": count, "app_token": app_token, "url": result.get("app_url", "")})


@app.route("/feishu/sync/exercise/<session_id>", methods=["POST"])
def feishu_sync_exercise(session_id):
    """同步错题到飞书"""
    from config import FEISHU_APP_ID, FEISHU_BITABLE_TOKEN
    if not FEISHU_APP_ID:
        return jsonify({"success": False, "error": "请先配置飞书 App ID"})
    if not FEISHU_BITABLE_TOKEN:
        return jsonify({"success": False, "error": "请先同步知识点以创建多维表格"})

    data = get_session_data(session_id)
    if not data["exercise_result"]:
        return jsonify({"success": False, "error": "请先完成习题批改"})

    result = sync_error_bank(
        FEISHU_BITABLE_TOKEN, data["exercises"],
        data["exercise_result"], data["source"]["filename"]
    )
    if "error" in result:
        return jsonify({"success": False, "error": result["error"]})

    return jsonify({"success": True, "message": result.get("message", "同步完成")})


@app.route("/feishu/sync/status/<session_id>", methods=["POST"])
def feishu_sync_status(session_id):
    """同步学情数据"""
    from config import FEISHU_APP_ID, FEISHU_BITABLE_TOKEN
    if not FEISHU_APP_ID:
        return jsonify({"success": False, "error": "请先配置飞书 App ID"})
    if not FEISHU_BITABLE_TOKEN:
        return jsonify({"success": False, "error": "请先同步知识点以创建多维表格"})

    data = get_session_data(session_id)
    result = sync_learning_status(
        FEISHU_BITABLE_TOKEN, data["source"]["filename"],
        data["knowledge"], data["exercises"], data["exercise_result"]
    )
    if "error" in result:
        return jsonify({"success": False, "error": result["error"]})

    return jsonify({"success": True})


@app.route("/feishu/status")
def feishu_status():
    """检查飞书配置状态"""
    from config import FEISHU_APP_ID, FEISHU_BITABLE_TOKEN
    configured = bool(FEISHU_APP_ID)
    has_bitable = bool(FEISHU_BITABLE_TOKEN)
    return jsonify({
        "configured": configured,
        "has_bitable": has_bitable
    })

# ─── 导出 ───

@app.route("/export/knowledge/<session_id>")
def export_knowledge(session_id):
    """导出知识点为 Markdown"""
    data = get_session_data(session_id)
    if not data["knowledge"]:
        return redirect(url_for("knowledge_page", session_id=session_id))

    md_content = export_knowledge_markdown(data["knowledge"])
    filename = f"知识点_{data['source']['filename']}.md"

    return send_file(
        _create_temp_file(md_content),
        mimetype="text/markdown",
        as_attachment=True,
        download_name=filename
    )


@app.route("/export/exam_focus/<session_id>")
def export_exam_focus(session_id):
    """导出考试重点为 Markdown"""
    data = get_session_data(session_id)
    if not data["exam_focus"]:
        return redirect(url_for("exam_focus_page", session_id=session_id))

    md_content = export_exam_focus_markdown(data["exam_focus"])
    filename = f"考试重点_{data['source']['filename']}.md"

    return send_file(
        _create_temp_file(md_content),
        mimetype="text/markdown",
        as_attachment=True,
        download_name=filename
    )


def _create_temp_file(content):
    """创建临时文件用于导出"""
    import tempfile
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                      suffix=".md", delete=False)
    tmp.write(content)
    tmp.close()
    return tmp.name


# ─── API Key 配置 ───

@app.route("/config/api_key", methods=["POST"])
def save_api_key():
    """保存 API Key（保留 .env 中的其他配置）"""
    try:
        data = request.get_json()
        api_key = data.get("api_key", "").strip()
        if not api_key:
            return jsonify({"success": False, "error": "API Key 不能为空"})

        env_path = os.path.join(os.path.dirname(__file__), ".env")

        # 读取现有配置，保留非 DEEPSEEK 行
        existing_lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.startswith("DEEPSEEK_API_KEY="):
                        existing_lines.append(line)

        # 写入新配置（保留其他配置）
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(f"DEEPSEEK_API_KEY={api_key}\n")
            f.writelines(existing_lines)

        # 更新当前进程的环境变量
        os.environ["DEEPSEEK_API_KEY"] = api_key
        import importlib
        importlib.reload(config)

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ─── 模板全局变量 ───

@app.context_processor
def inject_globals():
    """向所有模板注入全局变量"""
    from config import DEEPSEEK_API_KEY
    api_key_configured = bool(DEEPSEEK_API_KEY) and DEEPSEEK_API_KEY != "sk-YOUR_API_KEY_HERE"
    return dict(api_key_configured=api_key_configured)


@app.route("/check_api_key")
def check_api_key():
    """检查 API Key 是否已配置"""
    from config import DEEPSEEK_API_KEY
    configured = bool(DEEPSEEK_API_KEY) and DEEPSEEK_API_KEY != "sk-YOUR_API_KEY_HERE"
    return jsonify({"configured": configured})


# ─── 状态查询 API ───

@app.route("/status/<session_id>")
def get_status(session_id):
    """获取处理状态（用于前端轮询）"""
    data = get_session_data(session_id)
    status_data = data.get("status", {})
    return jsonify({
        "status": status_data.get("status", "unknown"),
        "steps": status_data.get("steps", {}),
        "error": status_data.get("error")
    })


# ─── 流程图 ───

@app.route("/flowcharts")
def flowcharts_page():
    """展示学习助手流程图与工作流"""
    return send_from_directory("flowcharts", "学习助手流程图与工作流.html")


# ─── 启动 ───

if __name__ == "__main__":
    import webbrowser
    import sys
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    print("""
    +==========================================+
    |   大学生学习助手 (Study Assistant)          |
    |   正在启动...                              |
    +==========================================+
    """)
    print(f"  -> 访问地址: http://{config.HOST}:{config.PORT}")
    print(f"  -> 上传目录: {config.UPLOAD_FOLDER}")
    print(f"  -> 数据目录: {config.DATA_FOLDER}")

    # 自动打开浏览器
    webbrowser.open(f"http://{config.HOST}:{config.PORT}")

    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
