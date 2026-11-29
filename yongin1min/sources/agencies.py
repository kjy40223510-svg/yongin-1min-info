import re

from ..models import Notice
from .base import Source, clean, to_date


class Yuc(Source):
    name, label = "yuc", "용인도시공사"
    BASE = "https://www.yuc.co.kr/www/brd/m_432/"

    def list(self):
        out = {}
        for a in self.soup(self.BASE + "list.do").select('td a[href*="view.do?seq="]'):
            no = re.search(r"seq=(\d+)", a["href"])[1]
            out[no] = Notice(f"yuc:{no}", " ".join(a.get_text().split()), f"{self.BASE}view.do?seq={no}",
                             to_date(a.find_parent("tr").get_text(" ")), self.label, self.name)
        return list(out.values())

    def detail(self, n):
        return clean(self.soup(n.url).select_one(".article_detail"))


class Yicf(Source):
    name, label = "yicf", "용인문화재단"
    Q = "bbsId=notice_main&menuNo=050000&subMenuNo=050100&thirdMenuNo=050101"
    BASE = "https://www.yicf.or.kr/cop/bbs/"

    def list(self):
        out = {}
        for a in self.soup(f"{self.BASE}selectBoardList.do?{self.Q}").select('a[onclick*="fn_inqire_notice"]'):
            no = re.search(r"'(\d+)'", a["onclick"])[1]
            out[no] = Notice(f"yicf:{no}", " ".join(a.get_text().split()),
                             f"{self.BASE}selectBoardArticle.do?{self.Q}&nttId={no}",
                             to_date(a.find_parent("tr").get_text(" ")), self.label, self.name)
        return list(out.values())

    def detail(self, n):
        return clean(self.soup(n.url).select_one(".bbs_view_wrap"))
