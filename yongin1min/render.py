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
  while (over() && k > .78) { k -= .02; els.forEach((e, i) => set(e, base[i] * k)); }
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


def backdrops(post, notice, photos, k=3):
    """릴스 배경 사진 고르기. 관광공사 1유형 사진이 있으면 먼저, 없으면 주제별 CC0 사진 풀(참고 이미지)에서
    계절에 맞고 최근에 안 쓴 것. 같은 글은 항상 같은 사진(재시도해도 결과 동일)"""
    own = [{"src": p["src"], "file": None} for p in photos if not p["keep"]]
    try:
        pool = json.loads(POOL.read_text("utf8"))
    except (OSError, ValueError):
        pool = []
    season = SEASON.get(date.today().month, "")
    t = POOL_TOPIC.get(post.topic, post.topic)
    cand = [x for x in pool if x["topic"] == t and x.get("season", "") in ("", season) and (ROOT / x["file"]).exists()]
    fresh = [x for x in cand if x["file"] not in _recent_photos()] or cand
    import random
    random.Random(notice.uid).shuffle(fresh)
    picked = own + [{"src": (ROOT / x["file"]).resolve().as_uri(), "file": x["file"]} for x in fresh]
    return picked[:k], ("사진 한국관광공사(공공누리)" if own else "") or ("참고 이미지 CC0" if picked else "")


def context(post, notice, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    layout = layout_of(notice)
    photos = _photos(notice, out) if layout == "guide" else []
    count, unit = None, ""
    if layout == "guide" or notice.uid.startswith("roundup:"):
        m = re.search(r"(\d+)\s*(곳|개)", notice.title)
        if m:
            count, unit = int(m[1]), m[2]
    label = "용인 사람 돈 정보" if notice.adapter == "money" else NAMES[post.topic]
    bg, credit = backdrops(post, notice, photos)
    # 장면별 배경: 1장 후킹+상황(0~6초), 나머지는 정보 장면을 나눠 맡음
    t4 = 6 + 2.3 * len(post.facts)
    cuts = [0, 6] + ([6 + (t4 - 6) / 2] if len(bg) > 2 else []) + [t4 + 0.5]
    bgs = [dict(src=b["src"], file=b["file"], a=round(cuts[i], 2), b=round(cuts[i + 1], 2)) for i, b in enumerate(bg[:len(cuts) - 1])]
    return dict(post=post, topic=post.topic, layout=layout, names=NAMES, label=label, source=notice.source, handle=HANDLE,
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
