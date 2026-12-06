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


def text_of(p: dict):
    """Threads 전용 글: 검수를 통과한 카드 내용(헤드라인·facts·points)만으로 짧은 구어체 브리핑을 만듭니다.
    새 사실을 만들지 않으므로 별도 LLM 호출·검수가 필요 없습니다. 해시태그는 주제 태그 1개만"""
    src = re.search(r"\(출처:[^)]*\)", p.get("closing", ""))
    head = f"용인 이웃님들, {' '.join(p['headline'])} {p.get('cover_emoji', '')[:2]}".strip()
    facts = [f"· {x['label']}: {x['value']}" for x in p.get("facts", [])]
    points = [f"{x.get('emoji', '')} {x['title']} — {x['body']}".strip() for x in p.get("points", [])]
    end = f"필요한 분께 공유해 주시고, 궁금한 건 댓글로 남겨주세요. {src.group(0) if src else ''}".strip()
    tail = f"\n\n#{TAGS.get(p.get('topic'), '용인소식')}"
    parts = [head, p.get("sub", ""), "\n".join(facts), "\n".join(points), end]
    while len("\n\n".join(x for x in parts if x)) + len(tail) > MAX_CHARS and points:   # 길면 팁부터 덜어냄
        points.pop()
        parts[3] = "\n".join(points)
    body = "\n\n".join(x for x in parts if x)
    if len(body) + len(tail) > MAX_CHARS:
        body = "\n\n".join(x for x in (head, "\n".join(facts), end) if x)[: MAX_CHARS - len(tail)]
    return body + tail


def _wait(cid, tries=40):
    for _ in range(tries):
        s = _call("GET", cid, fields="status,error_message")
        if s.get("status") == "FINISHED":
            return
        if s.get("status") in ("ERROR", "EXPIRED"):
            raise ApiError(f"Threads 미디어 처리 실패: {s.get('error_message', s.get('status'))}")
        time.sleep(15)
    raise ApiError("Threads 미디어 처리 시간 초과")


def publish(out: Path, image: Path):
    """out 폴더의 검수된 카드 내용으로 Threads 글 1개 + 표지 카드 이미지 1장 게시"""
    me = _call("GET", "me", fields="id,username")
    if me.get("username") != IG_USERNAME:
        raise ApiError(f"Threads 토큰 계정 불일치: {me.get('username')}")
    text = text_of(json.loads((out / "post.json").read_text("utf8")))
    (out / "threads.txt").write_text(text, "utf8")
    with open(image, "rb") as f:
        h = _cloud("upload", files={"file": f})
    try:
        cid = _call("POST", "me/threads", media_type="IMAGE", image_url=h["secure_url"], text=text)["id"]
        _wait(cid)
        mid = _call("POST", "me/threads_publish", creation_id=cid)["id"]
    finally:
        try:
            _cloud("destroy", public_id=h["public_id"])
        except Exception:
            pass
    try:
        url = _call("GET", mid, fields="permalink").get("permalink", "")
    except ApiError:
        url = ""
    return {"threads_id": mid, "threads_url": url}


def cover_of(out: Path):
    """첨부할 표지 이미지: 1080x1350 카드 1장(JPEG)"""
    from .render import to_jpeg
    return to_jpeg([out / "card_1.png"])[0]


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
