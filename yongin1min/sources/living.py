"""20~40대 관심 소스: 청약홈 분양, LH 임대·분양, 시 공연·전시 달력 (모두 공개 페이지)"""
import re
from datetime import date, timedelta

from ..models import Notice
from .base import Source, clean, to_date


def _eok(m):
    """44,300(만원) → '44,300 (4억 4,300만원)' 병기. 카피가 환산하다 틀리지 않게 원문에 미리 적어둡니다."""
    v = int(m[0].replace(",", ""))
    rest = f" {v % 10000:,}만원" if v % 10000 else "원"
    return f"{m[0]}만원 ({v // 10000}억{rest})" if v >= 10000 else m[0]


SKIP = re.compile(r"자세히 보기|^20\d\d|^용인포은아트홀$|^큰어울마당$|^마루홀$|^처인홀$|갤러리$|대전시실$|야외음악당$|"
                  r"어린이집|유치원|복지관|재롱|발표회|정기연주회|학교|학원|동문")


class ApplyHomePage(Source):
    name, label = "applyhome", "청약홈"
    BASE = "https://www.applyhome.co.kr/ai/aia/"

    def list(self):
        out = []
        for tr in self.soup(self.BASE + "selectAPTLttotPblancListView.do").select("tr[data-pbno]"):
            name, text = tr["data-honm"], " ".join(tr.get_text(" ").split())
            url = f"{self.BASE}selectAPTLttotPblancDetail.do?houseManageNo={tr['data-hmno']}&pblancNo={tr['data-pbno']}"
            if not text.startswith("경기"):
                continue
            # 단지명에 '용인'이 없어도 공급위치가 용인이면 포함
            if "용인" not in name and "용인시" not in self.soup(url).get_text():
                continue
            days = [date(*map(int, d)) for d in re.findall(r"(20\d\d)-(\d\d)-(\d\d)", text)]
            if len(days) > 2 and days[2] < date.today():   # 접수 종료
                continue
            out.append(Notice(f"applyhome:{tr['data-pbno']}", f"{name} 청약 일정", url, days[0],
                              self.label, self.name, theme="estate"))
        return out

    def detail(self, n):
        text = clean(self.soup(n.url).body)
        head, sep, tail = text.partition("공급금액(단위:만원)")
        summary = self._summary(" ".join(text.split()))
        return f"[주요 정보 정리]\n{summary}\n[원문]\n" + head + sep + re.sub(r"\b\d{1,3},\d{3}\b", _eok, tail)

    @staticmethod
    def _summary(t):
        """표를 한 줄씩 정리 (값은 원문 그대로, 못 찾은 항목은 생략)"""
        d = r"(\d{4}-\d\d-\d\d(?: ?~ ?\d{4}-\d\d-\d\d)?)"
        out = []
        for name, pat in (("공급위치", r"공급위치 (.+?) 공급규모"), ("총 공급", r"공급규모 ([\d,]+ ?세대)"),
                          ("특별공급 청약접수", "특별공급 " + d), ("1순위 청약접수(해당지역)", "1순위 " + d),
                          ("2순위 청약접수(해당지역)", "2순위 " + d), ("당첨자 발표일", "당첨자 발표일 " + d),
                          ("계약일", "계약일 " + d), ("입주예정월", r"입주예정월 : (\d{4}\.\d\d)"),
                          ("문의처", r"문의처 ☎ ?([\d-]+)")):
            m = re.search(pat, t)
            if m:
                out.append(f"{name}: {m[1]}")
        m = re.search(r" 계 (\d+) (\d+) (\d+) 특별공급", t)
        if m and int(m[1]) + int(m[2]) == int(m[3]):
            out.append(f"공급 구분: 일반공급 {m[1]}세대, 특별공급 {m[2]}세대, 합계 {m[3]}세대")
        tail = t.partition("공급금액(단위:만원)")[2].partition("입주예정월")[0]
        for ty, won in re.findall(r"(0\d\d\.\d{4}[A-Z]*) (\d{1,3},\d{3})", tail):
            out.append(f"전용면적 {int(ty[:3])}㎡({ty}) 공급금액(최고가 기준): {_eok([won])}")
        return "\n".join(out)


