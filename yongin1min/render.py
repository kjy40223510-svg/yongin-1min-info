import json
import logging
import re
from datetime import date
from pathlib import Path

import requests
from jinja2 import Environment, FileSystemLoader
from PIL import Image
from playwright.sync_api import sync_playwright

from .config import HANDLE, HISTORY_FILE, ROOT

log = logging.getLogger("yongin")
NAMES = {'home': '집·청약', 'play': '놀거리', 'food': '먹거리', 'money': '혜택', 'move': '교통·개발', 'notice': '생활소식'}
LAYOUTS = ("edition", "lineup", "guide")

# 넘치는 글은 조금씩 줄이되 78% 아래로는 내려가지 않고 실패 처리 (가독성 하한)
FIT = """() => [...document.querySelectorAll('.card')].map(c => {
  const inner = c.clientWidth - 144;
  c.querySelectorAll('h1').forEach(h => { let s = parseFloat(getComputedStyle(h).fontSize);
    const wide = () => [...h.children].some(x => { const r = document.createRange();
      r.selectNodeContents(x); return r.getBoundingClientRect().width > inner; });
    while (wide() && s > 66) { s -= 2; h.style.fontSize = s + 'px'; } });
  const els = [...c.querySelectorAll('h2,dt,dd,.checks h3,.checks p,.sub,.index li,.bignum b,.thumb,.frames figure')];
  const base = els.map(e => e.matches('.thumb,.frames figure') ? e.offsetHeight : parseFloat(getComputedStyle(e).fontSize));
  const set = (e, v) => e.matches('.thumb') ? (e.style.width = e.style.height = v + 'px')
                     : e.matches('.frames figure') ? (e.style.height = v + 'px') : (e.style.fontSize = v + 'px');
  let k = 1;
  const over = () => c.scrollHeight > c.clientHeight + 1 || c.scrollWidth > c.clientWidth + 1;
  while (over() && k > .60) { k -= .02; els.forEach((e, i) => set(e, base[i] * k)); }
  return {name: c.dataset.name, scale: k, ok: !over()};
})"""


def layout_of(notice) -> str:
    """시그니처 테마: 맛집·나들이 묶음은 가이드, 공연·전시는 라인업, 나머지는 에디션(매거진)"""
    if notice.adapter == "tour":
        return "guide"
    if notice.adapter == "culture" or notice.uid.startswith("roundup:culture"):
        return "lineup"
    return "edition"


def _issue() -> int:
    try:
        rows = json.loads(HISTORY_FILE.read_text("utf8"))
        return sum(r["status"] == "posted" for r in rows) + 1
    except (OSError, ValueError):
        return 1


def _photos(notice, out: Path):
    """관광공사 사진을 받아 둠. 3유형(변경금지)은 keep=True → 자르거나 글씨를 얹지 않음"""
    got = []
    for i, im in enumerate(notice.images[:4]):
        f = out / f"photo_{i}.jpg"
        try:
            if not f.exists():
                url = im["url"]
                r = requests.get(url, timeout=(10, 30))
                if r.status_code != 200 and url.startswith("https://"):
                    r = requests.get("http://" + url[8:], timeout=(10, 30))
                r.raise_for_status()
                f.write_bytes(r.content)
                Image.open(f).verify()
            got.append({"name": im["name"], "src": f.resolve().as_uri(), "keep": im["license"] != "Type1"})
        except Exception as e:   # 사진이 없어도 글자 테마로 게시
            log.warning("사진 받기 실패 %s: %s", im.get("name"), type(e).__name__)
            f.unlink(missing_ok=True)
    return got


POOL = ROOT / "assets/photo_pool.json"
SEASON = {12: "winter", 1: "winter", 2: "winter", 9: "autumn", 10: "autumn", 11: "autumn"}
POOL_TOPIC = {"food": "play"}


def _recent_photos(n=12) -> set:
    try:
        rows = [r for r in json.loads(HISTORY_FILE.read_text("utf8")) if r.get("status") == "posted"]
        return {f for r in rows[-n:] for f in r.get("photos", [])}
    except (OSError, ValueError):
        return set()


