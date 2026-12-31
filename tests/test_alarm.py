from erken_uyari.alarm import AlarmTakibi, Kural, ayni_yer, ilk_alarmlar


def t(x=0.5, y=0.5, b=0.05, guven=0.6):
    return ((x, y, b, b), guven)


def test_tek_kare_alarm_vermez():
    assert ilk_alarmlar([[t()], [], [], [], [], []], Kural(gerekli=2)) == []


def test_ayni_yerde_kalan_duman_alarm_verir():
    assert ilk_alarmlar([[], [t()], [t()], [t()], [t()]], Kural(gerekli=3)) == [3]


def test_arada_kacan_kare_diziyi_bozmaz():
    assert ilk_alarmlar([[t()], [], [t()], [t()]], Kural(gerekli=3, pencere=5)) == [3]


def test_pencere_disindaki_gorulme_sayilmaz():
    assert ilk_alarmlar([[t()], [], [], [t()]], Kural(gerekli=2, pencere=3)) == []


def test_yer_degistiren_tespit_alarm_vermez():
    assert ilk_alarmlar([[t(x=0.1)], [t(x=0.5)], [t(x=0.9)]], Kural(gerekli=2)) == []


def test_buyume_sarti():
    sabit = [[t(b=0.05)]] * 5
    buyuyen = [[t(b=0.05)], [t(b=0.06)], [t(b=0.08)], [t(b=0.10)]]
    kural = Kural(gerekli=2, buyume=1.5)
    assert ilk_alarmlar(sabit, kural) == []
    assert ilk_alarmlar(buyuyen, kural) == [2]


def test_dusuk_guven_yok_sayilir():
    assert ilk_alarmlar([[t(guven=0.1)]] * 4, Kural(guven=0.25, gerekli=2)) == []


def test_iki_ayri_duman_iki_alarm():
    takip = AlarmTakibi(Kural(gerekli=2))
    takip.ekle([t(x=0.2), t(x=0.8)])
    assert len(takip.ekle([t(x=0.21), t(x=0.8)])) == 2


def test_ayni_yer():
    assert ayni_yer((0.5, 0.5, 0.1, 0.1), (0.55, 0.5, 0.1, 0.1))
    assert not ayni_yer((0.2, 0.5, 0.05, 0.05), (0.8, 0.5, 0.05, 0.05))
