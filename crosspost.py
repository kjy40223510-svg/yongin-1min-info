"""PC 전용: shorts2040 영상을 인스타 릴스로 한 번 올림 (12/25 사용자 '싹 다 갈아').
사용: python crosspost.py data/crosspost/<이름>   (같은 이름의 .mp4 .jpg .txt 필요)
기록은 forced=True로 남겨 하루 2개 몫에 세지 않고, 같은 이름은 두 번 올리지 않음."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from yongin1min import uploader
from yongin1min.history import History

base = Path(sys.argv[1])
hist = History()
n = SimpleNamespace(uid=f"crosspost:{base.name}", title=f"(shorts2040 영상) {base.name}", url="")
if any(r["uid"] == n.uid and r["status"] == "posted" for r in hist.rows):
    sys.exit(f"이미 올림: {n.uid}")
hist.add(n, "uploading", forced=True)
res = uploader.upload_reel(uploader.connect(), base.with_suffix(".mp4"), base.with_suffix(".jpg"),
                           base.with_suffix(".txt").read_text("utf8").strip())
hist.add(n, "posted", forced=True, **res)
print("업로드 완료", res["post_url"])
for c in (["git", "pull", "-q", "--rebase", "--autostash"], ["git", "commit", "-qm", "history (crosspost)", "--", "data/posted_history.json"], ["git", "push", "-q"]):
    if subprocess.run(c).returncode:
        sys.exit("기록 push 실패: data/posted_history.json을 직접 push하세요")
