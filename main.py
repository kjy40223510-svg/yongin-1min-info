import argparse
import json
import os
import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from yongin1min import copywriter, editor, performer, quality, threads, uploader
from yongin1min.config import LOGS, OUTPUT
from yongin1min.history import History
from yongin1min.models import Notice, Post
from yongin1min.reel import make_reel
from yongin1min.render import layout_of, render, to_jpeg

FORMAT = os.getenv("POST_FORMAT", "reels")   # reels | carousel
from yongin1min.select import rank, remind, theme_for
from yongin1min.sources import all_sources

log = logging.getLogger("yongin")


FOLLOW_ASK = "나중에 다시 보려면 저장해 두세요. 용인 소식 매일 올리니 팔로우도 해 주세요."   # 저장·공유가 릴스 추천 신호(12/15)


def collect(only=None, fallback=True):
    srcs = [s for s in all_sources() if not only or s.name in only]
    out, by_name, failed = [], {s.name: s for s in srcs}, set()

    def one(s):
        try:
            rows = s.list()
            (log.info if rows else log.warning)("수집 %-10s %d건", s.name, len(rows))
            return rows
        except Exception as e:   # 한 사이트가 막혀도 나머지는 계속
            log.error("수집 실패 %s: %s", s.name, str(e)[:160])
            failed.add(s.name)
            return []
    with ThreadPoolExecutor(5) as ex:
        for rows in ex.map(one, srcs):
            out += rows
    cached = load_cache(failed) if fallback else []   # 막힌 소스는 PC가 국내 IP로 모아 둔 목록으로 대신
    for name in {n.adapter for n in cached}:
        log.info("캐시 사용 %-10s %d건 (PC 수집분)", name, sum(n.adapter == name for n in cached))
    failed -= {n.adapter for n in cached}
    if fallback:   # 01/03: 목록은 열려도 본문 페이지가 해외 IP에 막힘 → PC가 받아 둔 본문을 씀
        bodies = {n.uid: n.body for n in load_cache(CACHED)}
        for n in out:
            n.body = n.body or bodies.get(n.uid, "")
    return list({n.uid: n for n in out + cached}.values()), by_name, failed


CACHE = Path(__file__).parent / "data/source_cache.json"
CACHED = {"news", "press", "health", "semicon", "gosi", "cheoin", "giheung", "suji", "yuc", "culture", "tour", "apt"}
CACHE_HOURS = 24 * 7   # 01/01: 사용자가 PC를 며칠씩 안 켬 → 36시간이면 클라우드 후보가 바닥(해외 IP 차단). 오래된 글은 select의 max_age·history가 거름


def load_cache(names):
    """PC가 저장한 소식(본문 포함) 중 names 소스분. 오래됐거나 없으면 []"""
    from dataclasses import fields
    from datetime import date
    if not names or not CACHE.exists():
        return []
    c = json.loads(CACHE.read_text("utf8"))
    if (datetime.now() - datetime.fromisoformat(c["at"])).total_seconds() > CACHE_HOURS * 3600:
        return []
    keys = {f.name for f in fields(Notice)}
    rows = []
    for r in c["rows"]:
        if r["adapter"] in names:
            r = {k: v for k, v in r.items() if k in keys}
            for k in ("posted", "start", "end"):
                r[k] = r.get(k) and date.fromisoformat(r[k])
            rows.append(Notice(**r))
    return rows


def save_cache(per_source=10):
    """PC 전용: 막히기 쉬운 소스를 국내 IP로 수집, 아직 안 올린 소식은 본문까지 받아 data/source_cache.json에 저장"""
    from dataclasses import asdict
    hist = History()
    notices, src, failed = collect(CACHED, fallback=False)   # 옛 캐시를 새 시각으로 다시 저장하지 않게
    keep = []
    for name in CACHED - failed:
        new = sorted((n for n in notices if n.adapter == name and (not hist.seen(n) or remind(n, hist))), key=lambda n: n.posted, reverse=True)
        for n in new[:per_source]:
            try:
                n.body = n.body or src[name].detail(n)
            except Exception as e:
                log.warning("본문 실패 %s: %s", n.title[:40], str(e)[:100])
            if n.body:
                keep.append(n)
    CACHE.write_text(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "rows": [asdict(n) for n in keep]},
                                ensure_ascii=False, default=str), "utf8")
    log.info("캐시 저장 %d건 (실패 소스: %s)", len(keep), ",".join(sorted(failed)) or "없음")
    return 0


# 시청·구청 사이트는 해외(GitHub) IP 일부를 막음. 러너마다 IP가 달라 다음 실행에선 열리는 경우가 많음
LOCAL = {"news", "press", "health", "semicon", "giheung", "suji", "culture"}
DEFER_MIN = 45   # 시간대 시작 후 이 시간 안이면 미룸 (gate final 알림은 +90분)


