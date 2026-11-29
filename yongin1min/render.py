from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from PIL import Image
from playwright.sync_api import sync_playwright

from .config import HANDLE, ROOT

# 넘치는 글은 조금씩 줄이되 본문 78% 아래로는 내려가지 않고 실패 처리 (4050 가독성 하한)
FIT = """() => [...document.querySelectorAll('.card')].map(c => {
  const inner = c.clientWidth - 160;
  c.querySelectorAll('h1').forEach(h => { let s = 108;
    const wide = () => [...h.children].some(x => { const r = document.createRange();
      r.selectNodeContents(x); return r.getBoundingClientRect().width > inner; });
    while (wide() && s > 66) { s -= 2; h.style.fontSize = s + 'px'; } });
  const els = [...c.querySelectorAll('h2,dt,dd,li h3,li p,.sub,b,em')];
  const base = els.map(e => parseFloat(getComputedStyle(e).fontSize));
  let k = 1;
  const over = () => c.scrollHeight > c.clientHeight + 1 || c.scrollWidth > c.clientWidth + 1;
  while (over() && k > .78) { k -= .02; els.forEach((e, i) => e.style.fontSize = base[i] * k + 'px'); }
  return {name: c.dataset.name, scale: k, ok: !over()};
})"""


def render(post, notice, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    html = env.get_template("card.html").render(
        post=post, theme=notice.theme, source=notice.source, handle=HANDLE, issue=f"{date.today():%Y.%m.%d}",
        css=(ROOT / "templates/themes.css").read_text("utf8"),
        font=(ROOT / "assets/fonts/PretendardVariable.woff2").as_uri())
    page_file = out / "card.html"
    page_file.write_text(html, "utf8")
    pngs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1080, "height": 1350})
        page.goto(page_file.as_uri())
        page.evaluate("document.fonts.ready")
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
    return pngs


def to_jpeg(pngs):
    out = []
    for p in pngs:
        j = p.with_suffix(".jpg")
        Image.open(p).convert("RGB").save(j, quality=96, subsampling=0)
        out.append(j)
    return out
