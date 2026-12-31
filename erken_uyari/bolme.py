"""Kameraları eğitim, ayar ve test olarak ayırır.

Bölme kuleye göredir: bir kulenin bütün açıları aynı tarafta kalır. Böylece test
sonucu, modelin hiç görmediği manzaralardaki başarıyı gösterir.
"""

from __future__ import annotations

import re

AYAR = {"valbonne", "nemours", "videlles", "peumo5", "peumo18", "sm", "sp", "tp"}
TEST = {"ferion", "cabanelle", "haguenau", "bischwiller", "betschdorf", "gupo", "lp", "smer", "bh"}

_HPWREN = re.compile(r"^(\d{8})_(?:.*_)?(?:FIRE-)?([a-z0-9-]+-(?:mobo|iqeye)[a-z-]*)$")


def kule(kamera: str) -> str:
    """Kamera adından kule adını çıkarır: 'nemours-02-145' -> 'nemours'."""
    ad = kamera.lower().removeprefix("ptz_").removeprefix("pyronear_")
    return re.split(r"[-_](?=\d)|-tcs|-[nsew]-", ad)[0]


def taraf(kamera: str) -> str:
    k = kule(kamera)
    return "test" if k in TEST else "ayar" if k in AYAR else "egitim"


def hpwren_coz(klasor: str) -> tuple[str, str] | None:
    """'20190610_FIRE_bh-w-mobo-c' -> ('20190610', 'bh-w-mobo-c')."""
    m = _HPWREN.match(klasor)
    return (m[1], m[2]) if m else None
