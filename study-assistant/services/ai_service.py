"""AI 服务模块 - 封装 DeepSeek API 调用"""
import json
import requests
from config import DEEPSEEK_API_KEY, DEEPSEEK_API_URL, DEEPSEEK_MODEL


def call_deepseek(prompt, temperature=0.3, max_tokens=4096):
    """调用 DeepSeek API"""
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == "sk-YOUR_API_KEY_HERE":
        return {"error": "请先配置 DeepSeek API Key"}

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": "你是一个专业的学科知识分析助手。请严格按用户要求的格式返回，不要有多余的说明文字。"},
            {"role": "user", "content": prompt}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        resp = requests.post(DEEPSEEK_API_URL, headers=headers,
                             json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        return {"content": content}
    except requests.exceptions.Timeout:
        return {"error": "API 请求超时，请检查网络连接"}
    except requests.exceptions.ConnectionError:
        return {"error": "无法连接到 DeepSeek API，请检查网络"}
    except requests.exceptions.HTTPError as e:
        return {"error": f"API HTTP 错误: {e.response.status_code}"}
    except (KeyError, json.JSONDecodeError) as e:
        return {"error": f"API 响应解析失败: {str(e)}"}
    except Exception as e:
        return {"error": f"未知错误: {str(e)}"}


# ─── Prompt 模板 ───

PROMPT_EXTRACT_KNOWLEDGE = """你是一个专业的学科知识分析专家。请分析以下学习资料全文，提取所有核心知识点。

对每个知识点，按以下 JSON 格式返回（严格 JSON 数组，不要多余文字）：
[
  {{
    "name": "知识点名称（简洁）",
    "description": "详细描述（2-3句话）",
    "importance": "⭐⭐⭐" 或 "⭐⭐" 或 "⭐",
    "chapter": "所属章节/专题名称",
    "category": "概念/公式/定理/方法/其他"
  }}
]

要求：
- 提取 8-20 个核心知识点
- 重要程度 ⭐⭐⭐ 为必考/核心，⭐⭐ 为重要，⭐ 为了解
- 分类准确
- 确保 JSON 格式完全正确，可以被 json.loads 解析

学习资料全文如下：
"""


PROMPT_GENERATE_MINDMAP = """基于以下知识点列表，生成思维导图数据。

按章节层级组织成树状 JSON 结构，严格返回 JSON（不要多余文字）：
{{
  "name": "课程名称（从知识点的章节推断）",
  "children": [
    {{
      "name": "章节1",
      "children": [
        {{"name": "知识点1", "value": 重要程度数字1-5}},
        {{"name": "知识点2", "value": 重要程度数字1-5}}
      ]
    }}
  ]
}}

知识点列表：
{knowledge_json}
"""


PROMPT_EXAM_FOCUS = """你是一个考试备考专家。基于以下知识点列表，生成一份完整的考试重点分析报告。

请用 Markdown 格式返回，包含以下各部分（用三级标题分隔）：

### 一、高频考点（Top 5-8）
列出最可能考的知识点，每个包含：考点名称、重要程度🔥/⚡、考察概率百分比、考察题型建议。

### 二、难度分布
用文字描述基础题/中等题/难题的分布比例和建议。

### 三、各题型高效复习建议

#### 🎯 选择题复习策略
- 核心方法
- 易混淆点处理技巧
- 刷题建议

#### ✅ 判断题复习策略
- 核心方法
- 常见陷阱识别
- 刷题建议

#### ✍️ 简答题复习策略
- 核心方法
- 得分点组织技巧
- 刷题建议

#### 📊 计算/论述题复习策略
- 核心方法
- 解题步骤模板
- 刷题建议

### 四、复习路线图
建议的周计划学习路线（4周）

### 五、易错点预警
列出 3-5 个最常见的理解误区和错误

知识点列表：
{knowledge_json}
"""


def extract_knowledge(full_text):
    """提取知识点"""
    prompt = PROMPT_EXTRACT_KNOWLEDGE + full_text
    return call_deepseek(prompt, temperature=0.2, max_tokens=4096)


def generate_mindmap(knowledge_json_str):
    """生成思维导图"""
    prompt = PROMPT_GENERATE_MINDMAP.format(knowledge_json=knowledge_json_str)
    return call_deepseek(prompt, temperature=0.3, max_tokens=4096)


def generate_exam_focus(knowledge_json_str):
    """生成考试重点"""
    prompt = PROMPT_EXAM_FOCUS.format(knowledge_json=knowledge_json_str)
    return call_deepseek(prompt, temperature=0.4, max_tokens=4096)


# ─── Prompt 5: 习题生成 ───

PROMPT_EXERCISES = """你是学科考试出题专家。基于以下知识点列表，生成 10 道练习题。

题型配比：
- 选择题 5 道（四选一）
- 判断题 3 道
- 简答题 2 道（含参考答案得分点）

要求：
- 覆盖所有章节，难度从易到难分布
- 选择题和判断题以记忆理解题为主
- 简答题以综合应用题为主
- 每个题目关联到具体知识点

严格以 JSON 数组格式返回（不要多余文字），格式如下：
[
  {{
    "type": "choice",
    "question": "题目文本",
    "options": ["A. 选项A", "B. 选项B", "C. 选项C", "D. 选项D"],
    "answer": "A",
    "explanation": "解析说明",
    "knowledge_point": "关联知识点名称",
    "difficulty": "easy"
  }},
  {{
    "type": "judge",
    "question": "题目文本",
    "answer": "正确",
    "explanation": "解析说明",
    "knowledge_point": "关联知识点名称",
    "difficulty": "medium"
  }},
  {{
    "type": "short_answer",
    "question": "题目文本",
    "answer": "参考答案（含得分点标注）",
    "explanation": "评分标准说明",
    "knowledge_point": "关联知识点名称",
    "difficulty": "hard"
  }}
]

注意：判断题的 answer 只能是 "正确" 或 "错误"。

知识点列表：
{knowledge_json}
"""


# ─── Prompt 6: 批改分析 ───

PROMPT_GRADE = """你是批改老师。以下是学生的答题记录和每道题的参考答案，请逐题批改。

对每道题：
1. 判断学生答案是否正确
2. 如果错误，分析错误原因
3. 给出针对该知识点的学习建议

选择题/判断题：答案完全匹配即为正确，否则错误。
简答题：根据参考答案的得分点评估，给出分数和评语。

严格以 JSON 格式返回（不要多余文字）：
{{
  "results": [
    {{
      "index": 0,
      "is_correct": true,
      "student_answer": "学生的答案",
      "correct_answer": "正确答案",
      "explanation": "如果正确：正确解析；如果错误：错误原因分析",
      "suggestion": "针对该知识点的具体学习建议"
    }}
  ],
  "summary": {{
    "total": 10,
    "correct": 7,
    "wrong": 3,
    "accuracy": "70%",
    "weak_points": ["薄弱知识点1", "薄弱知识点2"],
    "overall_suggestion": "整体学习建议，列出优先级"
  }}
}}

答题记录：
{answer_json}

参考答案：
{reference_json}
"""


def generate_exercises(knowledge_json_str):
    """生成练习题"""
    prompt = PROMPT_EXERCISES.format(knowledge_json=knowledge_json_str)
    return call_deepseek(prompt, temperature=0.5, max_tokens=4096)


def grade_exercises(answer_json_str, reference_json_str):
    """批改习题"""
    prompt = PROMPT_GRADE.format(
        answer_json=answer_json_str,
        reference_json=reference_json_str
    )
    return call_deepseek(prompt, temperature=0.2, max_tokens=4096)
