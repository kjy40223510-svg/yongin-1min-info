"""한국관광공사 국문 관광정보(TourAPI): '기흥구 카페 4곳'처럼 묶음 글감을 만듭니다."""
import html
import json
import random
import re
from datetime import date
from urllib.parse import unquote

from ..config import HISTORY_FILE, env
from ..models import Notice
from .base import Source

GU = {"461": "처인구", "463": "기흥구", "465": "수지구"}
NOTE = "영업시간과 휴무일은 바뀔 수 있으니 방문 전에 전화 등으로 확인해 주세요."
FOOD = False   # 맛집·카페 묶음: 경쟁 계정이 많아 당분간 쉼 (사용자 요청 2026-12-07). 다시 하려면 True
SKIP = re.compile(r"골프|CC$|C\.C|컨트리|승마|사격|카트장|모텔|주점|호프")


def _txt(v):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", v or "")).split())


class Tour(Source):
    name, label = "tour", "한국관광공사"
    URL = "https://apis.data.go.kr/B551011/KorService2/"

    def _get(self, op, **p):
        try:
            r = self.s.get(self.URL + op, timeout=(10, 25), params=dict(
                serviceKey=unquote(env("DATA_GO_KR_SERVICE_KEY")), MobileOS="ETC", MobileApp="yongin1min", _type="json", **p))
            items = r.json()["response"]["body"]["items"]
            return items["item"] if items else []
        except Exception as e:   # 주소에 키가 들어 있어 원문 오류는 남기지 않음
            raise RuntimeError(f"TourAPI {op}: {type(e).__name__}") from None

    def _place(self, it):
        """설명과 이용시간이 모두 있는 곳만 사용"""
        cid, ty = it["contentid"], it["contenttypeid"]
        c, d = self._get("detailCommon2", contentId=cid), self._get("detailIntro2", contentId=cid, contentTypeId=ty)
        if not c or not d:
            return None
        d = {k: _txt(v) for k, v in d[0].items()}
        pick = lambda *keys: next((d[k] for k in keys if d.get(k)), "")
        hours = pick("opentimefood", "usetime", "usetimeculture", "usetimeleports")
        over = _txt(c[0].get("overview"))
        if not hours or len(over) < 40 or not it.get("addr1"):
            return None
        rows = [("이름", it["title"]), ("주소", it["addr1"]), ("대표메뉴", d.get("firstmenu")), ("취급메뉴", d.get("treatmenu")),
                ("이용시간", hours), ("쉬는날", pick("restdatefood", "restdate", "restdateculture", "restdateleports")),
                ("주차", pick("parkingfood", "parking", "parkingculture", "parkingleports")),
                ("이용요금", pick("usefee", "usefeeleports")),
                ("문의", pick("infocenterfood", "infocenter", "infocenterculture", "infocenterleports")), ("설명", over[:450])]
        self._img = None
        img, lic = c[0].get("firstimage") or "", c[0].get("cpyrhtDivCd") or ""
        if img and lic in ("Type1", "Type3"):   # 공공누리 1유형(변경 가능)·3유형(변경 금지)만 사용
            self._img = {"name": it["title"], "url": img.replace("http://", "https://"), "license": lic}
        return "\n".join(f"{k}: {v}" for k, v in rows if v)

    def list(self):
        if not env("DATA_GO_KR_SERVICE_KEY"):
            return []
        hist = json.loads(HISTORY_FILE.read_text("utf8")) if HISTORY_FILE.exists() else []
        used = {i for r in hist if r["uid"].startswith("tour:") for i in r["uid"].split(":")[-1].split(",")}
        food = self._get("areaBasedList2", areaCode=31, sigunguCode=23, contentTypeId=39, numOfRows=300, pageNo=1, arrange="C")
        spots = [x for ty in (12, 14, 28) for x in
                 self._get("areaBasedList2", areaCode=31, sigunguCode=23, contentTypeId=ty, numOfRows=100, pageNo=1, arrange="C")]
        groups = [("가볼 만한 나들이 장소", "용인", spots)]
        for code, gu in (GU.items() if FOOD else ()):
            mine = [x for x in food if x.get("lDongSignguCd") == code]
            groups.append(("카페", gu, [x for x in mine if x.get("cat3") == "A05020900"]))
            groups.append(("맛집", gu, [x for x in mine if x.get("cat3") != "A05020900"]))
        rnd = random.Random(date.today().toordinal())   # 하루 동안은 같은 묶음
        rnd.shuffle(groups)
        out = []
        for kind, area, pool in groups:
            if len(out) >= 3:
                break
            pool = [x for x in pool if x["contentid"] not in used and not SKIP.search(x["title"])
                    and x.get("modifiedtime", "") >= "2025"]
            if len(pool) < 3:
                continue
            rnd.shuffle(pool)
            got = []
            for it in pool[:9]:
                body = self._place(it)
                if body:
                    got.append((it, body, self._img))
                if len(got) == 4:
                    break
            if len(got) < 3:
                continue
            ids = ",".join(it["contentid"] for it, _, _ in got)
            names = ", ".join(it["title"] for it, _, _ in got)
            out.append(Notice(
                f"tour:{kind[:2]}:{ids}", f"{area} {kind} {len(got)}곳 - {names}", self.URL, date.today(), self.label,
                self.name, body=f"{area} {kind} {len(got)}곳\n안내: {NOTE}\n\n" + "\n\n".join(b for _, b, _ in got), theme="benefit",
                images=[im for _, _, im in got if im]))
        return out

    def detail(self, n):
        return n.body
