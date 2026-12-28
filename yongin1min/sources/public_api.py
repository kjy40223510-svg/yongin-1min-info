"""공공데이터포털 API 글감
- Apt: 국토교통부 아파트 매매·전월세 실거래가 → "11월 수지구 아파트 매매 최고가 TOP3 · 84㎡ 시세" (구 3곳 × 매매/전세)
- Gov24: 행정안전부 대한민국 공공서비스(혜택) 정보 → 지금 신청할 수 있는 용인시·경기도 혜택
본문은 API 값을 그대로 옮긴 사실과 그 값으로 계산한 건수·중간값만 씀 (사실 검수가 본문 인용으로 숫자를 대조함)."""
import re
import statistics
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from urllib.parse import unquote

from ..config import env
from ..models import Notice
from .base import Source

GU = {"41461": "처인구", "41463": "기흥구", "41465": "수지구"}
RTMS = "https://apis.data.go.kr/1613000/"
NOTE = ("※ 실거래 신고 기한이 계약 후 30일이라 이후 신고분이 더 늘 수 있어요. 해제(취소)된 거래는 뺐어요. "
        "출처: 국토교통부 실거래가 공개시스템(공공데이터포털 API).")


def won(man: int) -> str:
    """만원 단위 → '9억 7,000만원'"""
    eok, rest = divmod(man, 10000)
    return (f"{eok}억" + (f" {rest:,}만원" if rest else "원")) if eok else f"{rest:,}만원"


def _key():
    return unquote(env("DATA_GO_KR_SERVICE_KEY"))


