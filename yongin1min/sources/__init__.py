from .agencies import Yicf, Yuc
from .eminwon import Gosi
from .gu import Cheoin, GuHome
from .living import ApplyHomePage, Culture, LH
from .money import Money
from .public_api import Apt, Gov24
from .tour import Tour
from .yongin_city import YonginBoard


def all_sources():
    return [
        YonginBoard("news", 1001, "&q_clCode=1"),
        YonginBoard("press", 1020),
        YonginBoard("health", 1019, default_theme="benefit"),
        YonginBoard("semicon", 1287, default_theme="estate"),
        Gosi(),
        Cheoin(),
        GuHome("giheung", "용인시 기흥구청", "https://www.giheunggu.go.kr/", "utf-8"),
        GuHome("suji", "용인시 수지구청", "https://www.sujigu.go.kr/", "cp949"),
        Yuc(),
        Yicf(),
        ApplyHomePage(),
        LH(),
        Culture(),
        Tour(),
        Money(),
        Apt(),
        Gov24(),
    ]
