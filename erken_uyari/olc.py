"""Modeli hiç görmediği kameralarda ölçer.

    python -m erken_uyari.olc

1. Fotoğraf başarısı: test kulelerinin fotoğraflarında mAP, kesinlik, yakalama.
2. Alarm başarısı: art arda karelerde yangınların kaçı yakalandı, kaçıncı karede
   alarm geldi ve dumansız dizilerin kaçında yanlış alarm verildi.

Alarm kuralı yalnızca ayar dizilerinde seçilir, test dizilerine bir kez bakılır.
"""

from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from statistics import median

from .alarm import Kural, ilk_alarmlar
from .tespit import MODEL, Bulucu

EN_COK_YANLIS = 0.10  # ayar dizilerinde kabul edilen en yüksek yanlış alarm oranı


def dizi_tespitleri(bulucu: Bulucu, kok: Path, onbellek: Path) -> list[dict]:
    """Dizilerdeki bütün tespitleri çıkarır; ikinci çalıştırmada diskten okur."""
    onbellek.mkdir(parents=True, exist_ok=True)
    sonuc = []
    for yol in sorted(kok.glob("*/dizi.json")):
        d = json.loads(yol.read_text(encoding="utf-8"))
        kayit = onbellek / f"{yol.parent.name}.json"
        if not kayit.exists():
            kareler = [yol.parent / k["dosya"] for k in d["kareler"]]
            kayit.write_text(json.dumps(list(bulucu([str(k) for k in kareler]))))
        d["ad"], d["tespitler"] = yol.parent.name, json.loads(kayit.read_text())
        sonuc.append(d)
    return sonuc


def dizi_sonucu(d: dict, kural: Kural) -> dict:
    """Bir dizide yanlış alarm oldu mu, yangın yakalandı mı, kaç kare sonra?"""
    alarmlar, ilk = ilk_alarmlar(d["tespitler"], kural), d["ilk_duman"]
    temiz = len(d["kareler"]) if ilk is None else ilk
    sonra = [a for a in alarmlar if ilk is not None and a >= ilk]
    gecikme = dakika = None
    if sonra:
        gecikme = sonra[0] - ilk
        bas, son = d["kareler"][ilk]["zaman"], d["kareler"][sonra[0]]["zaman"]
        if bas and son:
            dakika = (datetime.fromisoformat(son) - datetime.fromisoformat(bas)).total_seconds() / 60
    return {"temiz_kare": temiz, "yanlis": any(a < temiz for a in alarmlar), "yangin": ilk is not None,
            "yakalandi": bool(sonra), "gecikme": gecikme, "dakika": dakika}  # fmt: skip


def ozet(diziler: list[dict], kural: Kural) -> dict:
    s = [dizi_sonucu(d, kural) for d in diziler]
    temiz = [x for x in s if x["temiz_kare"] >= 4]
    yangin = [x for x in s if x["yangin"]]
    yakalanan = [x for x in yangin if x["yakalandi"]]
    dakikalar = [x["dakika"] for x in yakalanan if x["dakika"] is not None]
    return {
        "yangin_dizisi": len(yangin),
        "yakalama": len(yakalanan) / len(yangin) if yangin else None,
        "dumansiz_bolum": len(temiz),
        "yanlis_alarm": sum(x["yanlis"] for x in temiz) / len(temiz) if temiz else None,
        "ortanca_gecikme_kare": median(x["gecikme"] for x in yakalanan) if yakalanan else None,
        "ortanca_gecikme_dakika": round(median(dakikalar), 1) if dakikalar else None,
    }


def kural_sec(diziler: list[dict], tek_kare: bool = False) -> Kural:
    """Yanlış alarm sınırını aşmadan en çok yangını, sonra en erken yakalayan kural."""
    guvenler = [i / 100 for i in range(10, 90, 5)]
    if tek_kare:
        adaylar = [Kural(g, 1, 1, 1.0) for g in guvenler]
    else:
        adaylar = [Kural(g, n, p, b) for g, n, p, b in
                   itertools.product(guvenler, (2, 3, 4), (3, 5, 8), (1.0, 1.25, 1.5, 2.0)) if n <= p]  # fmt: skip

    def puan(k: Kural) -> tuple:
        o = ozet(diziler, k)
        yanlis, gecikme = o["yanlis_alarm"] or 0, o["ortanca_gecikme_kare"]
        if yanlis > EN_COK_YANLIS:
            return (0, -yanlis, 0)
        return (1, o["yakalama"] or 0, -(gecikme if gecikme is not None else 1e9))

    return max(adaylar, key=puan)


def ana() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--veri", type=Path, default=Path("veri"))
    p.add_argument("--model", type=Path, default=MODEL)
    p.add_argument("--onbellek", type=Path, default=Path("calisma/tespitler"))
    p.add_argument("--boyut", type=int, default=1024)
    a = p.parse_args()

    bulucu = Bulucu(a.model, a.boyut)
    m = bulucu.model.val(data=str(a.veri / "yolo" / "veri.yaml"), split="test", imgsz=a.boyut, batch=8,
                         project=str(Path("calisma").resolve()), name="test", exist_ok=True, verbose=False)  # fmt: skip
    foto = {"mAP50": m.box.map50, "mAP50-95": m.box.map, "kesinlik": m.box.mp, "yakalama": m.box.mr}

    onbellek = a.onbellek / str(a.model.stat().st_mtime_ns)
    ayar = dizi_tespitleri(bulucu, a.veri / "diziler" / "ayar", onbellek / "ayar")
    test = dizi_tespitleri(bulucu, a.veri / "diziler" / "test", onbellek / "test")
    secilen, tek = kural_sec(ayar), kural_sec(ayar, tek_kare=True)
    kaynaklar = sorted({d["kaynak"] for d in test})
    sonuc = {
        "fotograf": {k: round(float(v), 4) for k, v in foto.items()},
        "kural": asdict(secilen),
        "tek_kare_kurali": asdict(tek),
        "ayar": {"ardisik": ozet(ayar, secilen), "tek_kare": ozet(ayar, tek)},
        "test": {"ardisik": ozet(test, secilen), "tek_kare": ozet(test, tek)},
        "test_kaynak": {
            k: {ad: ozet([d for d in test if d["kaynak"] == k], kural)
                for ad, kural in (("ardisik", secilen), ("tek_kare", tek))} for k in kaynaklar
        },
    }  # fmt: skip
    metin = json.dumps(sonuc, ensure_ascii=False, indent=2)
    a.model.with_name("sonuc.json").write_text(metin, encoding="utf-8")
    a.model.with_name("kural.json").write_text(json.dumps(asdict(secilen), indent=2), encoding="utf-8")
    print(metin)


if __name__ == "__main__":
    ana()
