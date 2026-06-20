"""
智文公文工作台 - 配置文件
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = DATA_DIR / "storage"
TEMP_DIR = DATA_DIR / "temp"
LOG_DIR = DATA_DIR / "logs"

for d in [DATA_DIR, STORAGE_DIR, TEMP_DIR, LOG_DIR]:
    d.mkdir(parents=True, exist_ok=True)


class Config:
    APP_NAME = "智文公文工作台"
    APP_VERSION = "1.0.0"

    HOST = "127.0.0.1"
    API_PORT = 8765
    WS_PORT = 8766

    BASE_DIR = BASE_DIR
    DATA_DIR = DATA_DIR
    STORAGE_DIR = STORAGE_DIR
    TEMP_DIR = TEMP_DIR
    LOG_DIR = LOG_DIR

    DATABASE_URL = f"sqlite:///{DATA_DIR / 'zhiwen.db'}"

    MAX_FILE_SIZE = 50 * 1024 * 1024
    ALLOWED_EXTENSIONS = {".docx", ".doc", ".txt", ".html", ".htm"}

    AI_MODELS = {
        "local_qwen": {
            "name": "本地通义千问",
            "base_url": "http://127.0.0.1:11434",
            "api_key": "",
            "model": "qwen2.5:7b",
        },
        "cloud_qwen": {
            "name": "云端通义千问",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": "",
            "model": "qwen-plus",
        },
        "cloud_deepseek": {
            "name": "云端DeepSeek",
            "base_url": "https://api.deepseek.com/v1",
            "api_key": "",
            "model": "deepseek-chat",
        },
    }

    DEFAULT_AI_MODEL = "local_qwen"

    GOV_STANDARD = {
        "page_margin_top": 37,
        "page_margin_bottom": 35,
        "page_margin_left": 28,
        "page_margin_right": 26,
        "title_font": "方正小标宋简体",
        "title_font_size": 22,
        "title_line_spacing": 28,
        "subtitle_font": "楷体_GB2312",
        "subtitle_font_size": 16,
        "h1_font": "黑体",
        "h1_font_size": 16,
        "h2_font": "楷体_GB2312",
        "h2_font_size": 16,
        "body_font": "仿宋_GB2312",
        "body_font_size": 16,
        "body_line_spacing": 28,
        "body_first_line_indent": 2,
    }


config = Config()
