"""공식 API로 읽을 수 있는 지표를 매일 data/ig_metrics.json에 쌓는다 (PC가 꺼져 있어도 Actions에서).
지금 토큰: 팔로워 수·글별 좋아요·댓글만. instagram_manage_insights 권한이 생기면 조회·도달·저장·공유도 자동으로 들어간다."""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from yongin1min.uploader import PAUSE_FILE, ApiError, _call, _token, env  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data/ig_metrics.json"
METRICS = "views,reach,saved,shares,total_interactions"


def main():
    t, u = _token(), env("IG_USER_ID")
    paused_before = PAUSE_FILE.exists()
    try:
        me = _call("GET", u, t, fields="followers_count,media_count")
    except ApiError:   # 토큰 문제 진단: 값은 안 찍고 길이·앞 3글자·부여된 권한 이름만
        import requests
        from yongin1min.uploader import API
        perms = requests.get(f"{API}/me/permissions", params={"access_token": t}, timeout=30).json()
        print(f"토큰 길이 {len(t)}, 시작 {t[:3]}, 권한 {[x['permission'] for x in perms.get('data', []) if x['status'] == 'granted'] or perms.get('error', {}).get('message', '')[:120]}")
        pages = requests.get(f"{API}/me/accounts", params={"access_token": t, "fields": "name,instagram_business_account{username}"}, timeout=30).json()
        print("보이는 페이지:", [(x.get("name"), x.get("instagram_business_account", {}).get("username")) for x in pages.get("data", [])] or pages)
        raise
    posts = []
    for m in _call("GET", f"{u}/media", t, fields="id,timestamp,permalink,like_count,comments_count,caption", limit=15)["data"]:
        p = {k: m.get(k) for k in ("timestamp", "permalink", "like_count", "comments_count")}
        p["hook"] = (m.get("caption") or "").split("\n")[0][:60]
        try:
            p.update({d["name"]: d["values"][0]["value"] for d in _call("GET", f"{m['id']}/insights", t, metric=METRICS)["data"]})
        except ApiError:
            # 권한 없음(#10): 좋아요·댓글만 기록. _call이 만든 게시 정지 파일은 지움(읽기 전용 조회라 게시를 멈출 이유 없음)
            if not paused_before:
                PAUSE_FILE.unlink(missing_ok=True)
        posts.append(p)
    rows = json.loads(OUT.read_text("utf8")) if OUT.exists() else []
    rows = [r for r in rows if r["date"] != f"{datetime.now():%Y-%m-%d}"]   # 하루 한 줄 (재실행하면 덮어씀)
    rows.append({"date": f"{datetime.now():%Y-%m-%d}", "at": f"{datetime.now():%H:%M}",
                 "followers": me.get("followers_count"), "media": me.get("media_count"), "posts": posts})
    OUT.write_text(json.dumps(rows[-90:], ensure_ascii=False, indent=1), "utf8")
    print(f"팔로워 {me.get('followers_count')} · 글 {len(posts)}개 기록 (인사이트 {'있음' if 'views' in posts[0] else '권한 없음'})")


if __name__ == "__main__":
    main()
