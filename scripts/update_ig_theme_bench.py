"""인스타 테마 벤치마크 누적기

  python scripts/update_ig_theme_bench.py add --account 계정 --url 링크 --pattern 사진표지 --hook "겨울에 가면 딱 좋은 용인 카페 10곳" [--note ..] [--likes N]
      → 잘 되는 외부 게시물 관찰 기록을 benchmark/instagram/refs.jsonl 에 추가 (사람이 본 것만, 이미지·본문 복사 없이 패턴만)
  python scripts/update_ig_theme_bench.py own
      → 우리 계정 게시물 반응(좋아요·댓글, 권한이 있으면 도달·저장·공유)을 읽기 전용으로 받아 히스토리의 테마·훅과 묶어 저장
  python scripts/update_ig_theme_bench.py report
      → 테마(layout)·훅 유형별 평균 반응, 외부 패턴 빈도를 benchmark/instagram/bench_report.md 로 정리

게시용 uploader._call 은 권한 오류 시 게시를 일시정지(PAUSED.txt)하므로 여기서는 쓰지 않고 별도로 읽기만 합니다."""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from yongin1min.config import HISTORY_FILE, env  # noqa: E402

BENCH = ROOT / "benchmark/instagram"
REFS, OWN, REPORT = BENCH / "refs.jsonl", BENCH / "own_posts.json", BENCH / "bench_report.md"
API = "https://graph.facebook.com/v27.0"


def _get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {env('IG_ACCESS_TOKEN')}"}, timeout=60)
    js = r.json()
    if "error" in js:
        raise RuntimeError(f"{js['error'].get('code')} {js['error'].get('message', '')[:120]}")
    return js


def add(a):
    BENCH.mkdir(parents=True, exist_ok=True)
    row = {"at": datetime.now().isoformat(timespec="seconds"), "account": a.account, "url": a.url, "pattern": a.pattern,
           "hook": a.hook, "note": a.note, "likes": a.likes}
    with REFS.open("a", encoding="utf8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("추가:", row)


def own(_):
    if not env("IG_ACCESS_TOKEN") or not env("IG_USER_ID"):
        sys.exit("IG_ACCESS_TOKEN / IG_USER_ID 가 없습니다 (.env 또는 GitHub Secrets)")
    media = _get(f"{env('IG_USER_ID')}/media", limit=50,
                 fields="id,permalink,timestamp,media_product_type,like_count,comments_count").get("data", [])
    hist = json.loads(HISTORY_FILE.read_text("utf8")) if HISTORY_FILE.exists() else []
    by_id = {r.get("media_id"): r for r in hist if r.get("status") == "posted"}
    insights_ok = True
    for m in media:
        h = by_id.get(m["id"], {})
        m.update({k: h.get(k) for k in ("layout", "hook_angle", "visual", "critic", "theme", "title")})
        if insights_ok:
            try:
                metrics = "reach,saved,shares,total_interactions" + (",views" if m.get("media_product_type") == "REELS" else "")
                for d in _get(f"{m['id']}/insights", metric=metrics).get("data", []):
                    m[d["name"]] = (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value"))
            except Exception as e:   # 인사이트 권한(instagram_business_manage_insights)이 없으면 좋아요·댓글만
                insights_ok = False
                print("인사이트 없이 진행:", e)
    BENCH.mkdir(parents=True, exist_ok=True)
    OWN.write_text(json.dumps({"updated": datetime.now().isoformat(timespec="seconds"), "media": media},
                              ensure_ascii=False, indent=1), "utf8")
    print(f"{len(media)}개 게시물 저장 → {OWN.relative_to(ROOT)}")


def _score(m):
    """비교용 반응 점수: 저장·공유를 가장 무겁게 (팔로우·재방문 신호)"""
    return (m.get("like_count") or 0) + 3 * (m.get("comments_count") or 0) + 5 * (m.get("saved") or 0) + 5 * (m.get("shares") or 0)


def report(_):
    lines = [f"# 인스타 테마 벤치마크 리포트\n\n생성: {datetime.now():%Y-%m-%d %H:%M}\n"]
    media = json.loads(OWN.read_text("utf8"))["media"] if OWN.exists() else []
    for key, title in (("layout", "테마(레이아웃)별"), ("hook_angle", "훅 유형별"), ("visual", "화면 스타일(사진형 v3 vs 이전)별")):
        g = defaultdict(list)
        for m in media:
            g[m.get(key) or "(테마 v1 / 기록 없음)"].append(m)
        lines.append(f"\n## 우리 계정 {title} 반응\n\n| 구분 | 게시물 | 평균 점수 | 평균 좋아요 | 평균 댓글 | 평균 저장 | 평균 도달 |\n|---|---|---|---|---|---|---|")
        for k, ms in sorted(g.items(), key=lambda kv: -sum(map(_score, kv[1])) / len(kv[1])):
            avg = lambda f: sum((x.get(f) or 0) for x in ms) / len(ms)
            lines.append(f"| {k} | {len(ms)} | {sum(map(_score, ms)) / len(ms):.1f} | {avg('like_count'):.1f} | {avg('comments_count'):.1f} | "
                         f"{avg('saved'):.1f} | {avg('reach'):.0f} |")
    refs = [json.loads(x) for x in REFS.read_text("utf8").splitlines() if x.strip()] if REFS.exists() else []
    pat = defaultdict(int)
    for r in refs:
        pat[r["pattern"]] += 1
    lines.append(f"\n## 외부 관찰 패턴 빈도 (refs.jsonl {len(refs)}건)\n")
    lines += [f"- {k}: {v}건" for k, v in sorted(pat.items(), key=lambda kv: -kv[1])] or ["- 아직 없음"]
    lines.append("\n점수 = 좋아요 + 3×댓글 + 5×저장 + 5×공유. 게시물이 적을 때(테마별 5건 미만)는 우연일 수 있으니 판단을 미룹니다.")
    REPORT.write_text("\n".join(lines) + "\n", "utf8")
    print("\n".join(lines))


def main():
    sys.stdout.reconfigure(encoding="utf8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--account", required=True)
    a.add_argument("--url", required=True)
    a.add_argument("--pattern", required=True, help="예: 사진표지+하단흰글씨, 정보표, 날짜배지, 모음집(.zip), 숫자N곳")
    a.add_argument("--hook", default="")
    a.add_argument("--note", default="")
    a.add_argument("--likes", type=int)
    sub.add_parser("own")
    sub.add_parser("report")
    x = p.parse_args()
    {"add": add, "own": own, "report": report}[x.cmd](x)


if __name__ == "__main__":
    main()
