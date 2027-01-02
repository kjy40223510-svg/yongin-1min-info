"""지금 올려야 할 몫이 밀려 있는지 확인 (표준 라이브러리만 사용, 설치 전에 실행).
사용: python gate.py        -> GITHUB_OUTPUT에 due=true/false
      python gate.py final  -> 하루 몫을 못 채웠으면 실패(GitHub 알림)"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

SLOTS = ((19, 0), (22, 0))   # 12/26 인사이트: 19~23시 글 58·109·124회 vs 12~15시 글 3·5·5·12회 → 저녁·밤 두 번
# 12/30: GitHub 예약 실행이 저녁엔 거의 안 돌고(12/29·30 저녁 0번) PC도 잘 안 켜짐 → 15시 이후 첫 실행에서 1개는 미리 확보
EARLY = (19, 0)   # 01/02: 낮 미리 게시는 끔. 저녁 19·22시는 relay.yml(낮에 시작해 클라우드에서 기다림)이 걸어 줌
DAY_START = 6      # 새벽 수동 게시는 하루 몫에서 제외
MAX_TRIES = 5      # 결과가 불확실한 업로드가 반복될 때의 상한
HISTORY = Path(__file__).parent / "data/posted_history.json"


def today(rows, now):
    """(오늘 게시 완료 수, 오늘 업로드 시도 수). 강제(수동 시험) 게시는 제외"""
    day = [r for r in rows if datetime.fromisoformat(r["at"]).date() == now.date()
           and datetime.fromisoformat(r["at"]).hour >= DAY_START]
    forced = {r["uid"] for r in rows if r.get("forced")}
    count = lambda s: sum(r["status"] == s and r["uid"] not in forced for r in day)
    # passed: 올릴 만한 소재가 없어 그 시간대를 일부러 비운 기록 → 몫을 채운 것으로 셈 (누락 알림 안 함)
    return count("posted") + count("passed"), count("uploading")


def due(rows, now):
    posted, tries = today(rows, now)
    slots = max(sum((now.hour, now.minute) >= s for s in SLOTS), int((now.hour, now.minute) >= EARLY))
    return posted < slots and tries < MAX_TRIES


if __name__ == "__main__":
    rows = json.loads(HISTORY.read_text("utf8")) if HISTORY.exists() else []
    now = datetime.now()
    posted, tries = today(rows, now)
    print(f"{now:%m-%d %H:%M} 오늘 게시 {posted}/{len(SLOTS)} (시도 {tries})")
    if sys.argv[1:] == ["final"]:
        tok = Path(__file__).parent / "data/threads_token.json"
        if tok.exists() and now.hour >= 22:   # Threads 장기 토큰은 60일. 만료 7일 전부터 알림
            left = (datetime.fromisoformat(json.loads(tok.read_text("utf8"))["expires"]) - now).days
            if left < 7:
                sys.exit(f"Threads 토큰 만료 {left}일 전: 자동 갱신 실패. Claude에게 Threads 토큰 확인 요청")
        # 시간대가 지난 지 90분이 넘었는데 그 몫이 안 올라갔으면 바로 실패 알림 (GitHub 메일)
        late = sum(now.hour * 60 + now.minute >= h * 60 + m + 90 for h, m in SLOTS)
        if posted < late:
            sys.exit(f"오늘 {posted}건만 게시됨 (지금까지 {late}건 예정): 확인 필요")
    elif os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"due={'true' if due(rows, now) else 'false'}\n")
    else:
        print("due", due(rows, now))