GALLERY = "https://apis.data.go.kr/B551011/PhotoGalleryService1/gallerySearchList1"
PLACES = ("민속촌", "한택식물원", "대장금", "그린투모로우", "농촌테마파크", "드라미아", "자연휴양림", "금련사")
MONTHS = {"winter": (12, 1, 2), "autumn": (9, 10, 11), "spring": (3, 4, 5), "summer": (6, 7, 8)}
VIEWS = ("민속촌", "한택식물원", "자연휴양림", "농촌테마파크", "대장금")   # 풍경으로 쓸 곳 (종교·문화재 단독 사진 제외)
NOT_VIEW = ("탈박물관", "대장간", "곡예", "줄타기", "공예", "장승")
SCENIC = ("play", "food", "notice")   # 실제 용인 풍경을 깔아도 어색하지 않은 주제 (집·교통·돈은 CC0 참고 이미지)


def _gallery():
    """관광공사 포토코리아 '용인' 사진 목록 (전부 공공누리 1유형: 자르기·글씨 얹기 허용). 실패하면 빈 목록"""
    from urllib.parse import unquote
    from .config import env
    key, items = env("DATA_GO_KR_SERVICE_KEY"), []
    if not key:
        return items
    try:
        for page in range(1, 9):
            r = requests.get(GALLERY, timeout=(10, 25), params=dict(serviceKey=unquote(key), MobileOS="ETC", MobileApp="yongin1min",
                                                                     _type="json", keyword="용인", numOfRows=100, pageNo=page))
            got = (r.json()["response"]["body"]["items"] or {}).get("item", [])
            items += got
            if len(got) < 100:
                break
    except Exception as e:   # 주소에 키가 들어 있어 원문 오류는 남기지 않음
        log.warning("포토코리아 조회 실패: %s", type(e).__name__)
    return items


_GAL = None


def _yongin_photos(post, notice, out: Path, k=3, mode="named"):
    """포토코리아 용인 사진. mode=named: 글에 나온 장소 사진 / scenic: (놀거리·생활 글만) 지금 계절에 찍힌 용인 풍경"""
    global _GAL
    if _GAL is None:
        _GAL = [g for g in _gallery() if g.get("galWebImageUrl")]
    text = re.sub(r"\s", "", f"{notice.title}{notice.body}")
    if mode == "named":
        group = [g for g in _GAL if any(p in text and p in g["galTitle"].replace(" ", "") for p in PLACES)]
    else:
        season = next((s for s, ms in MONTHS.items() if date.today().month in ms), "")
        month = lambda g: int((g.get("galPhotographyMonth") or "000000")[4:6] or 0)
        land = lambda g: any(w in g["galTitle"] for w in VIEWS) and not any(w in g["galTitle"] for w in NOT_VIEW)
        ok = MONTHS[season] + ((date.today().month - 1 or 12,) if date.today().month in (12, 3, 6, 9) else ())   # 계절 첫 달은 지난달 사진도 (12월 초 늦단풍 등)
        group = [g for g in _GAL if month(g) in ok and land(g)] if post.topic in SCENIC else []
    recent = _recent_photos()
    import random
    fresh = [g for g in group if f"photoko:{g['galContentId']}" not in recent] or group
    random.Random(notice.uid + mode).shuffle(fresh)
    got = []
    for i, g in enumerate(fresh[:k]):
        f = out / f"photoko_{mode}_{i}.jpg"
        try:
            if not f.exists():
                r = requests.get(g["galWebImageUrl"], timeout=(10, 30))
                r.raise_for_status()
                f.write_bytes(r.content)
                Image.open(f).verify()
            got.append({"src": f.resolve().as_uri(), "file": f"photoko:{g['galContentId']}", "name": g["galTitle"]})
        except Exception as e:
            log.warning("포토코리아 사진 받기 실패: %s", type(e).__name__)
            f.unlink(missing_ok=True)
    return got


def _permitted(post, notice, k=3):
    """원작자 허락을 받은 인스타 사진(scripts/photo_permission.py). 글에 키워드가 있으면 먼저, 없으면 놀거리·생활 글에 계절 맞는 것"""
    try:
        rows = [r for r in json.loads((ROOT / "data/photo_permissions.json").read_text("utf8"))
                if r.get("status") == "approved" and r.get("file") and (ROOT / r["file"]).exists()]
    except (OSError, ValueError):
        return []
    text = re.sub(r"\s", "", f"{notice.title}{notice.body}")
    season = next((s for s, ms in MONTHS.items() if date.today().month in ms), "")
    named = [r for r in rows if any(kw.replace(" ", "") in text for kw in r.get("keywords", []))]
    scenic = [r for r in rows if r not in named and r.get("season", "") in ("", season)] if post.topic in SCENIC else []
    recent = _recent_photos()
    import random
    rnd = random.Random(notice.uid)
    pick = []
    for group in (named, scenic):
        fresh = [r for r in group if r["file"] not in recent] or group
        rnd.shuffle(fresh)
        pick += fresh
    return [{"src": (ROOT / r["file"]).resolve().as_uri(), "file": r["file"], "account": r["account"]} for r in pick[:k]]