def should_defer(failed, now):
    """용인 소스 절반 넘게 막혔고 아직 시간대 초반이면 이번 실행은 건너뛰고 다음 정시 실행에 맡김"""
    from gate import SLOTS
    if len(LOCAL & failed) * 2 <= len(LOCAL):
        return False
    mins = now.hour * 60 + now.minute
    started = [mins - (h * 60 + m) for h, m in SLOTS if mins >= h * 60 + m]
    return bool(started) and min(started) < DEFER_MIN


def prepare(n, src, content, avoid=(), strict=True):
    """본문 수집 → 카피 → 검수 → 렌더링. 본문이 부족하면 None"""
    n.body = n.body or src[n.adapter].detail(n)   # 캐시분은 본문이 이미 있음
    if len(n.body) < (60 if n.adapter == "culture" else 120):
        log.info("본문이 짧아 건너뜀: %s", n.title)
        return None
    if len(n.body) > 40000:   # 일부만 읽고 쓰면 조건을 빠뜨릴 수 있어 게시하지 않음
        log.info("본문이 너무 길어 건너뜀: %s", n.title)
        return None
    performer.enrich(n)
    if content:
        post = Post.model_validate_json(Path(content).read_text("utf8"))
        err = copywriter.verify(post, n)
        if err:
            raise RuntimeError("; ".join(err))
    else:
        post = copywriter.write(n, avoid=avoid, layout=layout_of(n), strict=strict)
    out = OUTPUT / f"{datetime.now():%Y%m%d_%H%M%S}_{n.uid.replace(':', '-')[:40]}"
    pngs = render(post, n, out)
    if FORMAT == "reels":
        make_reel(post, n, out)
    cap = quality.caption(post)
    # 12/13 사용자 요청: 좋아요·팔로우 부탁을 해시태그 바로 위에 (검수 뒤 고정 문구라 사실 검수 대상 아님)
    body, sep, tags = cap.rstrip().rpartition("\n\n")
    cap = f"{body}\n\n{FOLLOW_ASK}\n\n{tags}" if sep and tags.lstrip().startswith("#") else cap.rstrip() + f"\n\n{FOLLOW_ASK}"
    try:   # 허락받은 인스타 사진은 캡션에도 출처 (DM에서 약속한 것)
        cr = json.loads((out / "visual.json").read_text("utf8")).get("credit", "")
        accs = re.findall(r"@[\w.]+", cr.split("(허락받아 사용)")[0]) if "(허락받아 사용)" in cr else []
        if accs:
            cap = cap.rstrip() + "\n\n📷 " + " ".join(accs) + " 님 사진 (허락받아 사용)"
        if n.performer_photo and "위키미디어" in cr:   # CC BY 조건: 저작자·라이선스·편집 표시
            ph = n.performer_photo
            cap = cap.rstrip() + f"\n\n📷 {n.performer} 사진: {ph['by']}, {ph['license']}, Wikimedia Commons (잘라서 사용)"
    except (OSError, ValueError):
        pass
    (out / "caption.txt").write_text(cap, "utf8")
    if not content:   # 훅 후보 3개·선택 이유·심사 점수 (A/B 회고용)
        (out / "creative.json").write_text(json.dumps({"layout": layout_of(n), "rounds": copywriter.last_log},
                                                      ensure_ascii=False, indent=1), "utf8")
    (out / "post.json").write_text(post.model_dump_json(indent=1), "utf8")
    (out / "source.json").write_text(json.dumps(
        {"title": n.title, "url": n.url, "theme": n.theme, "body": n.body}, ensure_ascii=False, indent=1), "utf8")
    log.info("생성 완료 [%s] %s -> %s", n.theme, n.title, out)
    return out, pngs, cap


def post_of(out):
    try:
        return json.loads((out / "post.json").read_text("utf8"))
    except (OSError, ValueError):
        return {}


def creative_of(out, p):
    """히스토리에 남길 테마·훅 정보 (벤치마크 스크립트가 반응과 묶어 분석)"""
    try:
        c = json.loads((out / "creative.json").read_text("utf8"))
        last = c["rounds"][-1] if c["rounds"] else {}
        score = max([r["critic"]["total"] for r in c["rounds"] if r.get("critic")] or [0]) or None
        return {"layout": c["layout"], "hook_angle": (p.get("hook_options") or [{}])[p.get("hook_pick", 0)].get("angle"),
                "critic": score, "rounds": len(c["rounds"]), **visual_of(out)} if last is not None else {}
    except (OSError, ValueError, KeyError, IndexError):
        return visual_of(out)


