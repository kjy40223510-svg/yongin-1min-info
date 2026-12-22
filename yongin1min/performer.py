"""공연 제목의 출연자가 누구인지(가수 등) 위키백과로 확인하고, 자유 라이선스 사진을 받음.
12/21 '거미 콘서트' 릴스가 고궁 사진에 이름만 떠서 가수인지 알 수 없었던 문제 해결용. 확실하지 않으면 아무것도 안 함."""
import html
import logging
import functools
import re
import time

import requests
from PIL import Image

log = logging.getLogger("yongin")
UA = {"User-Agent": "yongin-local-info/1.0 (python-requests)"}
NAME = re.compile(r"^(?:20\d\d\S*\s+)?([가-힣A-Za-z]{1,12}(?: [가-힣A-Za-z]{1,12})??)\s+(?:\d{4}\s+)?(?:전국\s?투어|단독|콘서트|리사이틀|팬미팅|디너쇼|내한|라이브)")
# 첫 문장이 "대한민국의 가수이다"처럼 끝나는 인물·팀만
ROLE = re.compile(r"(?:의|인)\s[^.]{0,30}?(싱어송라이터|가수|래퍼|밴드|그룹|피아니스트|바이올리니스트|첼리스트|성악가|소프라노|테너|뮤지컬 배우|배우|코미디언|희극인|마술사)")
MUSIC = {"싱어송라이터", "가수", "래퍼", "밴드", "그룹"}
FREE = re.compile(r"^(CC0|Public domain|CC BY \d)")   # BY-SA는 영상 전체에 같은 조건이 붙을 수 있어 제외


def _api(host, **p):
    for last in (False, True):
        r = requests.get(f"https://{host}/w/api.php", params=dict(format="json", action="query", **p), headers=UA, timeout=15)
        if r.status_code != 429 or last:
            break
        wait = r.headers.get("Retry-After", "")
        time.sleep(min(60, int(wait) if wait.isdigit() else 20))   # 요청 제한: 안내된 만큼 쉬고 한 번만 더
    r.raise_for_status()
    return list(r.json().get("query", {}).get("pages", {}).values())


@functools.lru_cache(maxsize=64)   # 순위 매길 때와 글 쓸 때 두 번 조회하지 않게
def lookup(title):
    """제목 → {"name", "role", "intro", "photo"} 또는 None"""
    m = NAME.match(re.sub(r"^\[[^\]]*\]\s*", "", title).strip())
    if not m:
        return None
    name = m[1]
    q = dict(redirects=1, prop="extracts|pageimages|pageprops", piprop="name", exintro=1, explaintext=1, exsentences=2)
    pages = _api("ko.wikipedia.org", titles=f"{name} (가수)|{name}", **q)
    dis = [p["title"] for p in pages if "disambiguation" in p.get("pageprops", {})]
    if dis:   # '이은미'처럼 동명이인 안내 문서면 '이은미 (1966년)' 같은 개별 문서를 따라감
        links = [l["title"] for p in _api("ko.wikipedia.org", titles=dis[0], prop="links", plnamespace=0, pllimit=100)
                 for l in p.get("links", []) if l["title"].startswith(f"{name} (")]
        pages += _api("ko.wikipedia.org", titles="|".join(links[:20]), **q) if links else []
    best = []
    for p in pages:
        intro = re.sub(r"\([^()]*\)", "", p.get("extract", "")).strip().split("\n")[0]
        role = ROLE.search(intro)
        if "disambiguation" in p.get("pageprops", {}) or not role or not intro.startswith(name):
            continue
        best.append((role[1] not in MUSIC, "(" not in p["title"], p, intro, role[1]))   # 콘서트라 음악인 먼저
    if best:
        _, _, p, intro, role = min(best, key=lambda b: b[:2])
        return {"name": name, "role": role, "intro": re.split(r"(?<=다)\.", intro)[0] + ".", "photo": _photo(p.get("pageimage"))}
    return None


def _photo(file):
    if not file:
        return None
    for p in _api("commons.wikimedia.org", titles=f"File:{file}", prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1600):
        i = (p.get("imageinfo") or [{}])[0]
        meta = {k: html.unescape(re.sub("<.*?>", "", str(v.get("value", "")))).strip() for k, v in i.get("extmetadata", {}).items()}
        lic = meta.get("LicenseShortName", "")
        if FREE.match(lic) and i.get("width", 0) >= 600 and i.get("height", 0) >= 600:
            return {"url": i["thumburl"], "file": f"commons:{file}", "by": (meta.get("Artist") or "작자 미상")[:40], "license": lic}
    return None


def find(n):
    """출연자 확인 결과(위키백과에 문서가 있는 가수·배우 등) 또는 None. 실패해도 None"""
    if n.adapter != "culture" or n.uid.startswith("roundup:") or not NAME.match(re.sub(r"^\[[^\]]*\]\s*", "", n.title).strip()):
        return None
    try:
        return lookup(n.title)
    except Exception as e:
        log.warning("출연자 확인 실패: %s", type(e).__name__)
        return None


def enrich(n):
    """공연 소식에 출연자 소개 한 줄(사실 검수 근거)과 사진 정보를 붙임"""
    got = find(n)
    if got and "출연자:" not in n.body:
        n.performer, n.performer_photo = f"{got['role']} {got['name']}", got["photo"]
        n.body += f"\n\n출연자: {n.performer}\n출연자 소개(위키백과): {got['intro']}"
        log.info("출연자 확인: %s, 사진 %s", n.performer, (got["photo"] or {}).get("license", "없음"))


def backdrop(n, out):
    ph = n.performer_photo
    if not ph:
        return [], ""
    f = out / "performer.jpg"
    if not f.exists():
        r = requests.get(ph["url"], headers=UA, timeout=30)
        r.raise_for_status()
        f.write_bytes(r.content)
        try:
            Image.open(f).verify()
        except Exception:
            f.unlink()
            raise
    return [{"src": f.resolve().as_uri(), "file": ph["file"]}], f"{n.performer} 사진 {ph['by']} {ph['license']}(위키미디어, 편집)"