def _cc0(post, notice, k):
    try:
        pool = json.loads(POOL.read_text("utf8"))
    except (OSError, ValueError):
        return []
    season = SEASON.get(date.today().month, "")
    t = POOL_TOPIC.get(post.topic, post.topic)
    cand = [x for x in pool if x["topic"] == t and x.get("season", "") in ("", season) and (ROOT / x["file"]).exists()]
    if notice.adapter == "culture" and re.search(r"콘서트|음악회|밴드|투어", notice.title):
        cand = [x for x in cand if x["query"] == "concert crowd"] or cand
    import random
    random.Random(notice.uid).shuffle(cand)
    recent = _recent_photos()
    cand.sort(key=lambda x: x["file"] in recent)   # 안 쓴 사진 먼저, 모자라면 썼던 사진으로 k장 채움 (12/21 배경이 까맣게 빈 문제)
    return [{"src": (ROOT / x["file"]).resolve().as_uri(), "file": x["file"]} for x in cand[:k]]


def backdrops(post, notice, photos, out: Path, k=3):
    """릴스 배경 사진 2~3장을 우선순위대로 채움 (최근 12개 게시물에 쓴 사진은 피하고, 같은 글은 항상 같은 사진)
    ① 원작자 허락받은 인스타 사진 ② 관광공사 묶음 글의 1유형 사진 ③ 용인시 보도자료 사진(이 글 자체 또는 같은 장소)
    ④ 포토코리아 같은 장소 ⑤ 최근 45일 용인시 풍경·행사 사진 ⑥ 포토코리아 계절 풍경 ⑦ 주제별 CC0 참고 이미지
    집값·전국 돈 정보 글은 특정 장소처럼 보이면 안 돼서 ⑦만."""
    import random
    from . import cityphotos, performer
    local = notice.adapter not in ("money", "apt")
    show = notice.adapter == "culture"   # 공연 글에 고궁·풍경 사진을 깔면 무슨 글인지 알 수 없음 (12/21 거미 콘서트)
    scenic = post.topic in SCENIC and not show
    city = ([], False)
    if local:
        try:
            city = cityphotos.pick(notice, scenic, _recent_photos(), random.Random(notice.uid), k)
        except Exception as e:
            log.warning("용인시 보도사진 고르기 실패: %s", type(e).__name__)

    def permitted():
        pm = _permitted(post, notice, k)
        return pm, "사진 " + " ".join(dict.fromkeys("@" + p["account"] for p in pm)) + "(허락받아 사용)"

    steps = [
        lambda: performer.backdrop(notice, out),
        permitted if local and not show else None,
        lambda: ([{"src": p["src"], "file": None} for p in photos if not p["keep"]], "사진 한국관광공사(공공누리)"),
        (lambda: (cityphotos.fetch(city[0], out, k), "사진 용인특례시(공공누리 1유형)")) if local and city[1] else None,
        (lambda: (_yongin_photos(post, notice, out, k, "named"), "사진 한국관광공사 포토코리아")) if local and not show else None,
        # 계절 풍경: 생활 글은 최근 용인시 사진 먼저, 놀거리는 포토코리아(관광지 사진이 더 어울림) 먼저
        *([(lambda: (cityphotos.fetch(city[0], out, k), "사진 용인특례시(공공누리 1유형)")) if local and city[0] and not city[1] else None,
           (lambda: (_yongin_photos(post, notice, out, k, "scenic"), "사진 한국관광공사 포토코리아")) if local and not show else None][::1 if post.topic == "notice" else -1]),
        lambda: (_cc0(post, notice, k), "참고 이미지 CC0"),
    ]
    picked, credits = [], []
    for step in steps:
        if step is None or len(picked) >= k:
            continue
        try:
            got, label = step()
        except Exception as e:   # 사진 출처 하나가 실패해도 다음 출처로
            log.warning("배경 사진 출처 실패: %s", type(e).__name__)
            continue
        got = [g for g in got if g["src"] not in {p["src"] for p in picked}][:k - len(picked)]
        if got:
            if "포토코리아" in label:
                names = list(dict.fromkeys(re.sub(r"^용인\s*|_.*$", "", g.get("name", "")) for g in got))
                label += "(" + "·".join(n for n in names[:2] if n) + ")"
            picked += got
            credits.append(label)
    # 출처는 실제로 쓴 것 전부 (공공누리 1유형·허락 사진은 출처 표시가 조건)
    return picked[:k], " · ".join(dict.fromkeys(credits))


