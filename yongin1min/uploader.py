"""메타 공식 Instagram API(Unified Login, graph.facebook.com)로만 게시합니다. 비밀번호 로그인·비공식 API는 쓰지 않습니다.
공식 API는 이미지를 공개 URL로 받아가므로 Cloudinary에 잠시 올리고 게시 후 지웁니다."""
import hashlib
import time
from datetime import datetime, timedelta

import requests

import gate

from .config import DATA, IG_USERNAME, env

API = "https://graph.facebook.com/v27.0"   # Instagram API with Unified Login
PAUSE_FILE = DATA / "PAUSED.txt"
MAX_PER_DAY, MIN_GAP_HOURS = 3, 1   # 12/28: 19시 글이 늦게 나가면 3시간 간격에 22시 글이 막혀서 2시간으로


class NotReady(RuntimeError):
    """설정 부족 또는 게시 간격 제한"""


class Pace(NotReady):
    """하루 한도·간격 대기 (정상 상황)"""


class ApiError(RuntimeError):
    pass


def _call(method, path, token, **params):
    try:
        kw = {"params": params} if method == "GET" else {"data": params}
        r = requests.request(method, f"{API}/{path}", headers={"Authorization": f"Bearer {token}"}, timeout=60, **kw)
        js = r.json()
    except (requests.RequestException, ValueError) as e:
        raise ApiError(f"통신 오류: {type(e).__name__}") from None
    if "error" in js or not r.ok:
        e = js.get("error", {})
        code = e.get("code")
        msg = f"{code}/{e.get('error_subcode')} {e.get('message', '')[:200]}"
        # 토큰·권한·정책·한도 문제는 반복하면 위험하므로 사람이 확인할 때까지 멈춥니다
        if code in (4, 9, 10, 17, 25, 32, 102, 190, 200, 368, 613):
            PAUSE_FILE.write_text(f"{datetime.now():%Y-%m-%d %H:%M} {msg}\n원인을 확인한 뒤 이 파일을 지우면 재개됩니다.", "utf8")
        raise ApiError(msg)
    return js


def _token():
    t = env("IG_ACCESS_TOKEN")
    if not t:
        raise NotReady("IG_ACCESS_TOKEN이 없습니다. README의 공식 API 연결 순서를 참고하세요.")
    return t


def check_pace(history, force=False):
    if PAUSE_FILE.exists():
        raise NotReady(f"일시 정지 상태: {PAUSE_FILE.read_text('utf8')}")
    if force:
        return
    now = datetime.now()
    times = [datetime.fromisoformat(r["at"]) for r in history.rows if r["status"] == "uploading" and not r.get("forced")]
    posted, tries = gate.today(history.rows, now)
    if posted >= MAX_PER_DAY or tries >= gate.MAX_TRIES:
        raise Pace(f"오늘 게시 한도({MAX_PER_DAY}건)에 도달했습니다")
    if times and now - max(times) < timedelta(hours=MIN_GAP_HOURS):
        raise Pace(f"이전 게시 후 {MIN_GAP_HOURS}시간이 지나지 않았습니다")


def connect():
    for k in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET", "IG_USER_ID"):
        if not env(k):
            raise NotReady(f"{k}가 없습니다. README의 공식 API 연결 순서를 참고하세요.")
    token = _token()
    uid = env("IG_USER_ID")
    me = _call("GET", uid, token, fields="username")
    if me.get("username") != IG_USERNAME:
        raise NotReady(f"토큰 계정 불일치: {me.get('username')}")
    return token, uid


def _cloud(action, files=None, kind="image", **params):
    params["timestamp"] = int(time.time())
    base = "&".join(f"{k}={params[k]}" for k in sorted(params))
    params["signature"] = hashlib.sha1((base + env("CLOUDINARY_API_SECRET")).encode()).hexdigest()
    params["api_key"] = env("CLOUDINARY_API_KEY")
    r = requests.post(f"https://api.cloudinary.com/v1_1/{env('CLOUDINARY_CLOUD_NAME')}/{kind}/{action}",
                      data=params, files=files, timeout=180)
    if not r.ok:
        raise ApiError(f"이미지 호스팅 오류 HTTP {r.status_code}")
    return r.json()


def _wait(token, cid, tries=20):
    for _ in range(tries):
        s = _call("GET", cid, token, fields="status_code")["status_code"]
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise ApiError(f"미디어 처리 실패: {s}")
        time.sleep(15)
    raise ApiError("미디어 처리 시간 초과")


def upload(conn, jpgs, caption):
    token, uid = conn
    hosted = []
    try:
        for j in jpgs:
            with open(j, "rb") as f:
                hosted.append(_cloud("upload", files={"file": f}))
        kids = [_call("POST", f"{uid}/media", token, image_url=h["secure_url"], is_carousel_item="true")["id"] for h in hosted]
        for k in kids:
            _wait(token, k)
        parent = _call("POST", f"{uid}/media", token, media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
        _wait(token, parent)
        mid = _call("POST", f"{uid}/media_publish", token, creation_id=parent)["id"]
    finally:
        for h in hosted:
            try:
                _cloud("destroy", public_id=h["public_id"])
            except Exception:
                pass
    return _result(token, mid)


def _result(token, mid):
    try:
        url = _call("GET", mid, token, fields="permalink").get("permalink", "")
    except ApiError:   # 게시 자체는 성공
        url = ""
    return {"media_id": mid, "post_url": url}


def upload_reel(conn, mp4, cover, caption):
    """릴스: 영상과 표지를 잠시 호스팅 → REELS 컨테이너 → 처리 대기 → 게시 (피드에도 노출)"""
    token, uid = conn
    hosted = []
    try:
        with open(mp4, "rb") as f:
            hosted.append(("video", _cloud("upload", files={"file": f}, kind="video")))
        with open(cover, "rb") as f:
            hosted.append(("image", _cloud("upload", files={"file": f})))
        cid = _call("POST", f"{uid}/media", token, media_type="REELS", video_url=hosted[0][1]["secure_url"],
                    cover_url=hosted[1][1]["secure_url"], caption=caption, share_to_feed="true")["id"]
        _wait(token, cid, tries=40)   # 영상은 처리에 몇 분 걸림
        mid = _call("POST", f"{uid}/media_publish", token, creation_id=cid)["id"]
    finally:
        for kind, h in hosted:
            try:
                _cloud("destroy", kind=kind, public_id=h["public_id"])
            except Exception:
                pass
    return _result(token, mid)
