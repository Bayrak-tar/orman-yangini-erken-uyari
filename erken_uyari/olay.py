"""Yüklenen video veya fotoğraf dizisini inceleyip kare kare sonuç çıkarır."""

from __future__ import annotations

import json
import re
from pathlib import Path

import cv2

from .alarm import AlarmTakibi, Iz, Kural
from .hazirla import zaman

EN_COK_KARE = 60
VIDEO_KARESI = 40
FOTO = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


class GirdiHatasi(ValueError):
    """Kullanıcıya olduğu gibi gösterilecek hata."""


def _sira(ad: str) -> list:
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", ad)]


def _yaz(goruntu, yol: Path) -> None:
    en_uzun = max(goruntu.shape[:2])
    if en_uzun > 1920:
        o = 1920 / en_uzun
        goruntu = cv2.resize(goruntu, None, fx=o, fy=o, interpolation=cv2.INTER_AREA)
    tamam, ham = cv2.imencode(".jpg", goruntu, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not tamam:
        raise GirdiHatasi("Kare kaydedilemedi.")
    yol.write_bytes(ham.tobytes())


def _oku(yol: Path):
    import numpy as np

    return cv2.imdecode(np.frombuffer(yol.read_bytes(), np.uint8), cv2.IMREAD_COLOR)


def videodan(video: Path, hedef: Path) -> list[str]:
    v = cv2.VideoCapture(str(video))
    try:
        toplam, hiz = int(v.get(cv2.CAP_PROP_FRAME_COUNT)), v.get(cv2.CAP_PROP_FPS) or 25
        if not v.isOpened() or toplam < 2:
            raise GirdiHatasi("Video açılamadı. MP4 biçiminde deneyin.")
        n = min(VIDEO_KARESI, toplam)
        secilen = {round(i * (toplam - 1) / (n - 1)) for i in range(n)}
        adlar = []
        for no in range(toplam):
            if not v.grab():
                break
            if no in secilen:
                tamam, kare = v.retrieve()
                if tamam:
                    _yaz(kare, hedef / f"{len(adlar)}.jpg")
                    sn = int(no / hiz)
                    adlar.append(f"{sn // 60:02d}:{sn % 60:02d}")
    finally:
        v.release()
    if not adlar:
        raise GirdiHatasi("Videodan kare okunamadı.")
    return adlar


def fotograflardan(dosyalar: list[tuple[str, Path]], hedef: Path) -> list[str]:
    if len(dosyalar) > EN_COK_KARE:
        raise GirdiHatasi(f"En çok {EN_COK_KARE} fotoğraf yüklenebilir, {len(dosyalar)} tane seçildi.")
    dosyalar = sorted(dosyalar, key=lambda d: _sira(d[0]))
    zamanlar = [zaman(ad) for ad, _ in dosyalar]
    saatli = all(zamanlar) and len(set(zamanlar)) == len(zamanlar)
    if saatli:
        sirali = sorted(range(len(dosyalar)), key=lambda i: zamanlar[i])
        dosyalar, zamanlar = [dosyalar[i] for i in sirali], [zamanlar[i] for i in sirali]
    adlar = []
    for i, (ad, yol) in enumerate(dosyalar):
        g = _oku(yol)
        if g is None:
            raise GirdiHatasi(f"{ad} açılamadı. JPG veya PNG yükleyin.")
        _yaz(g, hedef / f"{i}.jpg")
        adlar.append(zamanlar[i].strftime("%H:%M:%S") if saatli else f"Kare {i + 1}")
    return adlar


def kareleri_cikar(dosyalar: list[tuple[str, Path]], hedef: Path) -> list[str]:
    videolar = [d for d in dosyalar if Path(d[0]).suffix.lower() in VIDEO]
    if videolar and len(dosyalar) > 1:
        raise GirdiHatasi("Tek bir video ya da birden çok fotoğraf yükleyin.")
    if videolar:
        return videodan(videolar[0][1], hedef)
    if any(Path(ad).suffix.lower() not in FOTO for ad, _ in dosyalar):
        raise GirdiHatasi("Bu dosya türü desteklenmiyor. Video, JPG veya PNG yükleyin.")
    return fotograflardan(dosyalar, hedef)


def _ana_iz(izler: list[Iz]) -> Iz | None:
    """Önce ilk alarm veren, alarm yoksa en çok görülen iz."""
    alarmli = [i for i in izler if i.alarm is not None]
    if alarmli:
        return min(alarmli, key=lambda i: i.alarm)
    return max(izler, key=lambda i: (len(i.kutular), max(i.guvenler.values())), default=None)


def sonuc_cikar(adlar: list[str], tespitler: list, kural: Kural) -> dict:
    takip = AlarmTakibi(kural)
    for t in tespitler:
        takip.ekle(t)
    ana = _ana_iz(takip.izler)
    kareler = []
    for i, ad in enumerate(adlar):
        kutular = [
            {"kutu": iz.kutular[i], "guven": round(iz.guvenler[i], 3), "ana": iz is ana}
            for iz in takip.izler if i in iz.kutular
        ]  # fmt: skip
        alarmda = any(iz.alarm is not None and iz.alarm <= i for iz in takip.izler)
        kareler.append({"ad": ad, "durum": "alarm" if alarmda else "supheli" if kutular else "temiz",
                        "kutular": kutular})  # fmt: skip
    return {
        "kareler": kareler,
        "alarm_karesi": ana.alarm if ana else None,
        "ilk_gorulme": ana.ilk if ana else None,
        "alarm_sayisi": sum(iz.alarm is not None for iz in takip.izler),
    }


def kural_oku(yol: Path) -> Kural:
    return Kural(**json.loads(yol.read_text())) if yol.exists() else Kural()