class LH(Source):
    name, label = "lh", "LH청약플러스"
    BASE = "https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/"

    def list(self):
        out = []
        for tr in self.soup(self.BASE + "selectWrtancList.do?mi=1026").select("tbody tr"):
            a = tr.select_one("a.wrtancInfoBtn")
            if not a or "용인" not in a.get_text():
                continue
            for e in a.select("em"):
                e.decompose()
            url = (f"{self.BASE}selectWrtancInfo.do?mi=1026&panId={a['data-id1']}&ccrCnntSysDsCd={a['data-id2']}"
                   f"&uppAisTpCd={a['data-id3']}&aisTpCd={a['data-id4']}")
            out.append(Notice(f"lh:{a['data-id1']}", " ".join(a.get_text().split()), url,
                              to_date(tr.get_text(" ")), self.label, self.name, theme="estate"))
        return out

    def detail(self, n):
        s = self.soup(n.url)
        return clean(s.select_one("#sub_container, #container, #content") or s.body)


class Culture(Source):
    """앞으로 2~21일 안에 시작하는 공연·전시"""
    name, label = "culture", "용인특례시청"
    BASE = "https://www.yongin.go.kr/partInfo/cultureArt/"

    def list(self):
        out, today = {}, date.today()
        from ..performer import NAME
        far = lambda t: bool(NAME.match(t))   # 가수 이름 + 콘서트·투어: 표가 일찍 팔리니 60일 앞까지
        for q in {((today + timedelta(d)).year, (today + timedelta(d)).month) for d in (0, 21, 40, 60)}:
            s = self.soup(f"{self.BASE}BD_selectCultureArtCalList.do?q_year={q[0]}&q_month={q[1]:02d}")
            for a in s.select('a[href*="q_showIdx="]'):
                idx = re.search(r"q_showIdx=(\d+)", a["href"])[1]
                box, m = a, None
                for _ in range(3):
                    box = box.parent
                    m = re.search(r"(20\d\d-\d\d-\d\d)\s*~\s*(20\d\d-\d\d-\d\d)", box.get_text(" "))
                    if m:
                        break
                if not m or idx in out or to_date(m[2]) < today:
                    continue
                lines = [x.strip() for x in box.get_text("\n").split("\n") if x.strip()]
                k = next((i for i, x in enumerate(lines) if "팝업 닫기" in x), -1)
                title = lines[k + 1] if k + 1 < len(lines) else lines[0]
                if len(title) > 4 and not SKIP.search(title) and (to_date(m[1]) - today).days <= (60 if far(title) else 21):
                    out[idx] = Notice(f"culture:{idx}", f"[공연·전시] {title}", self.abs(self.BASE, a["href"]),
                                      today, self.label, self.name, theme="benefit")
                    out[idx].start, out[idx].end = to_date(m[1]), to_date(m[2])
        items = list(out.values())
        single = [n for n in items if 2 <= (n.start - today).days <= (60 if far(n.title.split("] ", 1)[-1]) else 21)]
        return single + self._roundup(items, today)

    def _roundup(self, items, today):
        """모아보기: 저장이 가장 많이 나오는 형식. 주말 직전엔 이번 주말, 그 외엔 다음 7일"""
        wd = today.weekday()
        if 2 <= wd <= 5:   # 수~토: 다가오는 주말
            sat = today + timedelta((5 - wd) % 7)
            lo, hi, label = sat, sat + timedelta(1), "이번 주말"
        else:
            lo, hi, label = today + timedelta(1), today + timedelta(7), ("다음 주" if wd == 6 else "이번 주")
        pick = sorted((n for n in items if n.start <= hi and n.end >= lo), key=lambda n: (n.end - n.start).days)[:6]
        if len(pick) < 3:
            return []
        parts = []
        for n in pick:
            try:
                parts.append(f"{n.title.replace('[공연·전시] ', '')}\n{self.detail(n)[:500]}")
            except Exception:
                continue
        if len(parts) < 3:
            return []
        return [Notice(f"roundup:culture:{lo:%Y%m%d}", f"[모아보기] {label} 용인 공연·전시 {len(parts)}개",
                       self.BASE + "BD_selectCultureArtCalList.do", today, self.label, self.name, theme="benefit",
                       body=f"{label}({lo:%m월 %d일}~{hi:%m월 %d일}) 용인에서 열리는 공연·전시 {len(parts)}개\n\n" + "\n\n".join(parts))]

    def detail(self, n):
        if n.uid.startswith("roundup:"):
            return n.body
        return clean(self.soup(n.url).select_one(".hs_program_festival"))
