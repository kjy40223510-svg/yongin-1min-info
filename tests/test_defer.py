from datetime import datetime as D

from main import LOCAL, should_defer as f


def test_defer():
    b = set(LOCAL)
    assert f(b, D(2026, 12, 20, 19, 12)) and f(b, D(2026, 12, 20, 22, 12))
    assert not f(b, D(2026, 12, 20, 20, 12)) and not f(b, D(2026, 12, 20, 22, 46))
    assert not f({"news", "yuc"}, D(2026, 12, 20, 19, 12))


def test_cache_roundtrip(tmp_path, monkeypatch):
    import json
    import main
    monkeypatch.setattr(main, "CACHE", tmp_path / "c.json")
    row = {"uid": "u1", "title": "t", "url": "", "posted": "2026-12-20", "source": "s", "adapter": "suji", "body": "b"}
    main.CACHE.write_text(json.dumps({"at": D.now().isoformat(), "rows": [row]}), "utf8")
    got = main.load_cache({"suji"})
    assert got[0].body == "b" and got[0].posted.year == 2026 and main.load_cache({"news"}) == []


def test_failed_source_not_restamped(monkeypatch):
    import main
    from types import SimpleNamespace

    def boom():
        raise OSError("blocked")
    monkeypatch.setattr(main, "all_sources", lambda: [SimpleNamespace(name="gosi", list=boom)])
    monkeypatch.setattr(main, "load_cache", lambda names: [SimpleNamespace(uid="old", adapter="gosi", body="b")])
    assert len(main.collect()[0]) == 1
    rows, _, failed = main.collect(fallback=False)
    assert rows == [] and failed == {"gosi"}


def test_live_list_gets_cached_body(monkeypatch):
    """목록은 열리고 본문이 막힐 때 PC 캐시 본문을 채움 (01/03)"""
    import main
    from types import SimpleNamespace
    live = SimpleNamespace(uid="u1", adapter="giheung", body="")
    monkeypatch.setattr(main, "all_sources", lambda: [SimpleNamespace(name="giheung", list=lambda: [live])])
    monkeypatch.setattr(main, "load_cache", lambda names: [SimpleNamespace(uid="u1", adapter="giheung", body="본문")] if "giheung" in names else [])
    assert main.collect()[0][0].body == "본문"


def test_gate_evening_slots():
    from datetime import datetime
    import gate
    assert not gate.due([], datetime(2026, 12, 30, 15, 7))   # 낮엔 안 올림 (저녁은 relay.yml)
    assert gate.due([], datetime(2026, 12, 30, 19, 6))
    one = [{"at": "2026-12-30T19:07:00", "status": "posted", "uid": "a"}]
    assert not gate.due(one, datetime(2026, 12, 30, 21, 30)) and gate.due(one, datetime(2026, 12, 30, 22, 6))


def test_weak_candidates_still_post(monkeypatch):
    """01/02 사용자: 점수 미달로 시간대를 비우지 말 것 → 1등 후보를 하한 없이 다시 시도"""
    import main
    from types import SimpleNamespace as N
    from yongin1min import copywriter
    n = N(uid="x:1", title="t", theme="life", score=0)
    calls = []

    def prep(n, src, content, avoid=(), strict=True):
        calls.append(strict)
        if strict:
            raise copywriter.Skip("weak")
        return ("out", [], "cap")
    monkeypatch.setattr(main, "collect", lambda s: ([n], {}, set()))
    monkeypatch.setattr(main, "rank", lambda *a: [n])
    monkeypatch.setattr(main.editor, "choose", lambda r, h: r)
    monkeypatch.setattr(main, "prepare", prep)
    a = N(source=None, dry_run=True, uid=None, force=False, theme=None, list=False, content=None, limit=1)
    assert main.run(a) == 0 and calls == [True, False]
