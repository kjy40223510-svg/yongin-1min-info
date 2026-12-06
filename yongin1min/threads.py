"""인스타 게시가 끝난 글을 같은 계정(@yongin_1min_info)의 Threads에도 올립니다. 메타 공식 Threads API만 씁니다.
Threads가 실패해도 인스타 게시에는 영향이 없고, 토큰·정책 오류면 THREADS_PAUSED.txt를 만들어 Threads만 멈춥니다."""
import json
import re
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from .config import DATA, IG_USERNAME, ROOT, env
from .uploader import ApiError, _cloud

API = "https://graph.threads.net/v1.0"
PAUSE_FILE = DATA / "THREADS_PAUSED.txt"
TOKEN_INFO = DATA / "threads_token.json"   # 만료일·갱신일 (평문 토큰은 저장하지 않음)
TOKEN_ENC = DATA / "threads_token.enc"     # 자동 갱신된 토큰 (THREADS_KEY로 암호화, 키는 GitHub Secret에만)
MAX_CHARS, TOPIC = 500, "용인"


def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(env("THREADS_KEY").encode()) if env("THREADS_KEY") else None


def token():
    """자동 갱신된 암호화 토큰이 있으면 그것을, 없으면 .env/Secret의 THREADS_ACCESS_TOKEN"""
    f = _fernet()
    if f and TOKEN_ENC.exists():
        try:
            return f.decrypt(TOKEN_ENC.read_bytes()).decode()
        except Exception:
            pass
    return env("THREADS_ACCESS_TOKEN")


def enabled():
    return bool(token()) and not PAUSE_FILE.exists()


def _call(method, path, **params):
    params["access_token"] = token()
    if not params["access_token"]:
        raise ApiError("THREADS_ACCESS_TOKEN이 없습니다. README의 Threads 연결 순서를 참고하세요.")
    try:
        kw = {"params": params} if method == "GET" else {"data": params}
        r = requests.request(method, f"{API}/{path}", timeout=60, **kw)
        js = r.json()
    except (requests.RequestException, ValueError) as e:
        raise ApiError(f"Threads 통신 오류: {type(e).__name__}") from None
    if "error" in js or not r.ok:
        e = js.get("error", {})
        msg = f"Threads {e.get('code')}/{e.get('error_subcode')} {e.get('message', '')[:200]}"
        if e.get("code") in (4, 9, 10, 17, 32, 102, 190, 200, 368, 613):
            PAUSE_FILE.write_text(f"{date.today()} {msg}\n원인을 확인한 뒤 이 파일을 지우면 Threads 게시가 재개됩니다.", "utf8")
        raise ApiError(msg)
    return js


TAGS = {"home": "용인부동산", "play": "용인나들이", "food": "용인맛집", "money": "용인생활정보", "move": "용인교통", "notice": "용인소식"}


# 사실 주장 없는 주제별 첫 줄(스크롤 멈춤용)과 댓글을 부르는 마지막 질문
OPENERS = {"home": "용인 청약·분양 기다리던 분들 👀", "play": "용인에서 뭐 할지 고민이라면 👀",
           "food": "용인 동네 맛집·카페 찾는 분들 👀", "money": "놓치기 쉬운 용인 혜택 소식이에요 👀",
           "move": "용인 교통 소식 하나 가져왔어요 👀", "notice": "용인 이웃님들, 알아두면 좋은 소식이에요 👀"}
ASKS = {"home": "청약 넣어보실 분 계세요? 댓글로 같이 정보 나눠요", "play": "같이 갈 사람 있으면 댓글로 불러주세요 🙌",
        "food": "가보신 곳 있으면 댓글로 후기 남겨주세요", "money": "해당될 것 같은 분께 공유해 주세요",
        "move": "출퇴근길에 도움이 될까요? 의견 댓글로 남겨주세요", "notice": "궁금한 점은 댓글로 남겨주세요"}


def _fit(lines, limit):
    """줄 단위로 limit 안에 들어갈 만큼만"""
    out = []
    for l in lines:
        if len("\n".join(out + [l])) > limit:
            break
        out.append(l)
    return out


def text_of(p: dict):
    """Threads 전용 (본문, 내 댓글). 검수를 통과한 카드 내용만 쓰므로 새 사실이 생기지 않습니다.
    본문: 주제별 첫 줄 → 헤드라인 → 핵심 3줄 → 댓글 유도 → 질문 → 주제 태그 1개 (짧게, 클릭·댓글 유도)
    댓글: 꼭 알아둘 점·나머지 정보·출처"""
    topic = p.get("topic", "notice")
    src = re.search(r"\(출처:[^)]*\)", p.get("closing", ""))
    facts = [f"✔️ {x['label']} {x['value']}" for x in p.get("facts", [])]
    points = [f"{x.get('emoji', '')} {x['title']}\n{x['body']}".strip() for x in p.get("points", [])]
    tag = f"#{TAGS.get(topic, '용인소식')}"
    head = [OPENERS.get(topic, OPENERS["notice"]), "", f"{' '.join(p['headline'])} {p.get('cover_emoji', '')[:2]}".strip()]
    tail = ["", "👇 꼭 알아둘 점은 댓글에 정리했어요", ASKS.get(topic, ASKS["notice"]), "", tag]
    room = MAX_CHARS - len("\n".join(head + [""] + tail)) - 1
    shown = _fit(facts[:3], room)
    main = "\n".join(head + [""] + shown + tail)
    rest = facts[len(shown):]
    reply = "\n\n".join(_fit(points + (["\n".join(rest)] if rest else []), MAX_CHARS - 60))
    reply = f"{reply}\n\n저장해두면 필요할 때 바로 꺼내 볼 수 있어요 {src.group(0) if src else ''}".strip()
    return main, reply[:MAX_CHARS]