class Apt(Source):
    name, label = "apt", "국토교통부 실거래가"

    def _items(self, op, gu, ym):
        try:
            r = self.s.get(RTMS + op, timeout=(10, 40), params=dict(serviceKey=_key(), LAWD_CD=gu, DEAL_YMD=ym, numOfRows=1000, pageNo=1))
            return [{c.tag: (c.text or "").strip() for c in it} for it in ET.fromstring(r.content).iter("item")]
        except Exception as e:   # 주소에 키가 들어 있어 원문 오류는 남기지 않음
            raise RuntimeError(f"실거래가 API: {type(e).__name__}") from None

    def list(self):
        if not env("DATA_GO_KR_SERVICE_KEY"):
            return []
        today = date.today()
        first = today.replace(day=1) - timedelta(days=1)   # 지난달 (신고가 거의 다 들어온 달)
        ym, m = f"{first:%Y%m}", first.month
        out, med = [], {}
        for gu, gname in GU.items():
            tr = [x for x in self._items("RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade", gu, ym) if not x.get("cdealType")]
            if len(tr) >= 10:
                out.append(self._trade(gu, gname, ym, m, tr, today))
            s = sorted(int(x["dealAmount"].replace(",", "")) for x in tr if 84 <= float(x["excluUseAr"]) < 86)
            if len(s) >= 5:
                med[gname] = (int(statistics.median(s)), len(s))
            rent = [x for x in self._items("RTMSDataSvcAptRent/getRTMSDataSvcAptRent", gu, ym) if x.get("monthlyRent", "0") in ("0", "")]
            if len(rent) >= 10:
                out.append(self._rent(gu, gname, ym, m, rent, today))
        if len(med) == 3:   # 12/28 벤치마킹: 동네 비교·정체성 글이 댓글 논쟁을 만듦 → 사실(실거래 중간값)로 3개 구 비교
            out.append(self._compare(ym, m, med, today))
        for f in (self._week, self._jump):
            try:
                n = f(today)
                if n:
                    out.append(n)
            except Exception:
                pass
        return out

    def _jump(self, today):
        """단지 하나 집중(12/14, sons.note 벤치: 단지 하나 + '1년 새 N억' 표지가 1~3만 조회).
        최근 3개월 vs 1년 전 같은 3개월, 전용 84㎡대 매매 중간값 차이가 가장 큰 단지 (양쪽 각 3건 이상)"""
        def months(back):
            d, out = today.replace(day=1), []
            for _ in range(3):
                d = (d - timedelta(days=1)).replace(day=1)
                out.append(d)
            return [x.replace(year=x.year - back) for x in out]
        amt = lambda x: int(x["dealAmount"].replace(",", ""))
        def collect(ms):
            by = {}
            for gu, gname in GU.items():
                for m in ms:
                    for x in self._items("RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade", gu, f"{m:%Y%m}"):
                        if not x.get("cdealType") and 84 <= float(x["excluUseAr"]) < 86:
                            by.setdefault((x["aptNm"], x["umdNm"], gname), []).append(x)
            return by
        now, ago = months(0), months(1)
        a, b = collect(now), collect(ago)
        rows = []
        for k, xs in a.items():
            ys = b.get(k, [])
            if len(xs) >= 3 and len(ys) >= 3:
                m1, m0 = int(statistics.median(map(amt, xs))), int(statistics.median(map(amt, ys)))
                rows.append((m1 - m0, k, xs, ys, m1, m0))
        if not rows:
            return None
        diff, (apt, dong, gname), xs, ys, m1, m0 = max(rows, key=lambda r: r[0])
        p = lambda ms: f"{ms[-1].year}년 {ms[-1].month}~{ms[0].month}월"
        top = max(xs, key=amt)
        body = "\n".join([f"{apt}({gname} {dong}) 전용 84㎡대 매매 실거래 중간값 비교 (국토교통부 실거래가, 해제 거래 제외)", "",
                          f"{p(ago)}: {len(ys)}건, 중간값 {won(m0)}",
                          f"{p(now)}: {len(xs)}건, 중간값 {won(m1)}",
                          f"차이: {'+' if diff >= 0 else '-'}{won(abs(diff))}", "",
                          f"최근 3개월 가장 높은 거래: {int(top['dealMonth'])}월 {int(top['dealDay'])}일 {top['floor']}층 {won(amt(top))}",
                          f"준공: {top.get('buildYear', '')}년", "",
                          f"용인 처인·기흥·수지에서 두 기간 모두 84㎡대 거래가 3건 이상인 단지 {len(rows)}곳 중 중간값 차이가 가장 큰 단지예요. 거래 몇 건의 중간값이라 시세 전체를 대표하지는 않아요.", "", NOTE])
        wk = today.isocalendar()
        return Notice(f"apt:jump:{wk[0]}-{wk[1]:02d}", f"[실거래 단지] {apt} 84㎡ 1년 새 중간값 {'+' if diff >= 0 else '-'}{won(abs(diff))}",
                      "https://rt.molit.go.kr/", today, self.label, self.name, body=body, theme="estate")

    def _week(self, today):
        """주간 연재: 이번 달 지금까지 신고된 용인 국민평형(84㎡대) 매매를 단지별로 — '우리 단지 얼마'에 답하는 공유용 글"""
        ym = f"{today:%Y%m}"
        rows = []
        for gu, gname in GU.items():
            rows += [dict(x, gname=gname) for x in self._items("RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade", gu, ym)
                     if not x.get("cdealType") and 84 <= float(x["excluUseAr"]) < 86]
        if len(rows) < 8:
            return None
        amt = lambda x: int(x["dealAmount"].replace(",", ""))
        by = {}
        for x in rows:
            by.setdefault((x["aptNm"], x["umdNm"], x["gname"]), []).append(x)
        ranked = sorted(by.items(), key=lambda kv: (-len(kv[1]), -max(int(v["dealDay"]) for v in kv[1])))[:8]
        lines = []
        for i, ((apt, dong, gname), xs) in enumerate(ranked, 1):
            last = max(xs, key=lambda v: int(v["dealDay"]))
            lines.append(f"{i}. {apt}({gname} {dong}) 전용 84㎡대 {len(xs)}건 · 가장 최근 {int(last['dealMonth'])}월 {int(last['dealDay'])}일 "
                         f"{last['floor']}층 {won(amt(last))}" + (f" · 이번 달 범위 {won(min(map(amt, xs)))}~{won(max(map(amt, xs)))}" if len(xs) > 1 else ""))
        wk = today.isocalendar()
        body = "\n".join([f"용인 아파트 전용 84㎡대 매매 실거래: {today.month}월 1일부터 계약되고 {today.month}월 {today.day}일까지 신고된 {len(rows)}건 (처인구·기흥구·수지구)", "",
                          "[거래가 많았던 단지 순]", *lines, "", NOTE])
        return Notice(f"apt:week:{wk[0]}-{wk[1]:02d}", f"[실거래 주간] 용인 84㎡ {today.month}월 단지별 실거래 {len(rows)}건",
                      "https://rt.molit.go.kr/", today, self.label, self.name, body=body, theme="estate")

    @staticmethod
    def _row(x, amt):
        return (f"{x['aptNm']}({x['umdNm']}) 전용 {float(x['excluUseAr']):.2f}㎡ {x['floor']}층 · {won(amt)} · "
                f"{int(x['dealMonth'])}월 {int(x['dealDay'])}일 계약 · {x.get('buildYear', '')}년 준공")

    @staticmethod
    def _std(xs, amt):
        """국민평형(전용 84㎡대) 통계"""
        s = sorted(amt(x) for x in xs if 84 <= float(x["excluUseAr"]) < 86)
        if len(s) < 3:
            return ""
        return (f"전용 84㎡대 {len(s)}건: 가장 낮은 {won(s[0])}, 중간값 {won(int(statistics.median(s)))}, 가장 높은 {won(s[-1])}")

    def _trade(self, gu, gname, ym, m, tr, today):
        amt = lambda x: int(x["dealAmount"].replace(",", ""))
        top = sorted(tr, key=amt, reverse=True)[:3]
        body = "\n".join([f"{gname} 아파트 매매 실거래: {m}월에 계약된 거래 {len(tr)}건 ({today.month}월 {today.day}일까지 신고된 것 기준)", "",
                          "[매매가 높은 거래 TOP3]", *[f"{i}. {self._row(x, amt(x))}" for i, x in enumerate(top, 1)], "",
                          self._std(tr, amt), "", NOTE])
        return Notice(f"apt:trade:{ym}:{gu}", f"[실거래] {gname} {m}월 아파트 매매 {len(tr)}건 · 최고 {won(amt(top[0]))}",
                      "https://rt.molit.go.kr/", today, self.label, self.name, body=body, theme="estate")

    def _rent(self, gu, gname, ym, m, rent, today):
        amt = lambda x: int(x["deposit"].replace(",", ""))
        cnt = {}
        for x in rent:
            cnt[x["aptNm"]] = cnt.get(x["aptNm"], 0) + 1
        busy = sorted(cnt.items(), key=lambda kv: -kv[1])[:3]
        body = "\n".join([f"{gname} 아파트 전세 실거래: {m}월에 계약된 전세 {len(rent)}건 (월세 제외, {today.month}월 {today.day}일까지 신고된 것 기준)", "",
                          self._std(rent, amt).replace("건:", "건 전세보증금:"), "",
                          "[전세 계약이 많았던 단지]", *[f"{i}. {n} {c}건" for i, (n, c) in enumerate(busy, 1)], "", NOTE])
        return Notice(f"apt:rent:{ym}:{gu}", f"[실거래] {gname} {m}월 아파트 전세 {len(rent)}건",
                      "https://rt.molit.go.kr/", today, self.label, self.name, body=body, theme="estate")

    def _compare(self, ym, m, med, today):
        rank = sorted(med.items(), key=lambda kv: -kv[1][0])
        body = "\n".join([f"용인 3개 구 아파트 전용 84㎡대 매매 실거래 중간값 비교: {m}월 계약분 ({today.month}월 {today.day}일까지 신고된 것 기준)", "",
                          *[f"{i}. {g}: 중간값 {won(v)} ({c}건)" for i, (g, (v, c)) in enumerate(rank, 1)], "",
                          f"1위와 3위 차이: {won(rank[0][1][0] - rank[-1][1][0])}", "", NOTE])
        return Notice(f"apt:compare:{ym}", f"[실거래 비교] 수지·기흥·처인 {m}월 84㎡ 중간값 · {rank[0][0]} {won(rank[0][1][0])}",
                      "https://rt.molit.go.kr/", today, self.label, self.name, body=body, theme="estate")

    def detail(self, n):
        return n.body


