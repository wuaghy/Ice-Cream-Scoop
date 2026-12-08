import os
from pathlib import Path
from dotenv import load_dotenv

# Tải cấu hình từ .env
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Crawler settings
HEADLESS = os.getenv("CRAWLER_HEADLESS", "True").lower() in ("true", "1", "yes")
MAX_REQUESTS = int(os.getenv("CRAWLER_MAX_REQUESTS", "20"))
MAX_CONCURRENCY = int(os.getenv("CRAWLER_MAX_CONCURRENCY", "5"))
BROWSER_TYPE = os.getenv("CRAWLER_BROWSER_TYPE", "chromium")

# Laya settings
LAYA_DEVICE = os.getenv("LAYA_DEVICE", "auto")
LAYA_PRELOAD = os.getenv("LAYA_PRELOAD", "True").lower() in ("true", "1", "yes")
LAYA_DEFAULT_MODEL = os.getenv("LAYA_DEFAULT_MODEL", "multilingual")
MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE", "0.75"))
SPAM_THRESHOLD = float(os.getenv("SPAM_THRESHOLD", "0.60"))
