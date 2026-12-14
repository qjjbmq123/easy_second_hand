# -*- coding: utf-8 -*-
"""全局配置：从 .env 读取并给出默认值；密钥只存 .env，不入库。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # 项目根目录


def _load_env():
    """极简 .env 解析，避免强依赖 python-dotenv。已存在环境变量优先。"""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    with open(env_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_env()


def _get(key, default=""):
    return os.environ.get(key, default)


# ---------- 基础服务 ----------
SECRET_KEY = _get("SECRET_KEY", "easy-second-hand-dev-secret-change-me")
TOKEN_EXPIRE_DAYS = int(_get("TOKEN_EXPIRE_DAYS", "7"))
HOST = _get("HOST", "127.0.0.1")
PORT = int(_get("PORT", "8000"))

# ---------- 数据目录 ----------
DATA_ROOT = _get("DATA_ROOT", str(BASE_DIR / "data"))
DB_PATH = _get("DB_PATH", str(Path(DATA_ROOT) / "app.db"))
UPLOAD_DIR = Path(DATA_ROOT) / "upload"
FAISS_DIR = Path(DATA_ROOT) / "faiss"
FAISS_INDEX_PATH = FAISS_DIR / "index.bin"        # FAISS 二进制索引
FAISS_TEMP_INDEX_PATH = FAISS_DIR / "index_temp.bin"
FAISS_FALLBACK_PATH = FAISS_DIR / "index.json"    # 无 faiss 时的 JSON 兜底向量库

# ---------- AI 模式 ----------
# mock=离线模拟（默认，无需任何密钥）；real=调用真实大模型
AI_MODE = _get("AI_MODE", "mock").lower()
# 真实模式下的大模型提供方：dashscope | ollama
LLM_PROVIDER = _get("LLM_PROVIDER", "dashscope").lower()
DASHSCOPE_API_KEY = _get("DASHSCOPE_API_KEY", "")
DASHSCOPE_MODEL = _get("DASHSCOPE_MODEL", "qwen-plus")
DASHSCOPE_BASE_URL = _get("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
DASHSCOPE_EMBED_MODEL = _get("DASHSCOPE_EMBED_MODEL", "text-embedding-v2")
OLLAMA_BASE_URL = _get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = _get("OLLAMA_MODEL", "qwen2.5:7b")
TAVILY_API_KEY = _get("TAVILY_API_KEY", "")
MINERU_TOKEN = _get("MINERU_TOKEN", "")

# ---------- 向量检索 ----------
EMBED_DIM = int(_get("EMBED_DIM", "256"))
KB_TOP_K = int(_get("KB_TOP_K", "6"))
SIM_THRESHOLD = float(_get("SIM_THRESHOLD", "0.0"))

# ---------- AI 配额默认值 ----------
DEFAULT_GEN_CONTENT_QUOTA = int(_get("DEFAULT_GEN_CONTENT_QUOTA", "20"))
DEFAULT_ESTIMATE_QUOTA = int(_get("DEFAULT_ESTIMATE_QUOTA", "15"))
# 同一手机号最多可注册的账号数
MAX_ACCOUNTS_PER_PHONE = int(_get("MAX_ACCOUNTS_PER_PHONE", "1"))
# 管理员统一重置密码
ADMIN_RESET_PASSWORD = _get("ADMIN_RESET_PASSWORD", "p123456")

# ---------- 上传限制 ----------
MAX_IMAGE_MB = int(_get("MAX_IMAGE_MB", "10"))
MAX_PDF_MB = int(_get("MAX_PDF_MB", "100"))
ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"}
ALLOWED_PDF_EXT = {".pdf"}
