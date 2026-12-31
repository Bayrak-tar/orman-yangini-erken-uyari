import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from erken_uyari.alarm import Kural
from erken_uyari.olay import sonuc_cikar
from erken_uyari.sunucu import uygulama


def resim(parlaklik=100):
    return cv2.imencode(".jpg", np.full((90, 160, 3), parlaklik, np.uint8))[1].tobytes()


def sahte_bulucu(yollar):
    """Dosya adındaki kare numarası 2 ve sonrası için büyüyen bir duman döndürür."""
    for y in yollar:
        i = int(y.replace("\\", "/").rsplit("/", 1)[1][:-4])
        yield [((0.5, 0.5, 0.02 * i, 0.03 * i), 0.8)] if i >= 2 else []


@pytest.fixture
def istemci(tmp_path):
    return TestClient(uygulama(tmp_path / "yok.pt", tmp_path / "o", tmp_path / "ornekler", sahte_bulucu))


def bekle(istemci, no):
    for _ in range(50):
        d = istemci.get(f"/api/olaylar/{no}").json()
        if d["durum"] != "inceleniyor":
            return d
        time.sleep(0.05)
    raise AssertionError("bitmedi")


def yukle(istemci, adlar):
    return istemci.post("/api/olaylar", files=[("dosyalar", (a, resim(), "image/jpeg")) for a in adlar])


def test_fotograf_dizisi(istemci):
    no = yukle(istemci, [f"k{i}.jpg" for i in range(12)]).json()["no"]
    d = bekle(istemci, no)
    durumlar = [k["durum"] for k in d["sonuc"]["kareler"]]
    assert durumlar == ["temiz"] * 2 + ["supheli"] * 2 + ["alarm"] * 8
    assert (d["sonuc"]["ilk_gorulme"], d["sonuc"]["alarm_karesi"]) == (2, 4)
    assert istemci.get(f"/api/olaylar/{no}/0.jpg").headers["content-type"] == "image/jpeg"
    assert istemci.get(f"/api/olaylar/{no}/99.jpg").status_code == 404
    assert istemci.post(f"/api/olaylar/{no}/cevap", json={"cevap": "duman"}).json() == {"tamam": True}


def test_saatli_dosyalar_zamana_gore_siralanir(istemci):
    adlar = ["b_2024-01-01T10-00-00.jpg", "a_2024-01-01T10-01-00.jpg"]
    d = bekle(istemci, yukle(istemci, adlar[::-1]).json()["no"])
    assert [k["ad"] for k in d["sonuc"]["kareler"]] == ["10:00:00", "10:01:00"]


def test_video(istemci, tmp_path):
    yol = tmp_path / "v.mp4"
    v = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 90))
    for i in range(100):
        v.write(np.full((90, 160, 3), i, np.uint8))
    v.release()
    no = istemci.post("/api/olaylar", files={"dosyalar": ("v.mp4", yol.read_bytes())}).json()["no"]
    kareler = bekle(istemci, no)["sonuc"]["kareler"]
    assert len(kareler) == 40
    assert (kareler[0]["ad"], kareler[-1]["ad"]) == ("00:00", "00:09")


@pytest.mark.parametrize("dosya", [("x.txt", b"a"), ("x.jpg", b"bozuk"), ("x.mp4", b"bozuk")])
def test_bozuk_dosya_anlasilir_hata_verir(istemci, dosya):
    y = istemci.post("/api/olaylar", files={"dosyalar": dosya})
    assert y.status_code == 400
    assert y.json()["detail"]


def test_model_yoksa_soyler(tmp_path):
    istemci = TestClient(uygulama(tmp_path / "yok.pt", tmp_path / "o", tmp_path / "x"))
    d = bekle(istemci, yukle(istemci, ["a.jpg", "b.jpg"]).json()["no"])
    assert d["durum"] == "hata"
    assert "Model dosyası bulunamadı" in d["hata"]


def test_dumansiz_dizi():
    s = sonuc_cikar(["1", "2"], [[], []], Kural())
    assert s["alarm_karesi"] is None
    assert s["ilk_gorulme"] is None
