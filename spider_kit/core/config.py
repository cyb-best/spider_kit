import os
from pathlib import Path
from dotenv import load_dotenv
'''
使用 python-dotenv 的 load_dotenv() 在启动时自动加载根目录的 .env 文件到环境变量中，
默认不会覆盖系统已有的同名环境变量。
'''
# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"

# 自动确保输出目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 加载项目根目录下的 .env 文件
load_dotenv(BASE_DIR / ".env")


def get_env(key: str, default: str = "") -> str:
    """读取环境变量，去除首尾多余空白。"""
    return (os.getenv(key) or default).strip()


# 通用默认请求参数
DEFAULT_HTTP_ENGINE = get_env("HTTP_ENGINE", "requests")
DEFAULT_IMPERSONATE = get_env("IMPERSONATE", "chrome")
DEFAULT_PROXY_URL = get_env("PROXY_URL", "")
DEFAULT_TIMEOUT = 15
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/158.0.0.0 Safari/537.36"
)