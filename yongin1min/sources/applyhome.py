from datetime import date, timedelta

from ..config import env
from ..models import Notice
from .base import Source, to_date


class ApplyHome(Source):
    """청약홈 용인 분양공고 (DATA_GO_KR_SERVICE_KEY 필요)"""
    name, label = "applyhome", "청약홈"
    URL = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/getAPTLttotPblancDetail"
    FIELDS = (("주택명", "HOUSE_NM"), ("위치", "HSSPLY_ADRES"), ("공급세대수", "TOT_SUPLY_HSHLDCO"),
              ("모집공고일", "RCRIT_PBLANC_DE"), ("청약접수 시작", "RCEPT_BGNDE"), ("청약접수 종료", "RCEPT_ENDDE"),
              ("당첨자 발표", "PRZWNER_PRESNATN_DE"), ("계약 시작", "CNTRCT_CNCLS_BGNDE"),
              ("입주예정월", "MVN_PREARNGE_YM"), ("시행사", "BSNS_MBY_NM"))

    def list(self):
        key = env("DATA_GO_KR_SERVICE_KEY")
        if not key:
            return []
        r = self.s.get(self.URL, timeout=25, params={
            "page": 1, "perPage": 300, "serviceKey": key, "cond[SUBSCRPT_AREA_CODE_NM::EQ]": "경기",
            "cond[RCRIT_PBLANC_DE::GTE]": str(date.today() - timedelta(days=14))})
        if not r.ok:
            raise RuntimeError(f"청약홈 HTTP {r.status_code}")   # URL(키 포함)을 로그에 남기지 않음
        out = []
        for d in r.json().get("data", []):
            if "용인" not in (d.get("HSSPLY_ADRES") or ""):
                continue
            body = "\n".join(f"{k}: {d.get(c)}" for k, c in self.FIELDS if d.get(c))
            out.append(Notice(f"applyhome:{d['PBLANC_NO']}", f"{d['HOUSE_NM']} 청약 모집공고", d.get("PBLANC_URL", ""),
                              to_date(d["RCRIT_PBLANC_DE"]), self.label, self.name, body=body, theme="estate"))
        return out

    def detail(self, n):
        return n.body
