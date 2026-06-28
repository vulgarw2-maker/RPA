"""大学生学习助手 - 配置文件"""
import os
from dotenv import load_dotenv

load_dotenv()

# DeepSeek API 配置
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

# 飞书多维表格配置
FEISHU_APP_ID = os.getenv("FEISHU_APP_ID", "")
FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET", "")
FEISHU_BITABLE_TOKEN = os.getenv("FEISHU_BITABLE_TOKEN", "")

# 应用配置
SECRET_KEY = os.urandom(24).hex()
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
DATA_FOLDER = os.path.join(os.path.dirname(__file__), "data")
MAX_CONTENT_LENGTH = 30 * 1024 * 1024  # 30MB 上传限制

# 支持的文件类型
ALLOWED_EXTENSIONS = {
    "pdf", "docx", "pptx", "txt", "md",
    "jpg", "jpeg", "png", "bmp", "tiff"
}

# 服务器配置
HOST = "0.0.0.0"
PORT = 5002
DEBUG = False
