import pytest

from erken_uyari.bolme import hpwren_coz, kule, taraf
from erken_uyari.hazirla import dizileri_sec, etiket, zaman


@pytest.mark.parametrize(("kamera", "beklenen"), [
    ("brison-200", "brison"), ("nemours-02-145", "nemours"), ("serre-de-barre-160", "serre-de-barre"),
    ("bh-w-mobo-c", "bh"), ("smer-tcs9-mobo-c", "smer"), ("ptz_peumo5-01", "peumo5"), ("gupo-0347", "gupo"),
    ("lp-n-iqeye", "lp"), ("moret-sur-loing-01-90", "moret-sur-loing"),
])  # fmt: skip
def test_kule(kamera, beklenen):
    assert kule(kamera) == beklenen


def test_bir_kulenin_butun_acilari_ayni_tarafta():
    assert {taraf(f"cabanelle-{a}") for a in (46, 125, 327)} == {"test"}


@pytest.mark.parametrize(("klasor", "beklenen"), [
    ("20190610_FIRE_bh-w-mobo-c", ("20190610", "bh-w-mobo-c")),
    ("20180504_FIRE_smer-tcs10-mobo-c", ("20180504", "smer-tcs10-mobo-c")),
    ("20190814_FIRE-pi-s-mobo-c", ("20190814", "pi-s-mobo-c")),
    ("20160718_FIRE_mg-s-iqeye", ("20160718", "mg-s-iqeye")),
    ("20201207_La_bh-s-mobo-c", ("20201207", "bh-s-mobo-c")),
    ("cabanelle-46", None),
])  # fmt: skip
def test_hpwren(klasor, beklenen):
    assert hpwren_coz(klasor) == beklenen


def dizi(klasor, n=4, etiketli=True):
    kok = f"p/data/train/{klasor}"
    kareler = [f"{kok}/k_2020_01_01T00_0{i}_00.jpg" for i in range(n)]
    return kareler + [f"{kok}/labels/k_2020_01_01T00_03_00.txt"] * etiketli


def test_ayni_gunun_yangini_egitimden_atilir():
    adlar = dizi("20200101_FIRE_bh-w-mobo-c") + dizi("20200101_FIRE_om-e-mobo-c") + dizi("20200202_FIRE_om-e-mobo-c")
    assert [(d["ad"][:14], d["taraf"]) for d in dizileri_sec(adlar)] == [
        ("train_20200101", "test"), ("train_20200202", "egitim")]  # fmt: skip


def test_kisa_dizi_atilir():
    assert dizileri_sec(dizi("20200101_FIRE_om-e-mobo-c", 3)) == []


def test_isaretlenmemis_yangin_atilir():
    assert dizileri_sec(dizi("20200101_FIRE_om-e-mobo-c", etiketli=False)) == []


def test_etiket_ve_zaman():
    assert etiket("0 0.5 0.4 0.1 0.2\n") == [[0.5, 0.4, 0.1, 0.2]]
    assert etiket(None) == []
    assert zaman("a_2025-01-24T11:41:57.jpg") == zaman("b_2025_01_24T11_41_57.jpg")
