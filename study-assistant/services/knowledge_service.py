"""知识服务模块 - 协调文件解析 + AI 分析工作流"""
import os
import json
import uuid
from datetime import datetime

from config import DATA_FOLDER
from services.file_parser import parse_file
from services.ai_service import (
    extract_knowledge, generate_mindmap, generate_exam_focus,
    generate_exercises, grade_exercises
)


def create_session():
    """创建新的学习会话 ID"""
    return uuid.uuid4().hex[:12]


def get_session_dir(session_id):
    """获取会话数据目录"""
    return os.path.join(DATA_FOLDER, session_id)


def save_json(filepath, data):
    """保存 JSON 数据"""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_json(filepath):
    """加载 JSON 数据"""
    if not os.path.exists(filepath):
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def update_history(record):
    """更新学习历史"""
    history_path = os.path.join(DATA_FOLDER, "history.json")
    history = load_json(history_path) or []
    # 去重：相同 session_id 替换
    history = [h for h in history if h.get("session_id") != record["session_id"]]
    history.insert(0, record)
    # 只保留最近 20 条
    history = history[:20]
    save_json(history_path, history)


def process_upload(filepath):
    """上传文件后的完整处理流程"""
    session_id = create_session()
    session_dir = get_session_dir(session_id)
    os.makedirs(session_dir, exist_ok=True)

    # 1. 解析文件
    parse_result = parse_file(filepath)
    save_json(os.path.join(session_dir, "source.json"), parse_result)

    # 保存处理状态
    status = {
        "session_id": session_id,
        "filename": parse_result["filename"],
        "status": "parsed",
        "steps": {
            "parse": "done",
            "extract": "pending",
            "mindmap": "pending",
            "exam_focus": "pending"
        },
        "created_at": datetime.now().isoformat(),
        "error": parse_result.get("error")
    }
    save_json(os.path.join(session_dir, "status.json"), status)

    # 更新历史
    update_history({
        "session_id": session_id,
        "filename": parse_result["filename"],
        "file_type": parse_result["file_type"],
        "total_chars": parse_result["total_chars"],
        "created_at": status["created_at"],
        "status": "parsed"
    })

    return session_id


def run_extraction(session_id):
    """执行 AI 知识点提取"""
    session_dir = get_session_dir(session_id)
    source = load_json(os.path.join(session_dir, "source.json"))
    status = load_json(os.path.join(session_dir, "status.json"))

    if not source or source.get("error"):
        return {"error": source.get("error", "文件解析失败")}

    if not source.get("full_text"):
        return {"error": "文件内容为空，无法提取知识点"}

    # 更新状态
    status["steps"]["extract"] = "running"
    save_json(os.path.join(session_dir, "status.json"), status)

    # 调用 AI
    result = extract_knowledge(source["full_text"])

    if "error" in result:
        status["steps"]["extract"] = "failed"
        status["error"] = result["error"]
        save_json(os.path.join(session_dir, "status.json"), status)
        return result

    # 尝试解析 JSON
    content = result["content"]
    try:
        # 提取 JSON 数组（AI 可能包含 markdown 代码块）
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        knowledge_list = json.loads(json_str)
        if isinstance(knowledge_list, list):
            knowledge_list = {
                "knowledge_points": knowledge_list,
                "total": len(knowledge_list)
            }
    except (json.JSONDecodeError, IndexError):
        # JSON 解析失败，保存原始文本
        knowledge_list = {
            "knowledge_points": [],
            "raw_text": content,
            "total": 0,
            "parse_error": "AI 返回格式异常，已保存原始文本"
        }

    knowledge_list["filename"] = source.get("filename", "未知")
    knowledge_list["total_chars"] = source.get("total_chars", 0)

    save_json(os.path.join(session_dir, "knowledge.json"), knowledge_list)

    status["steps"]["extract"] = "done"
    status["status"] = "extracted"
    save_json(os.path.join(session_dir, "status.json"), status)

    # 更新历史
    update_history({
        "session_id": session_id,
        "filename": source["filename"],
        "file_type": source["file_type"],
        "total_chars": source["total_chars"],
        "created_at": status["created_at"],
        "status": "extracted",
        "knowledge_count": knowledge_list.get("total", 0)
    })

    return {"success": True, "data": knowledge_list}


def run_mindmap(session_id):
    """执行思维导图生成"""
    session_dir = get_session_dir(session_id)
    knowledge = load_json(os.path.join(session_dir, "knowledge.json"))
    status = load_json(os.path.join(session_dir, "status.json"))

    if not knowledge:
        return {"error": "请先提取知识点"}

    status["steps"]["mindmap"] = "running"
    save_json(os.path.join(session_dir, "status.json"), status)

    # 准备知识点 JSON 字符串
    kp_list = knowledge.get("knowledge_points", [])
    if not kp_list and knowledge.get("raw_text"):
        # 没有结构化数据，直接用原始文本
        knowledge_json_str = knowledge["raw_text"]
    else:
        knowledge_json_str = json.dumps(kp_list, ensure_ascii=False, indent=2)

    result = generate_mindmap(knowledge_json_str)

    if "error" in result:
        status["steps"]["mindmap"] = "failed"
        save_json(os.path.join(session_dir, "status.json"), status)
        return result

    # 尝试解析 JSON
    content = result["content"]
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        mindmap_data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        mindmap_data = {"raw": content, "parse_error": "AI 返回格式异常"}

    save_json(os.path.join(session_dir, "mindmap.json"), mindmap_data)

    status["steps"]["mindmap"] = "done"
    save_json(os.path.join(session_dir, "status.json"), status)

    return {"success": True, "data": mindmap_data}


