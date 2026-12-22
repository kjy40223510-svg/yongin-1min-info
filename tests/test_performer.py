from types import SimpleNamespace as N
from unittest.mock import patch

from yongin1min import performer as p
from yongin1min.select import rank

PAGES = [{"title": "거미", "extract": "거미는 거미목에 속하는 절지동물의 총칭이다."},
         {"title": "거미 (가수)", "extract": "거미(본명: 박지연, 1981년 ~ )는 대한민국의 가수이다.", "pageimage": "g.jpg"}]


def info(lic, w=651):
    return [{"imageinfo": [{"width": w, "height": 822, "thumburl": "u",
                            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": "<b>합창단</b>"}}}]}]


def look(title, lic="CC BY 3.0", pages=PAGES):
    p.lookup.cache_clear()
    with patch.object(p, "_api", lambda host, **k: (pages if "links" not in k.get("prop", "") else []) if host.startswith("ko.") else info(lic)):
        return p.lookup(title)


def test_performer():
    got = look("[공연·전시] 거미 전국투어 콘서트 GUMMY Tour 2026-27")
    assert (got["name"], got["role"], got["photo"]["by"]) == ("거미", "가수", "합창단")
    assert look("[공연·전시] 거미 콘서트", "CC BY-SA 4.0")["photo"] is None      # 동일조건 라이선스는 사진 안 씀
    assert look("[공연·전시] 거미 콘서트", pages=PAGES[:1]) is None             # 곤충 문서뿐이면 아무것도 안 함
    assert look("[공연·전시] 키즈클래식 연말 특별 공연") is None


def test_single_complex_below_district():
    from datetime import date
    mk = lambda uid, t: __import__("yongin1min.models", fromlist=["Notice"]).Notice(uid, t, "", date.today(), "s", "apt", theme="estate")
    out = rank([mk("apt:jump:1", "[실거래 단지] 가나아파트 84㎡"), mk("apt:trade:1", "[실거래] 처인구 11월 전세 177건")], N(rows=[], seen=lambda n: False))
    assert [n.uid for n in out] == ["apt:trade:1", "apt:jump:1"]


def test_backdrop_never_empty(tmp_path):
    from yongin1min import render
    files = {x["file"] for x in __import__("json").loads(render.POOL.read_text("utf8"))}
    with patch.object(render, "_recent_photos", lambda n=12: files):   # 전부 최근에 쓴 사진이어도 3장
        assert len(render._cc0(N(topic="money"), N(uid="u", adapter="money", title="t"), 3)) == 3


def test_pick_gemini():
    from yongin1min.copywriter import pick_gemini
    assert pick_gemini(["gemini-2.5-flash-lite", "gemini-3-flash", "gemini-3-flash-preview-tts", "gemini-2.5-flash", "gemini-3-pro"]) == "gemini-3-flash"


def test_events_without_money_dropped():
    from datetime import date
    from yongin1min.models import Notice
    mk = lambda uid, t: Notice(uid, t, "", date.today(), "s", "news")
    out = rank([mk("yongin:1", "용인특례시, 내달 2일 ‘2027년 독서마라톤 대회’ 시작"), mk("yongin:2", "용인시 마을버스 요금 조정 안내"),
                mk("yongin:3", "청년 강연 참가자 모집, 참가비 무료")], N(rows=[], seen=lambda n: False))
    assert [n.uid for n in out][:1] == ["yongin:2"] and "yongin:1" not in [n.uid for n in out]


def test_star_concert_first():
    from datetime import date
    from yongin1min.models import Notice
    star = Notice("culture:1", "[공연·전시] 거미 전국투어 콘서트", "", date.today(), "s", "culture")
    money = Notice("yongin:2", "용인시 마을버스 요금 조정 안내", "", date.today(), "s", "news")
    with patch.object(p, "_api", lambda host, **k: PAGES if host.startswith("ko.") else info("CC BY 3.0")):
        p.lookup.cache_clear()
        out = rank([money, star], N(rows=[], seen=lambda n: False))
    p.lookup.cache_clear()
    assert out[0].uid == "culture:1" and out[0].performer == "가수 거미"


def test_star_reminder_once():
    from datetime import date, timedelta
    from yongin1min.models import Notice
    from yongin1min.select import remind
    n = Notice("culture:9", "[공연·전시] 거미 콘서트", "", date.today(), "s", "culture")
    n.start = date.today() + timedelta(3)
    old = [{"uid": "culture:9", "status": "posted", "at": "2026-01-01T12:00:00"}]
    with patch.object(p, "find", lambda n: {"name": "거미"}):
        assert remind(n, N(rows=old))
        assert not remind(n, N(rows=old * 2))                     # 두 번째 알림은 없음
        n.start = date.today() + timedelta(20)
        assert not remind(n, N(rows=old))                         # 공연이 아직 멀면 없음