def visual_of(out):
    """릴스에 쓴 배경 사진·스타일 (같은 사진 반복 방지 + 스타일별 반응 비교)"""
    try:
        v = json.loads((out / "visual.json").read_text("utf8"))
        return {"visual": v.get("style"), "photos": v.get("photos", [])}
    except (OSError, ValueError):
        return {}


def cross_post(hist, n, out):
    """같은 글을 Threads에도. 실패해도 인스타 게시 결과에는 영향 없음"""
    if not threads.enabled():
        return
    try:
        tr = threads.publish(out, threads.cover_of(out))
        hist.add(n, "threads", **tr)
        log.info("Threads 게시 완료 %s", tr["threads_url"])
    except Exception as e:
        log.warning("Threads 게시 실패 (인스타는 정상): %s", str(e)[:200])


def run(a):
    hist = History()
    notices, src, failed = collect(a.source)
    if not (a.dry_run or a.uid or a.source or a.force) and should_defer(failed, datetime.now()):
        log.warning("용인 소스 접속 막힘(%s): 다음 정시 실행에서 다시 시도", ",".join(sorted(LOCAL & failed)))
        return 0
    if a.uid:
        copywriter.MIN_USEFULNESS = 1   # 사람이 지정한 글은 실익 점수로 건너뛰지 않음 (사실 검수·심사 하한은 그대로)
        ranked = [n for n in notices if n.uid == a.uid]
        for n in ranked:
            n.theme = a.theme or theme_for(n)
            if not a.dry_run and hist.seen(n):
                log.error("이미 올린(또는 업로드 시도한) 소식입니다: %s", n.title)
                return 1
    else:
        ranked = rank(notices, hist, a.theme)
        if len(ranked) < 3:   # 01/02: 점수 하한 때문에 후보가 바닥나 시간대를 비우는 일 방지 → 하한 없이 다시
            import yongin1min.select as sel
            low, sel.MIN_SCORE = sel.MIN_SCORE, -999
            ranked = rank(notices, hist, a.theme)
            sel.MIN_SCORE = low
    if a.list:
        for n in ranked[:25]:
            print(f"{n.score:3d} {n.theme:8s} {n.posted} {n.uid:28s} {n.title[:60]}")
        return 0
    if not ranked:
        log.warning("새로 올릴 소식이 없습니다")
        if not a.dry_run and not a.list and not a.uid:
            pass_slot(hist, "새 소식 없음")
        return 0
    conn = None
    if not a.dry_run:   # 설정·간격 문제는 카피 생성 전에 확인
        uploader.check_pace(hist, a.force)
        conn = uploader.connect()
    if not a.uid:
        ranked = editor.choose(ranked, hist)
    done = failed = skipped = 0
    weak = []   # 점수 때문에 건너뛴 후보 (01/02 사용자: "점수 매긴다고 안 올리지 말고 알아서 올려")

    def order():   # 다 건너뛰면 마지막에 1등 후보를 점수 하한 없이 한 번 더 (사실 검수는 그대로)
        yield from ((n, True) for n in ranked)
        if weak and not a.uid:
            log.info("후보가 모두 점수 미달 → 1등 후보를 그대로 게시 시도: %s", weak[0].title)
            yield weak[0], False
    for n, strict in order():
        if done >= a.limit or failed >= 3:
            break
        if strict and skipped >= 7:
            continue
        try:
            avoid = [x for r in hist.rows[-12:] for x in r.get("phrases", []) if x]
            made = prepare(n, src, a.content, avoid, strict)
        except copywriter.Skip as e:
            log.info("건너뜀 %s: %s", n.title, e)
            skipped += 1
            weak.append(n)
            if not a.dry_run:   # 같은 글을 다시 판단하느라 사용량을 쓰지 않도록 기록
                hist.add(n, "skipped")
            continue
        except Exception as e:
            import requests
            if not isinstance(e, requests.RequestException):   # 사이트 접속 실패는 다음 후보로 (3번 막혀서 그날 0개 되던 문제, 01/03)
                failed += 1
            log.error("생성 실패 %s: %s", n.title, e)
            if not a.dry_run and "검수 통과 실패" in str(e):   # 오늘은 같은 글을 다시 시도하지 않음
                hist.add(n, "failed")
            continue
        if not made:
            continue
        out, pngs, cap = made
        done += 1
        if a.dry_run:
            continue
        if done > 1:
            uploader.check_pace(hist)
        # 응답이 끊겨도 다음 실행에서 중복 업로드되지 않도록 먼저 기록
        hist.add(n, "uploading", output=out.name, theme=n.theme, forced=a.force)
        res = (uploader.upload_reel(conn, out / "reel.mp4", out / "reel_cover.jpg", cap) if FORMAT == "reels"
               else uploader.upload(conn, to_jpeg(pngs), cap))
        p = post_of(out)
        cr = creative_of(out, p)
        hist.add(n, "posted", phrases=[p.get(k, "") for k in ("lead", "fact_heading", "point_heading", "closing")] + p.get("headline", []),
                 **cr, **res)
        log.info("업로드 완료 %s %s", res["media_id"], res["post_url"])
        if not os.environ.get("GITHUB_ACTIONS"):   # 12/25 PC 게시 기록을 안 올려서 클라우드가 같은 글을 또 올림 → PC 게시는 바로 push
            import subprocess
            for c in (["git", "pull", "-q", "--rebase", "--autostash"], ["git", "commit", "-qm", "history (PC)", "--", "data/posted_history.json"], ["git", "push", "-q"]):
                if subprocess.run(c).returncode:
                    log.error("PC 게시 기록 push 실패: %s → 직접 data/posted_history.json을 push하세요", " ".join(c))
                    break
        cross_post(hist, n, out)
    if not done and not failed and skipped and not a.dry_run and not a.uid:
        pass_slot(hist, f"후보 {skipped}개 모두 약해서")
    return 0 if done or not failed else 1


