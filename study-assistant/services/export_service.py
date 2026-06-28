"""导出服务模块"""
import json
import os
from datetime import datetime


def export_knowledge_markdown(knowledge_data):
    """导出知识点为 Markdown"""
    lines = [
        f"# 知识点清单 - {knowledge_data.get('filename', '未知')}",
        f"> 导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> 共 {knowledge_data.get('total', 0)} 个知识点",
        "",
    ]

    kp_list = knowledge_data.get("knowledge_points", [])
    if not kp_list and knowledge_data.get("raw_text"):
        lines.append(knowledge_data["raw_text"])
        return "\n".join(lines)

    # 按重要性分组
    by_importance = {"⭐⭐⭐": [], "⭐⭐": [], "⭐": []}
    for kp in kp_list:
        imp = kp.get("importance", "⭐")
        if imp not in by_importance:
            imp = "⭐"
        by_importance[imp].append(kp)

    for imp_label in ["⭐⭐⭐", "⭐⭐", "⭐"]:
        items = by_importance[imp_label]
        if not items:
            continue
        level_name = {"⭐⭐⭐": "🔴 核心必考", "⭐⭐": "🟡 重要", "⭐": "🟢 了解"}[imp_label]
        lines.append(f"## {level_name}（{len(items)}个）\n")
        for kp in items:
            lines.append(f"### {kp['name']}")
            lines.append(f"- **描述**：{kp.get('description', '无')}")
            lines.append(f"- **章节**：{kp.get('chapter', '无')}")
            lines.append(f"- **分类**：{kp.get('category', '其他')}")
            lines.append("")

    return "\n".join(lines)


def export_exam_focus_markdown(exam_focus_data):
    """导出考试重点为 Markdown"""
    markdown_content = exam_focus_data.get("raw_markdown", "")
    header = f"# 考试重点分析报告\n> 资料：{exam_focus_data.get('filename', '未知')}\n> 导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
    return header + markdown_content


def export_mindmap_json(mindmap_data):
    """导出思维导图为 JSON 字符串"""
    return json.dumps(mindmap_data, ensure_ascii=False, indent=2)
