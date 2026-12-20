from datetime import datetime as D

from main import LOCAL, should_defer as f


def test_defer():
    b = set(LOCAL)
    assert f(b, D(2026, 12, 20, 12, 12)) and f(b, D(2026, 12, 20, 21, 12))
    assert not f(b, D(2026, 12, 20, 13, 12)) and not f(b, D(2026, 12, 20, 22, 16))
    assert not f({"news", "yuc"}, D(2026, 12, 20, 12, 12))
