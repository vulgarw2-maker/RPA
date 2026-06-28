# 🚀 大学生学习助手 — 部署指南

## 📋 部署清单

| 文件 | 用途 |
|------|------|
| `requirements.txt` | Python 依赖 |
| `Procfile` | 启动命令 |
| `render.yaml` | Render 配置文件 |

---

## 一、🌐 Netlify 部署（仅流程图静态页）

流程图 HTML 是纯静态文件，可以直接部署到 Netlify：

### 方法 A：拖拽上传（最简单）
```
1. 打开 https://app.netlify.com
2. 登录（可用 GitHub 账号）
3. 将以下文件拖拽到浏览器的拖拽区域：
   📄 flowcharts/index.html
4. 几秒后获得链接：
   https://xxxxx.netlify.app
```

### 方法 B：连接 GitHub
```
1. 把 flowcharts/ 文件夹推送到 GitHub 仓库
2. Netlify → Add new site → Import from GitHub
3. 选择仓库
4. 部署设置：
   - Build command: 留空
   - Publish directory: flowcharts/
5. 点击 Deploy
```

> ⚠️ Netlify **不支持** Python Flask 运行，所以只能部署静态页面。

---

## 二、☁️ Render 部署（推荐 · 完整 Flask 应用）

Render 有免费额度（每月 750 小时），完美支持 Flask。

### 步骤

```
1. 注册 https://render.com （GitHub 登录）
2. 点击 "New +" → "Web Service"
3. 连接你的 GitHub 仓库
4. 填写配置：
```

| 字段 | 值 |
|------|-----|
| Name | `study-assistant` |
| Environment | `Python 3` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn app:app -b 0.0.0.0:$PORT` |
| Plan | **Free**（够用） |

```
5. 添加环境变量（Environment Variables）：
```

| 变量 | 说明 |
|------|------|
| `PYTHON_VERSION` | `3.11.0` |
| `DEEPSEEK_API_KEY` | 你的 DeepSeek API Key |
| `FEISHU_APP_ID` | （可选）飞书 App ID |
| `FEISHU_APP_SECRET` | （可选）飞书 App Secret |

```
6. 点击 "Create Web Service"
7. 等待 3-5 分钟部署完成
8. 访问 https://study-assistant.onrender.com
```

### 本地推送到 GitHub 的命令

```bash
cd study-assistant
git init
git add .
git commit -m "初始提交"
git remote add origin https://github.com/你的用户名/study-assistant.git
git push -u origin main
```

---

## 三、🐍 PythonAnywhere 部署（免费 · 适合新手）

### 步骤

```
1. 注册 https://www.pythonanywhere.com （免费账号）
2. 进入 Dashboard → "Upload a file"
   上传整个 study-assistant 项目文件
3. 打开 Bash 控制台，运行：
```

```bash
pip install --user flask PyMuPDF python-docx python-pptx Pillow requests python-dotenv markdown gunicorn
```

```
4. 进入 Web 选项卡：
   - 点击 "Add a new web app"
   - 选择 "Manual configuration" → "Python 3.10"
   - 在 "Code" 部分：
     - Source code: /home/你的用户名/study-assistant
     - Working directory: /home/你的用户名/study-assistant
   - 在 "WSGI configuration file" 中替换为：
```

```python
import sys
path = '/home/你的用户名/study-assistant'
if path not in sys.path:
    sys.path.append(path)
from app import app as application
```

```
5. 添加环境变量（Web → Environment variables）：
   DEEPSEEK_API_KEY = sk-xxxxxxxx
6. 点击 Reload
7. 访问 https://你的用户名.pythonanywhere.com
```

---

## 四、🚂 Railway 部署（简单快速）

```
1. 注册 https://railway.app （GitHub 登录）
2. New Project → Deploy from GitHub repo
3. 选择 study-assistant 仓库
4. 设置环境变量：
   - DEEPSEEK_API_KEY
5. Railway 自动检测 Python 并部署
6. 获得 https://study-assistant.up.railway.app
```

---

## 五、🪁 Fly.io 部署（Docker 方式）

### 1. 创建 Dockerfile

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["gunicorn", "app:app", "-b", "0.0.0.0:8080"]
```

### 2. 部署命令

```bash
flyctl launch
flyctl secrets set DEEPSEEK_API_KEY=sk-xxxx
flyctl deploy
```

---

## ⚙️ 部署后的配置

应用部署后，访问首页：
```
https://你的域名/
```

1. 点击右上角 **⚙️ 设置**
2. 输入 **DeepSeek API Key**
3. （可选）配置飞书 App ID + Secret
4. 上传学习资料，开始使用！

---

## 📁 目录结构（部署版）

```
study-assistant/
├── app.py              # 主应用
├── config.py           # 配置
├── requirements.txt    # 依赖清单 ✅ 已创建
├── Procfile            # 启动命令 ✅ 已创建
├── render.yaml         # Render 配置 ✅ 已创建
├── services/           # 服务层
│   ├── ai_service.py
│   ├── file_parser.py
│   ├── knowledge_service.py
│   ├── export_service.py
│   └── feishu_service.py
├── templates/          # 前端模板
├── static/             # 静态资源
├── data/               # 数据目录（自动创建）
├── uploads/            # 上传目录（自动创建）
└── flowcharts/
    └── index.html      # 流程图（可独立部署到 Netlify）
```