def run_exam_focus(session_id):
    """执行考试重点分析"""
    session_dir = get_session_dir(session_id)
    knowledge = load_json(os.path.join(session_dir, "knowledge.json"))
    status = load_json(os.path.join(session_dir, "status.json"))

    if not knowledge:
        return {"error": "请先提取知识点"}

    status["steps"]["exam_focus"] = "running"
    save_json(os.path.join(session_dir, "status.json"), status)

    kp_list = knowledge.get("knowledge_points", [])
    if not kp_list and knowledge.get("raw_text"):
        knowledge_json_str = knowledge["raw_text"]
    else:
        knowledge_json_str = json.dumps(kp_list, ensure_ascii=False, indent=2)

    result = generate_exam_focus(knowledge_json_str)

    if "error" in result:
        status["steps"]["exam_focus"] = "failed"
        save_json(os.path.join(session_dir, "status.json"), status)
        return result

    exam_focus_data = {
        "raw_markdown": result["content"],
        "filename": knowledge.get("filename", "未知")
    }

    save_json(os.path.join(session_dir, "exam_focus.json"), exam_focus_data)

    status["steps"]["exam_focus"] = "done"
    status["status"] = "completed"
    save_json(os.path.join(session_dir, "status.json"), status)

    # 更新历史
    history_path = os.path.join(DATA_FOLDER, "history.json")
    history = load_json(history_path) or []
    for h in history:
        if h.get("session_id") == session_id:
            h["status"] = "completed"
    save_json(history_path, history)

    return {"success": True, "data": exam_focus_data}


def get_session_data(session_id):
    """获取会话的所有数据"""
    session_dir = get_session_dir(session_id)
    return {
        "source": load_json(os.path.join(session_dir, "source.json")),
        "knowledge": load_json(os.path.join(session_dir, "knowledge.json")),
        "mindmap": load_json(os.path.join(session_dir, "mindmap.json")),
        "exam_focus": load_json(os.path.join(session_dir, "exam_focus.json")),
        "exercises": load_json(os.path.join(session_dir, "exercises.json")),
        "exercise_result": load_json(os.path.join(session_dir, "exercise_result.json")),
        "status": load_json(os.path.join(session_dir, "status.json")),
    }


def get_history():
    """获取学习历史"""
    history_path = os.path.join(DATA_FOLDER, "history.json")
    return load_json(history_path) or []


def run_exercise_generation(session_id):
    """执行习题生成"""
    session_dir = get_session_dir(session_id)
    knowledge = load_json(os.path.join(session_dir, "knowledge.json"))

    if not knowledge:
        return {"error": "请先提取知识点"}

    kp_list = knowledge.get("knowledge_points", [])
    if not kp_list and knowledge.get("raw_text"):
        knowledge_json_str = knowledge["raw_text"]
    else:
        knowledge_json_str = json.dumps(kp_list, ensure_ascii=False, indent=2)

    result = generate_exercises(knowledge_json_str)

    if "error" in result:
        return result

    # 尝试解析 JSON
    content = result["content"]
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        exercises = json.loads(json_str)
        if isinstance(exercises, list):
            exercise_data = {
                "exercises": exercises,
                "total": len(exercises),
                "filename": knowledge.get("filename", "未知")
            }
        else:
            exercise_data = {
                "exercises": [],
                "raw_text": content,
                "total": 0,
                "parse_error": "AI 返回格式异常"
            }
    except (json.JSONDecodeError, IndexError):
        exercise_data = {
            "exercises": [],
            "raw_text": content,
            "total": 0,
            "parse_error": "AI 返回格式异常，已保存原始文本"
        }

    save_json(os.path.join(session_dir, "exercises.json"), exercise_data)
    return {"success": True, "data": exercise_data}


def run_exercise_grading(session_id, answers):
    """执行习题批改"""
    session_dir = get_session_dir(session_id)
    exercises_data = load_json(os.path.join(session_dir, "exercises.json"))

    if not exercises_data or not exercises_data.get("exercises"):
        return {"error": "请先生成习题"}

    exercises = exercises_data["exercises"]

    # 构造参考答案 JSON
    reference_list = []
    for i, ex in enumerate(exercises):
        reference_list.append({
            "index": i,
            "type": ex.get("type", ""),
            "question": ex.get("question", ""),
            "answer": ex.get("answer", ""),
            "explanation": ex.get("explanation", ""),
            "knowledge_point": ex.get("knowledge_point", "")
        })

    answer_json_str = json.dumps(answers, ensure_ascii=False, indent=2)
    reference_json_str = json.dumps(reference_list, ensure_ascii=False, indent=2)

    result = grade_exercises(answer_json_str, reference_json_str)

    if "error" in result:
        return result

    # 尝试解析 JSON
    content = result["content"]
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        grade_result = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        grade_result = {"raw_text": content, "parse_error": "AI 返回格式异常"}

    grade_result["answers"] = answers
    save_json(os.path.join(session_dir, "exercise_result.json"), grade_result)
    return {"success": True, "data": grade_result}
