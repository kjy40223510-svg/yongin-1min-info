from datetime import datetime as D

from main import LOCAL, should_defer as f


def test_defer():
    b = set(LOCAL)
    assert f(b, D(2026, 12, 20, 12, 12)) and f(b, D(2026, 12, 20, 21, 12))
    assert not f(b, D(2026, 12, 20, 13, 12)) and not f(b, D(2026, 12, 20, 22, 16))
    assert not f({"news", "yuc"}, D(2026, 12, 20, 12, 12))


def test_cache_roundtrip(tmp_path, monkeypatch):
    import json
    import main
    monkeypatch.setattr(main, "CACHE", tmp_path / "c.json")
    row = {"uid": "u1", "title": "t", "url": "", "posted": "2026-12-20", "source": "s", "adapter": "suji", "body": "b"}
    main.CACHE.write_text(json.dumps({"at": D.now().isoformat(), "rows": [row]}), "utf8")
    got = main.load_cache({"suji"})
    assert got[0].body == "b" and got[0].posted.year == 2026 and main.load_cache({"news"}) == []