def pass_slot(hist, why):
    """올릴 만한 소식이 없으면 억지로 채우지 않고 이 시간대를 비움 (gate.py가 몫을 채운 것으로 셈)"""
    from types import SimpleNamespace
    now = datetime.now()
    hist.add(SimpleNamespace(uid=f"pass:{now:%Y%m%d%H}", title=f"(이번 시간 게시 안 함: {why})", url=""), "passed")
    log.info("이번 시간대는 게시하지 않음: %s", why)


def threads_cmd(a):
    try:
        if a.action == "check":
            me = threads._call("GET", "me", fields="id,username")
            print("Threads 연결 OK:", me.get("username"), "| 게시 사용:", threads.enabled())
        elif a.action == "refresh":
            exp = threads.refresh_token(auto=a.auto)
            print("새 토큰 만료일:", exp) if exp else print("갱신 필요 없음")
        elif a.action == "stats":
            stats = threads.collect_stats(History().rows)
            by = {}
            for s in stats.values():
                by.setdefault(s.get("opener") or "(이전 형식)", []).append(threads.score(s))
            for k, v in sorted(by.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
                print(f"{k:12s} 게시 {len(v)}건 평균점수 {sum(v) / len(v):.1f}")
        else:
            out = Path(a.out)
            if a.dry_run:
                print("\n\n--- 댓글 ---\n".join(threads.text_of(json.loads((out / "post.json").read_text("utf8")))))
            else:
                print(threads.publish(out, threads.cover_of(out)))
        return 0
    except Exception as e:
        log.error("%s", e)
        return 2


def main():
    sys.stdout.reconfigure(encoding="utf8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS / f"{datetime.now():%Y%m%d}.log", encoding="utf8")])
    for q in ("httpx",):
        logging.getLogger(q).setLevel(logging.WARNING)
    p = argparse.ArgumentParser(description="용인시1분정보 인스타그램 파이프라인")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="수집 -> 카드 생성 -> 업로드")
    r.add_argument("--dry-run", action="store_true", help="업로드 없이 생성까지만")
    r.add_argument("--list", action="store_true", help="후보 목록만 출력")
    r.add_argument("--theme", choices=["magazine", "benefit", "estate"])
    r.add_argument("--limit", type=int, default=1)
    r.add_argument("--source", nargs="*", help="특정 소스만")
    r.add_argument("--force", action="store_true", help="간격·횟수 제한 1회 무시 (수동 시험용)")
    r.add_argument("--uid", help="특정 소식 지정")
    r.add_argument("--content", help="카피 JSON 직접 지정 (--uid와 함께)")
    sub.add_parser("cache", help="PC 전용: 용인 소스 수집해 data/source_cache.json 저장")
    t = sub.add_parser("threads", help="Threads 도구")
    t.add_argument("action", choices=["check", "refresh", "post", "stats"])
    t.add_argument("--out", help="post: 이미 인스타에 올린 output 폴더 (수동 시험)")
    t.add_argument("--dry-run", action="store_true", help="post: 게시 없이 Threads 글만 출력")
    t.add_argument("--auto", action="store_true", help="refresh: 7일마다만 갱신 (클라우드용)")
    a = p.parse_args()
    if a.cmd == "threads":
        return threads_cmd(a)
    if a.cmd == "cache":
        return save_cache()
    if a.content and not a.uid:
        p.error("--content는 --uid와 함께 사용하세요")
    try:
        return run(a)
    except uploader.Pace as e:   # 오늘 몫을 다 올렸거나 간격 대기: 정상
        log.info("%s", e)
        return 0
    except (uploader.NotReady, uploader.ApiError) as e:
        log.error("%s", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