def context(post, notice, out: Path, tl=None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    layout = layout_of(notice)
    photos = _photos(notice, out) if layout == "guide" else []
    count, unit = None, ""
    if layout == "guide" or notice.uid.startswith("roundup:"):
        m = re.search(r"(\d+)\s*(곳|개)", notice.title)
        if m:
            count, unit = int(m[1]), m[2]
    label = {"money": "용인 사람 돈 정보", "apt": "용인 집값 실거래", "gov24": "용인 사람 혜택"}.get(notice.adapter) or NAMES[post.topic]
    bg, credit = backdrops(post, notice, photos, out)
    # 장면별 배경: 1장 후킹+상황(0~6초), 나머지는 정보 장면을 나눠 맡음
    from .voice import timeline
    tl = tl or timeline(len(post.facts))
    t3, t4 = tl["t3"], tl["t4"]
    cuts = [0, t3] + ([t3 + (t4 - t3) / 2] if len(bg) > 2 else []) + [t4 + 0.5]
    bgs = [dict(src=b["src"], file=b["file"], a=round(cuts[i], 2), b=round(cuts[i + 1], 2)) for i, b in enumerate(bg[:len(cuts) - 1])]
    if bgs:
        bgs[-1]["b"] = round(t4 + 0.5, 2)   # 사진이 모자라도 끝 장 전까지 배경이 비지 않게
    ask = re.sub(r"\s*\(출처:.*?\)\s*|[^\w\s가-힣.,?!~·%]", "", post.closing).strip()   # 끝 장에 댓글 질문을 크게
    return dict(ask=ask, table=len(post.facts) >= 3 and layout != "guide", performer=notice.performer, post=post, tl=tl, topic=post.topic, layout=layout, names=NAMES, label=label, source=notice.source, handle=HANDLE,
                bgs=bgs, credit=credit, issue=_issue(), day=f"{date.today():%m.%d}", photos=photos, count=count, unit=unit,
                cover_photo=next((p["src"] for p in photos if not p["keep"]), None),
                css=(ROOT / "templates/themes.css").read_text("utf8"),
                font=(ROOT / "assets/fonts/PretendardVariable.woff2").as_uri())


def env():
    return Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)


def render(post, notice, out: Path):
    ctx = context(post, notice, out)
    page_file = out / "card.html"
    page_file.write_text(env().get_template("card.html").render(**ctx), "utf8")
    pngs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1080, "height": 1350})
        page.goto(page_file.resolve().as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_load_state("load")   # 사진까지 로드
        if not page.evaluate("[...document.fonts].some(f => f.family.includes('Pretendard') && f.status === 'loaded')"):
            raise RuntimeError("Pretendard 폰트 로드 실패")
        bad = [r for r in page.evaluate(FIT) if not r["ok"]]
        if bad:
            raise RuntimeError(f"글이 카드 영역을 넘침: {bad}")
        for c in page.query_selector_all(".card"):
            f = out / f"card_{c.get_attribute('data-name')}.png"
            c.screenshot(path=str(f))
            with Image.open(f) as im:
                if im.size != (1080, 1350):
                    raise RuntimeError(f"이미지 크기 오류: {f} {im.size}")
            pngs.append(f)
        b.close()
    log.info("테마 %s (%s) 사진 %d장", ctx["layout"], post.topic, len(ctx["photos"]))
    return pngs


def to_jpeg(pngs):
    out = []
    for p in pngs:
        j = p.with_suffix(".jpg")
        Image.open(p).convert("RGB").save(j, quality=96, subsampling=0)
        out.append(j)
    return out
