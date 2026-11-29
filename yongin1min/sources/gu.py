import re

from ..models import Notice
from .base import Source, clean, to_date


class Cheoin(Source):
    name, label = "cheoin", "용인시 처인구청"
    BASE = "https://www.cheoingu.go.kr/home/"

    def list(self):
        s = self.soup(self.BASE + "boardList.do?brd_mgrno=256&menu_no=969")
        out = []
        for a in s.select('a[href*="fView"]'):
            no = re.search(r"'(\d+)'", a["href"])[1]
            out.append(Notice(f"cheoin:{no}", " ".join(a.get_text().split()),
                              f"{self.BASE}boardView.do?menu_no=969&brd_mgrno=256&brd_no={no}",
                              to_date(a.find_parent("tr").get_text(" ")), self.label, self.name))
        return out

    def detail(self, n):
        return clean(self.soup(n.url).select_one("table.view"))


class GuHome(Source):
    """기흥·수지구청: 메인 화면의 소식 목록(li > a + 날짜)을 읽습니다."""

    def __init__(self, name, label, base, encoding):
        super().__init__()
        self.name, self.label, self.base, self.encoding = name, label, base, encoding

    def list(self):
        out, seen = [], set()
        for a in self.soup(self.base, self.encoding).select('li a[href*="board_idx="], li a[href*="com02.asp?no="]'):
            url = self.abs(self.base, a["href"])
            idx = re.search(r"(?:board_idx|[?]no)=([^&]+)", url)
            try:
                d = to_date(a.find_parent("li").get_text(" "))
            except ValueError:
                continue
            if not idx or idx[1] in seen:
                continue
            seen.add(idx[1])
            title = re.sub(r"20\d\d\.\d\d?\.\d\d?", "", " ".join(a.get_text(" ").split())).strip()
            out.append(Notice(f"{self.name}:{idx[1]}", title, url, d, self.label, self.name))
        return out

    def detail(self, n):
        s = self.soup(n.url, self.encoding)
        for sel in (".boadReadContent", ".board_view",".bbs_view", ".view", "#contents", "#content", "#container"):
            if s.select_one(sel):
                return clean(s.select_one(sel))
        return clean(None)
