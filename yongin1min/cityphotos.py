"""용인시청 보도자료 사진: 매일 올라오는 실제 용인 현장 사진.
게시글에 '공공누리 제1유형(출처표시)' 표시가 있는 글의 사진 첨부만 씀 → 자르기·글씨 얹기 허용, 출처 '용인특례시' 표기.
협약식·표창·기탁식처럼 사람이 주인공인 사진은 배경으로 어색해서 제외(파일 이름 = 보도 사진 설명으로 판단).
색인은 data/city_photos.json에 쌓고(워크플로가 data/를 커밋) 실행마다 새 글만 추가로 읽음."""
import json
import logging
import re
from datetime import date, timedelta

from PIL import Image

from .config import DATA

log = logging.getLogger("yongin")
INDEX = DATA / "city_photos.json"
LIST = "https://www.yongin.go.kr/user/bbs/BD_selectBbsList.do?q_bbsCode=1020&q_currPage={}"
VIEW_URL = "https://www.yongin.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1020&q_bbscttSn={}"
KEEP_DAYS, MAX_READ = 75, 120   # 색인 보관 기간 / 한 번에 새로 읽을 글 수 상한 (첫 실행 시간 제한)
PEOPLE = re.compile(r"협약|표창|수상|기탁|간담|회의|방문|격려|전달|위촉|시상|협의|면담|브리핑|기자|시장이|시장은|시장과|의장|국회|서명|선서|임명|"
                    r"발대|토론|강의|교육생|수여|감사|인사|취임|참석|기념촬영|단체|위원|대표|관계자|직원|공무원|점검|보고|설명|당부|논의|청취|축사|개회")
# 글자 많은 인쇄물·합성 사진·단속 현장은 배경으로 못 씀
FLAT = re.compile(r"포스터|안내문|리플릿|웹자보|카드뉴스|홍보물|전단|조감도|투시도|평면도|배치도|\((좌|우|위|아래)|교육|단속|합동|캡처|화면|QR|안내도")
VIEW = re.compile(r"전경|야경|풍경|경관|원경|설경|단풍|벚꽃")   # 다른 글에 빌려 쓸 땐 장소만 찍힌 사진만 (행사 사진엔 관계없는 사람들이 나옴)
PLACE = re.compile(r"[가-힣A-Za-z0-9]{2,}(?:공원|호수|축제|도서관|센터|역|시장|광장|천|길|마을|체육관|미술관|박물관|정원|숲|캠핑장|썰매장|스케이트장|휴양림|수목원|아트홀|문화원)")
_done = False


def _load():
    try:
        return json.loads(INDEX.read_text("utf8"))
    except (OSError, ValueError):
        return []


def _photos_of(src, sn):
    """글 하나의 사진 첨부 (공공누리 1유형 표시가 있을 때만)"""
    s = src.soup(VIEW_URL.format(sn))
    page = s.get_text(" ")
    if "공공누리" not in page or "제1유형" not in page:
        return None
    v = s.select_one(".t_view") or s
    out = []
    for a in v.select('a[href*="ND_fileDownload"]'):
        name = a.get_text(" ").strip()
        if re.search(r"\.(jpe?g|png)$", name, re.I):
            cap = re.sub(r"^\d+(-\d+)?\.\s*|\.+(jpe?g|png)$", "", name, flags=re.I).strip()
            out.append({"url": src.abs(VIEW_URL, a["href"]), "caption": cap})
    return out


def update():
    """새 보도자료만 읽어 색인에 추가 (실패해도 게시는 계속)"""
    global _done
    if _done:
        return
    _done = True
    from .sources.yongin_city import YonginBoard
    rows = _load()
    known = {r["sn"] for r in rows}
    cut = date.today() - timedelta(days=KEEP_DAYS)
    src, new = YonginBoard("press", 1020), []
    try:
        for page in range(1, 15):
            s = src.soup(LIST.format(page))
            sns = list(dict.fromkeys(re.findall(r"q_bbscttSn=(\d{8,})", str(s))))
            fresh = [x for x in sns if x not in known and date(int(x[:4]), int(x[4:6]), int(x[6:8])) >= cut]
            for sn in fresh:
                if len(new) >= MAX_READ:
                    break
                ph = _photos_of(src, sn)
                new.append({"sn": sn, "date": f"{sn[:4]}-{sn[4:6]}-{sn[6:8]}", "photos": ph or []})
            old = [x for x in sns if date(int(x[:4]), int(x[4:6]), int(x[6:8])) < cut]
            if len(new) >= MAX_READ or old or not sns:
                break
    except Exception as e:
        log.warning("용인시 보도사진 색인 일부 실패: %s", type(e).__name__)
    rows = [r for r in rows + new if r["date"] >= str(cut)]
    rows.sort(key=lambda r: r["sn"], reverse=True)
    INDEX.write_text(json.dumps(rows, ensure_ascii=False, indent=0), "utf8")
    log.info("용인시 보도사진 색인: 새 글 %d, 전체 사진 %d장", len(new), sum(len(r["photos"]) for r in rows))


def pick(notice, scenic_ok, recent, rnd, k=3):
    """① 이 글이 보도자료면 그 글의 사진 ② 글에 나온 장소가 설명에 있는 사진 ③ (놀거리·생활 글) 최근 45일 풍경·행사 사진"""
    update()
    rows = _load()
    good = lambda p: not PEOPLE.search(p["caption"]) and not FLAT.search(p["caption"]) and len(p["caption"]) > 9
    sn = notice.uid.split(":")[-1] if notice.uid.startswith("yongin:") else ""
    own = [dict(p, sn=r["sn"]) for r in rows if r["sn"] == sn for p in r["photos"] if good(p)]
    text = re.sub(r"\s", "", f"{notice.title}{notice.body}")
    places = {m for m in PLACE.findall(text) if not m.startswith("용인")}
    allp = [dict(p, sn=r["sn"], date=r["date"]) for r in rows for p in r["photos"] if good(p) and r["sn"] != sn]
    named = [p for p in allp if VIEW.search(p["caption"]) and any(pl in p["caption"].replace(" ", "") for pl in places)]
    since = str(date.today() - timedelta(days=45))
    view = [p for p in allp if VIEW.search(p["caption"]) and p["date"] >= since and p not in named] if scenic_ok else []
    out = list(own)
    for group in (named, view):
        fresh = [p for p in group if p["url"] not in recent] or group
        rnd.shuffle(fresh)
        out += fresh
    return out[:k + 3], bool(own or named)


def fetch(photos, out, k=3):
    """사진 받기. 너무 작거나(가로 900px 미만) 세로로 긴 문서 스캔 같은 건 버림"""
    from .sources.yongin_city import YonginBoard
    s, got = YonginBoard("press", 1020).s, []
    for i, p in enumerate(photos):
        if len(got) >= k:
            break
        f = out / f"city_{i}.jpg"
        try:
            if not f.exists():
                r = s.get(p["url"], timeout=(10, 40))
                r.raise_for_status()
                f.write_bytes(r.content)
            with Image.open(f) as im:
                if im.width < 900:
                    raise ValueError("작은 사진")
                if im.width * im.height > 30_000_000:   # 너무 큰 원본은 줄여 렌더 속도 유지
                    im.thumbnail((2400, 2400))
                    im.convert("RGB").save(f, quality=88)
            got.append({"src": f.resolve().as_uri(), "file": p["url"], "name": p["caption"]})
        except Exception as e:
            log.warning("용인시 사진 받기 실패: %s", type(e).__name__)
            f.unlink(missing_ok=True)
    return got
