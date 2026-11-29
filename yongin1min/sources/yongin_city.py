import re

from ..models import Notice
from .base import Source, clean, to_date

BASE = "https://www.yongin.go.kr/user/bbs/"


class YonginBoard(Source):
    """용인시청 공통 게시판 (새소식 / 보도자료 / 보건소 / 반도체)"""
    label = "용인특례시청"

    def __init__(self, name, code, extra="", default_theme=None):
        super().__init__()
        self.name, self.code, self.extra, self.default_theme = name, code, extra, default_theme

    def list(self):
        s = self.soup(f"{BASE}BD_selectBbsList.do?q_bbsCode={self.code}{self.extra}")
        best = {}
        for a in s.select('a[href*="q_bbscttSn="]'):
            sn = re.search(r"q_bbscttSn=(\d{8,})", a["href"])
            title = " ".join(a.get_text(" ").split())
            if not sn or "q_bbsCode=" not in a["href"] or len(title) < 6:
                continue
            key, d = sn[1], sn[1][:8]
            if key not in best or len(title) > len(best[key].title):
                best[key] = Notice(f"yongin:{key}", title, self.abs(BASE, a["href"]),
                                   to_date(f"{d[:4]}-{d[4:6]}-{d[6:]}"), self.label, self.name,
                                   theme=self.default_theme)
        return list(best.values())

    def detail(self, n):
        v = self.soup(n.url).select_one(".t_view")
        pdfs = [self.abs(n.url, a["href"]) for a in (v.select('a[href*="ND_fileDownload"]') if v else [])
                if a.get_text().strip().lower().endswith(".pdf")][:2]
        text = clean(v)
        for p in pdfs:
            text += "\n[첨부]\n" + self.pdf_text(p)
        return text
