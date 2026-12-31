"""Veriyi indirir ve eğitim, ayar, test klasörlerine yerleştirir.

    python -m erken_uyari.hazirla            # tamamı
    python -m erken_uyari.hazirla --ornek    # hızlı deneme için küçük parça

Çıktı:
    veri/yolo/{egitim,ayar,test}/{images,labels}   tek tek fotoğraflar
    veri/diziler/{ayar,test}/<dizi>/               art arda kareler ve dizi.json
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pyarrow.parquet as pq
import requests
from PIL import Image

from .bolme import hpwren_coz, taraf
from .uzakzip import UzakDosya

HF = "https://huggingface.co/datasets/pyronear"
PARQUET = [f"train-0000{i}-of-00003" for i in range(3)] + ["val-00000-of-00001"]
ZIP = f"{HF}/wildfires2025/resolve/main/videos/pyronear2025.zip"
EN_UZUN = 1280
EN_COK_KARE = 120  # saatler süren diziler ölçümü tek başına belirlemesin
_ZAMAN = re.compile(r"(\d{4})[-_](\d\d)[-_](\d\d)T(\d\d)[-_:](\d\d)[-_:](\d\d)")


def zaman(ad: str) -> datetime | None:
    m = _ZAMAN.search(ad)
    return datetime(*map(int, m.groups())) if m else None


def kaydet(ham: bytes, yol: Path) -> None:
    """Büyük görüntüleri küçültür, diğerlerini olduğu gibi yazar."""
    with Image.open(io.BytesIO(ham)) as g:
        if max(g.size) <= EN_UZUN:
            yol.write_bytes(ham)
            return
        g = g.convert("RGB")
        g.thumbnail((EN_UZUN, EN_UZUN), Image.Resampling.LANCZOS)
        g.save(yol, quality=90)


def etiket(metin: str | None) -> list[list[float]]:
    """YOLO satırlarını [x, y, en, boy] listesine çevirir."""
    return [[float(s) for s in satir.split()[1:5]] for satir in (metin or "").splitlines() if satir.strip()]


def yolo_yaz(kok: Path, bolum: str, ad: str, ham: bytes, kutular: list[list[float]]) -> None:
    for alt in ("images", "labels"):
        (kok / bolum / alt).mkdir(parents=True, exist_ok=True)
    satirlar = "\n".join("0 " + " ".join(f"{s:.6f}" for s in k) for k in kutular)
    (kok / bolum / "labels" / f"{ad}.txt").write_text(satirlar)
    kaydet(ham, kok / bolum / "images" / f"{ad}.jpg")


def indir(url: str, yol: Path) -> None:
    if yol.exists():
        return
    gecici = yol.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as y:
        y.raise_for_status()
        with gecici.open("wb") as f:
            shutil.copyfileobj(y.raw, f, 1 << 20)
        if gecici.stat().st_size != int(y.headers["Content-Length"]):
            raise OSError(f"Eksik indi: {url}")
    gecici.replace(yol)


def fotograflar(kok: Path, ornek: bool) -> None:
    ham = kok / "ham"
    ham.mkdir(parents=True, exist_ok=True)
    adlar = PARQUET[-1:] if ornek else PARQUET
    with ThreadPoolExecutor(4) as havuz:
        list(havuz.map(lambda a: indir(f"{HF}/pyro-sdis/resolve/main/data/{a}.parquet", ham / f"{a}.parquet"), adlar))
    for a in adlar:
        with pq.ParquetFile(ham / f"{a}.parquet") as dosya:
            for parca in dosya.iter_batches(batch_size=64):
                for r in parca.to_pylist():
                    yolo_yaz(kok / "yolo", taraf(r["camera"]), Path(r["image_name"]).stem,
                             r["image"]["bytes"], etiket(r["annotations"]))  # fmt: skip
        print(f"{a}: tamam", flush=True)


def dizileri_sec(adlar: list[str]) -> list[dict]:
    """Zip içindeki dizileri bulur ve kulesine göre tarafını belirler.

    HPWREN'de aynı yangını birkaç kule birden görebilir. Test veya ayar dizisiyle
    aynı gün çekilmiş eğitim dizileri bu yüzden atılır.
    """
    kareler: dict[str, list[str]] = defaultdict(list)
    etiketler: dict[str, dict[str, str]] = defaultdict(dict)
    for ad in adlar:
        klasor, _, dosya = ad.rpartition("/")
        if dosya.lower().endswith(".jpg"):
            kareler[klasor].append(ad)
        elif dosya.endswith(".txt") and klasor.endswith("/labels"):
            etiketler[klasor.removesuffix("/labels")][dosya[:-4]] = ad
    diziler = []
    for klasor, dosyalar in sorted(kareler.items()):
        parcalar = klasor.split("/")
        if hp := hpwren_coz(parcalar[-1]):
            gun, kamera, kaynak = *hp, "hpwren"
        elif m := re.search(r"(gupo|ptz_[a-z0-9]+)-?\d*", klasor):
            gun, kamera, kaynak = "", m[0], "sili"
        else:
            continue
        if kaynak == "hpwren" and not etiketler[klasor]:
            continue  # yangın var ama işaretlenmemiş
        ad = re.sub(r"[^\w-]+", "-", "_".join(parcalar[2:] if parcalar[1] == "data" else parcalar[1:]))
        diziler.append({"ad": ad, "gun": gun, "kaynak": kaynak, "taraf": taraf(kamera),
                        "kareler": sorted(dosyalar)[:EN_COK_KARE], "etiketler": etiketler[klasor]})  # fmt: skip
    ayrilan = {d["gun"] for d in diziler if d["gun"] and d["taraf"] != "egitim"}
    test_gunleri = {d["gun"] for d in diziler if d["gun"] and d["taraf"] == "test"}
    return [
        d for d in diziler
        if len(d["kareler"]) >= 4
        and not (d["taraf"] == "egitim" and d["gun"] in ayrilan)
        and not (d["taraf"] == "ayar" and d["gun"] in test_gunleri)
    ]  # fmt: skip


def dizi_yaz(z: zipfile.ZipFile, d: dict, kok: Path) -> None:
    kutular = [etiket(z.read(d["etiketler"][Path(k).stem]).decode()) if Path(k).stem in d["etiketler"] else []
               for k in d["kareler"]]  # fmt: skip
    ilk = next((i for i, k in enumerate(kutular) if k), None)
    if d["taraf"] == "egitim":
        for i in range(0, len(kutular), 4):
            if not kutular[i] and ilk is not None and i > ilk:
                continue  # duman başladıktan sonraki etiketsiz kare belirsizdir
            yolo_yaz(kok / "yolo", "egitim", f"{d['ad']}_{i:03d}", z.read(d["kareler"][i]), kutular[i])
        return
    hedef = kok / "diziler" / d["taraf"] / d["ad"]
    hedef.mkdir(parents=True, exist_ok=True)
    kayit = []
    for i, k in enumerate(d["kareler"]):
        kaydet(z.read(k), hedef / f"{i:03d}.jpg")
        t = zaman(Path(k).name)
        kayit.append({"dosya": f"{i:03d}.jpg", "zaman": t and t.isoformat(), "kutular": kutular[i]})
    bilgi = {"kaynak": d["kaynak"], "ilk_duman": ilk, "kareler": kayit}
    (hedef / "dizi.json").write_text(json.dumps(bilgi, ensure_ascii=False), encoding="utf-8")


def diziler(kok: Path, ornek: bool, isci: int = 6) -> None:
    def ac() -> zipfile.ZipFile:
        return zipfile.ZipFile(io.BufferedReader(UzakDosya(ZIP), 4 << 20))

    print("Dizi listesi okunuyor", flush=True)
    with ac() as z:
        bilgi = {i.filename: i.header_offset for i in z.infolist()}
    isler = dizileri_sec(list(bilgi))
    if ornek:
        secim = defaultdict(list)
        for d in isler:
            if len(d["kareler"]) <= 81:
                secim[d["taraf"], d["kaynak"], bool(d["etiketler"]) and "_fp" not in d["ad"]].append(d)
        isler = [d for grup in secim.values() for d in grup[:1]]
    isaret = kok / "biten"
    isaret.mkdir(parents=True, exist_ok=True)
    isler = [d for d in isler if not (isaret / d["ad"]).exists()]
    isler.sort(key=lambda d: bilgi[d["kareler"][0]])
    print(f"{len(isler)} dizi indirilecek", flush=True)
    sayac = iter(range(1, len(isler) + 1))

    def calis(pay: list[dict]) -> None:
        with ac() as z:
            for d in pay:
                dizi_yaz(z, d, kok)
                (isaret / d["ad"]).touch()
                n = next(sayac)
                if n % 25 == 0 or n == len(isler):
                    print(f"{n}/{len(isler)} dizi", flush=True)

    boy = max(1, -(-len(isler) // isci))
    with ThreadPoolExecutor(isci) as havuz:
        list(havuz.map(calis, [isler[i : i + boy] for i in range(0, len(isler), boy)]))


def ana() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--veri", type=Path, default=Path("veri"))
    p.add_argument("--ornek", action="store_true", help="küçük bir parça indir")
    a = p.parse_args()
    fotograflar(a.veri, a.ornek)
    diziler(a.veri, a.ornek)
    yolo = (a.veri / "yolo").resolve()
    (yolo / "veri.yaml").write_text(
        f"path: {yolo.as_posix()}\ntrain: egitim/images\nval: ayar/images\ntest: test/images\nnames:\n  0: duman\n",
        encoding="utf-8",
    )
    for b in ("egitim", "ayar", "test"):
        n = len(list((yolo / b / "images").glob("*.jpg")))
        s = len(list((a.veri / "diziler" / b).glob("*/dizi.json")))
        print(f"{b}: {n} fotoğraf, {s} dizi")


if __name__ == "__main__":
    ana()
