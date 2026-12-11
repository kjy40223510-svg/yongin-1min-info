"""인스타 사진 사용 허락 관리 (사진은 허락받은 것만 씀)

흐름: 후보 추가(add) → DM 문구 만들기(dm, 사용자가 직접 보냄) → 허락 오면 사진 등록(approve) → 릴스 배경에 자동 사용
      거절(decline)·삭제 요청(revoke)이면 다음 게시물부터 바로 빠짐

  python scripts/photo_permission.py add https://www.instagram.com/p/XXXX/ --account someone --place "기흥호수공원" --keywords 기흥호수,호수공원 --season autumn
  python scripts/photo_permission.py dm            # 아직 안 보낸 후보의 DM 문구 출력 + '요청함'으로 표시
  python scripts/photo_permission.py approve 3 --file "C:/Users/.../받은사진.jpg"
  python scripts/photo_permission.py decline 3     # 거절
  python scripts/photo_permission.py revoke 3      # 허락 취소/삭제 요청 → 사진 파일 지우고 사용 중지
  python scripts/photo_permission.py list

DM은 인스타 정책상 자동 발송하지 않습니다(계정 정지 위험). 문구만 만들어 드리고 사용자가 직접 보냅니다.
허락 DM 화면은 캡처해 두세요(분쟁 시 증빙)."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/photo_permissions.json"
DIR = ROOT / "assets/permitted"
HANDLE = "@yongin_1min_info"

DM = """안녕하세요! 용인 소식을 매일 정리해 올리는 {handle} 입니다 🙂
올려주신 {place} 사진이 너무 예뻐서 연락드렸어요.
혹시 이 사진을 저희 릴스 배경으로 써도 될까요? ({url})

· 사진 위에 소식 글자를 얹어 쓰고, 화면과 캡션에 @{account} 님 출처를 꼭 표기할게요
· 원본 화질 파일을 보내주시면 더 예쁘게 쓸 수 있어요 (이 사진 그대로도 괜찮아요)
· 나중에라도 내려달라고 하시면 바로 빼고 앞으로 쓰지 않을게요

편하실 때 답 주시면 감사하겠습니다!"""


def load():
    return json.loads(DB.read_text("utf8")) if DB.exists() else []


def save(rows):
    DB.parent.mkdir(exist_ok=True)
    DB.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf8")


def find(rows, i):
    for r in rows:
        if r["id"] == i:
            return r
    sys.exit(f"{i}번 없음")


def main():
    sys.stdout.reconfigure(encoding="utf8")
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("url")
    a.add_argument("--account", required=True)
    a.add_argument("--place", required=True, help="사진 속 장소 (DM·출처에 씀)")
    a.add_argument("--keywords", default="", help="글에 이 말이 있으면 이 사진을 먼저 씀 (쉼표 구분)")
    a.add_argument("--season", default="", choices=["", "spring", "summer", "autumn", "winter"])
    a.add_argument("--note", default="")
    sub.add_parser("dm")
    sub.add_parser("list")
    ap = sub.add_parser("approve")
    ap.add_argument("id", type=int)
    ap.add_argument("--file", required=True, help="허락받은 사진 파일 (원작자가 보내준 원본 또는 저장한 사진)")
    for c in ("decline", "revoke"):
        sub.add_parser(c).add_argument("id", type=int)
    o = p.parse_args()
    rows = load()

    if o.cmd == "add":
        acc = o.account.lstrip("@")
        if any(r["url"] == o.url for r in rows):
            sys.exit("이미 있는 사진")
        rows.append(dict(id=max([r["id"] for r in rows] or [0]) + 1, url=o.url, account=acc, place=o.place,
                         keywords=[k.strip() for k in o.keywords.split(",") if k.strip()], season=o.season, note=o.note,
                         status="candidate", added=str(date.today())))
        save(rows)
        print("추가:", rows[-1]["id"], acc, o.place)
    elif o.cmd == "dm":
        todo = [r for r in rows if r["status"] == "candidate"]
        for r in todo:
            print(f"\n===== {r['id']}번 → @{r['account']} (DM 보내기: https://www.instagram.com/{r['account']}/) =====")
            print(DM.format(handle=HANDLE, place=r["place"], url=r["url"], account=r["account"]))
            r["status"], r["requested"] = "requested", str(date.today())
        save(rows)
        print(f"\n{len(todo)}건 DM 문구. 보낸 뒤 허락 오면: approve 번호 --file 사진경로")
    elif o.cmd == "approve":
        r = find(rows, o.id)
        DIR.mkdir(parents=True, exist_ok=True)
        im = ImageOps.exif_transpose(Image.open(o.file)).convert("RGB")
        im.thumbnail((1600, 1600))
        f = DIR / f"{r['id']:03d}_{r['account']}.jpg"
        im.save(f, quality=86, optimize=True)
        r.update(status="approved", approved=str(date.today()), file=str(f.relative_to(ROOT)).replace("\\", "/"))
        save(rows)
        print("등록:", r["file"], "→ 다음 게시물부터 사용. 허락 DM 캡처는 따로 보관해 두세요.")
    elif o.cmd in ("decline", "revoke"):
        r = find(rows, o.id)
        if r.get("file"):
            (ROOT / r["file"]).unlink(missing_ok=True)
        r.update(status="declined" if o.cmd == "decline" else "revoked", file=None, closed=str(date.today()))
        save(rows)
        print(f"{r['id']}번 {r['status']} — 앞으로 쓰지 않음")
    else:
        for r in rows:
            print(f"{r['id']:>3} {r['status']:<10} @{r['account']:<22} {r['place']}  {r['url']}")


if __name__ == "__main__":
    main()