def _wait(cid, tries=40):
    for _ in range(tries):
        s = _call("GET", cid, fields="status,error_message")
        if s.get("status") == "FINISHED":
            return
        if s.get("status") in ("ERROR", "EXPIRED"):
            raise ApiError(f"Threads 미디어 처리 실패: {s.get('error_message', s.get('status'))}")
        time.sleep(15)
    raise ApiError("Threads 미디어 처리 시간 초과")


def publish(out: Path, images):
    """검수된 카드 내용으로 Threads 본문 + 카드 이미지(여러 장이면 넘겨보기) 게시 후, 내 댓글로 상세 정보"""
    me = _call("GET", "me", fields="id,username")
    if me.get("username") != IG_USERNAME:
        raise ApiError(f"Threads 토큰 계정 불일치: {me.get('username')}")
    main, reply = text_of(json.loads((out / "post.json").read_text("utf8")))
    (out / "threads.txt").write_text(f"{main}\n\n--- 댓글 ---\n{reply}", "utf8")
    hosted = []
    try:
        for img in images:
            with open(img, "rb") as f:
                hosted.append(_cloud("upload", files={"file": f}))
        if len(hosted) == 1:
            cid = _call("POST", "me/threads", media_type="IMAGE", image_url=hosted[0]["secure_url"], text=main)["id"]
        else:
            kids = [_call("POST", "me/threads", media_type="IMAGE", image_url=h["secure_url"], is_carousel_item="true")["id"]
                    for h in hosted]
            for k in kids:
                _wait(k)
            cid = _call("POST", "me/threads", media_type="CAROUSEL", children=",".join(kids), text=main)["id"]
        _wait(cid)
        mid = _call("POST", "me/threads_publish", creation_id=cid)["id"]
    finally:
        for h in hosted:
            try:
                _cloud("destroy", public_id=h["public_id"])
            except Exception:
                pass
    res = {"threads_id": mid, "threads_url": ""}
    try:
        res["threads_url"] = _call("GET", mid, fields="permalink").get("permalink", "")
    except ApiError:
        pass
    try:   # 댓글 실패는 본문 게시 결과에 영향 없음
        rid = _call("POST", "me/threads", media_type="TEXT", text=reply, reply_to_id=mid)["id"]
        _wait(rid, tries=8)
        res["threads_reply_id"] = _call("POST", "me/threads_publish", creation_id=rid)["id"]
    except ApiError as e:
        res["threads_reply_error"] = str(e)[:120]
    return res


def cover_of(out: Path):
    """첨부할 카드 이미지: 1080x1350 카드 전부(JPEG, 넘겨보기)"""
    from .render import to_jpeg
    return to_jpeg(sorted(out.glob("card_*.png")))


def refresh_token(auto=False):
    """장기 토큰(60일) 갱신 → 만료일 기록. 발급 후 24시간이 지나야 갱신됩니다.
    auto: 마지막 갱신 후 7일이 지났을 때만 갱신하고 암호화 파일에 저장 (클라우드 실행용)"""
    info = json.loads(TOKEN_INFO.read_text("utf8")) if TOKEN_INFO.exists() else {}
    if auto:
        if not _fernet():
            return None
        last = date.fromisoformat(info.get("refreshed", info.get("issued", "2000-01-01")))
        if (date.today() - last).days < 7:
            return None
    r = requests.get(f"{API.rsplit('/', 1)[0]}/refresh_access_token",
                     params={"grant_type": "th_refresh_token", "access_token": token()}, timeout=60)
    js = r.json()
    if "access_token" not in js:
        raise ApiError(f"갱신 실패: {js.get('error', {}).get('message', r.status_code)}")
    new = js["access_token"]
    f = _fernet()
    if f:
        TOKEN_ENC.write_bytes(f.encrypt(new.encode()))
    p = ROOT / ".env"
    if p.exists():
        lines = [l for l in p.read_text("utf8").splitlines() if not l.startswith("THREADS_ACCESS_TOKEN=")]
        p.write_text("\n".join(lines + [f"THREADS_ACCESS_TOKEN={new}"]) + "\n", "utf8")
    exp = date.today() + timedelta(seconds=js.get("expires_in", 0))
    TOKEN_INFO.write_text(json.dumps({"issued": info.get("issued", date.today().isoformat()),
                                      "refreshed": date.today().isoformat(), "expires": exp.isoformat()}), "utf8")
    return exp
