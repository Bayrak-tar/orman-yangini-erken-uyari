from erken_uyari.alarm import Kural
from erken_uyari.olc import dizi_sonucu, kural_sec, ozet

D = [[[0.5, 0.5, 0.1, 0.1], 0.6]]


def dizi(tespitler, ilk):
    kareler = [{"zaman": f"2024-01-01T10:{i:02d}:00"} for i in range(len(tespitler))]
    return {"tespitler": tespitler, "ilk_duman": ilk, "kareler": kareler}


def test_yakalama_ve_gecikme():
    s = dizi_sonucu(dizi([[]] * 5 + [D] * 5, 5), Kural(gerekli=3))
    assert (s["yakalandi"], s["yanlis"], s["gecikme"], s["dakika"]) == (True, False, 2, 2.0)


def test_dumandan_once_alarm_yanlistir():
    s = dizi_sonucu(dizi([D] * 10, 6), Kural(gerekli=2))
    assert s["yanlis"]
    assert not s["yakalandi"]


def test_kural_secimi_yanlis_alarmi_azaltir():
    tek = [[]] * 3 + [D] + [[]] * 4
    diziler = [dizi(tek, None)] * 5 + [dizi([[]] * 4 + [D] * 6, 4)] * 5
    secilen = kural_sec(diziler)
    assert secilen.gerekli >= 2
    assert ozet(diziler, secilen)["yanlis_alarm"] == 0
    assert ozet(diziler, secilen)["yakalama"] == 1
