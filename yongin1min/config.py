import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
OUTPUT, LOGS, DATA = ROOT / "output", ROOT / "logs", ROOT / "data"
for _d in (OUTPUT, LOGS, DATA):
    _d.mkdir(exist_ok=True)
HISTORY_FILE = DATA / "posted_history.json"
HANDLE = "@yongin_1min_info"
MODEL = "claude-opus-5-5"


def env(name: str) -> str:
    return (os.getenv(name) or "").strip()


IG_USERNAME = env("IG_USERNAME")