GOV24 = "https://api.odcloud.kr/api/gov24/v3/serviceList"
SKIP = re.compile(r"장애|북한이탈|보훈|국가유공|참전|어르신|노인|효도|경로|장학재단|가축|축산|농업|농산물|사료|한우|택시|한센|학대|결식|자활|퇴소|강제동원|다문화|그룹홈")
WANT = re.compile(r"청년|신혼|출산|임신|난임|산모|신생아|산후|유축|육아|보육|아이|아동|자녀|입학|교복|청소년|안전보험|교통|버스|주거|월세|전세|중개보수|이사|소상공인|고용보험|창업|일자리|취업|반려|문화|여가")   # 20~40대가 쓸 만한 것


class Gov24(Source):
    name, label = "gov24", "정부24 보조금24"

    def _get(self, **cond):
        try:
            r = self.s.get(GOV24, timeout=(10, 60), params={"serviceKey": _key(), "page": 1, "perPage": 500, **cond})
            return r.json().get("data", [])
        except Exception as e:
            raise RuntimeError(f"정부24 API: {type(e).__name__}") from None

    @staticmethod
    def _open(x, today):
        """지금 신청할 수 있는 것만: 상시신청이거나 기간 끝이 오늘 이후"""
        d = (x.get("신청기한") or "").strip()
        if "상시" in d:
            return True
        ends = re.findall(r"(20\d\d)[.\-](\d{1,2})[.\-](\d{1,2})", d)
        try:
            return bool(ends) and date(*map(int, ends[-1])) >= today
        except ValueError:   # 2월 30일 같은 잘못된 날짜
            return False

    def list(self):
        if not env("DATA_GO_KR_SERVICE_KEY"):
            return []
        today, out = date.today(), []
        rows = self._get(**{"cond[소관기관명::LIKE]": "용인"}) + self._get(**{"cond[소관기관명::EQ]": "경기도"})
        for x in rows:
            name = (x.get("서비스명") or "").strip()
            if not name or SKIP.search(name) or not WANT.search(name) or not self._open(x, today) or not x.get("지원내용"):
                continue
            body = "\n".join(f"{k}: {(x.get(k) or '').strip()}" for k in
                             ("서비스명", "소관기관명", "서비스목적요약", "지원대상", "선정기준", "지원내용", "신청기한", "신청방법", "접수기관", "전화문의")
                             if (x.get(k) or "").strip())
            out.append(Notice(f"gov24:{x['서비스ID']}", f"[용인 혜택] {name}", x.get("상세조회URL") or "https://www.gov.kr/",
                              today, self.label, self.name, body=body + f"\n\n출처: 정부24 보조금24 (확인일 {today:%Y-%m-%d})", theme="benefit"))
        return out

    def detail(self, n):
        return n.body
