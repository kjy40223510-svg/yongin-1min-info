"""중복 업로드 방지. 같은 글뿐 아니라 같은 내용의 재공지도 제목 유사도로 거릅니다."""
import json
import os
import re
from datetime import datetime
from difflib import SequenceMatcher

from .config import HISTORY_FILE


def norm(t: str) -> str:
    return re.sub(r"[^가-힣a-zA-Z]", "", re.sub(r"\([^)]*\)|\[[^\]]*\]", "", t))


def similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, norm(a), norm(b)).ratio() >= 0.72


class History:
    def __init__(self, path=HISTORY_FILE):
        self.path = path
        self.rows = json.loads(path.read_text("utf8")) if path.exists() else []

    def seen(self, n) -> bool:
        today = datetime.now().date().isoformat()
        return any((r["uid"] == n.uid and (r["status"] != "failed" or r["at"].startswith(today)))
                   # 실거래는 월·구별 uid가 고유하고 제목이 달마다 거의 같음 → 유사 제목으로 막으면 12월 비교 글이 안 나감(01/01)
                   or (not n.uid.startswith("apt:") and r["status"] not in ("skipped", "failed", "passed") and similar(r["title"], n.title))
                   for r in self.rows[-300:])

    def add(self, n, status: str, **extra):
        self.rows.append({"uid": n.uid, "title": n.title, "url": n.url, "status": status,
                          "at": datetime.now().isoformat(timespec="seconds"), **extra})
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.rows, ensure_ascii=False, indent=1), "utf8")
        os.replace(tmp, self.path)
