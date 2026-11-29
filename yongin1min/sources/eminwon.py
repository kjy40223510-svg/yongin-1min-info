import re

from ..models import Notice
from .base import Source, clean, to_date

U = ("https://eminwon.yongin.go.kr/emwp/gov/mogaha/ntis/web/ofr/action/OfrAction.do?jndinm=OfrNotAncmtEJB"
     "&context=NTIS&homepage_pbs_yn=Y&subCheck=Y")


class Gosi(Source):
    """용인시 고시/공고 (새올 전자민원)"""
    name, label = "gosi", "용인특례시청"

    def list(self):
        s = self.soup(U + "&method=selectListOfrNotAncmt&methodnm=selectListOfrNotAncmtHomepage"
                      "&ofr_pageSize=30&not_ancmt_se_code=01,02,03,04,05&initValue=Y&countYn=Y&list_gubun=A&epcCheck=Y")
        out = []
        for a in s.select('a[onclick*="searchDetail"]'):
            no = re.search(r"'(\d+)'", a["onclick"])[1]
            tds = [t.get_text(strip=True) for t in a.find_parent("tr").find_all("td", recursive=False)]
            out.append(Notice(f"gosi:{no}", a.get_text(strip=True),
                              U + f"&method=selectOfrNotAncmt&methodnm=selectOfrNotAncmtRegst&not_ancmt_mgt_no={no}",
                              to_date(tds[4]), self.label, self.name, dept=tds[3]))
        return out

    def detail(self, n):
        s = self.soup(n.url)
        return clean(s.select_one("#contentDiv") or s.body)
