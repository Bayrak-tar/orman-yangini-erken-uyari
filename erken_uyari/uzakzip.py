"""İnternetteki bir zip dosyasının yalnızca istenen parçalarını indirir."""

from __future__ import annotations

import io
import time

import requests


class UzakDosya(io.RawIOBase):
    def __init__(self, url: str):
        self.url, self.oturum, self.konum = url, requests.Session(), 0
        yanit = self._al(0, 0)
        self.boyut = int(yanit.headers["Content-Range"].rsplit("/", 1)[1])

    def _al(self, bas: int, son: int) -> requests.Response:
        for deneme in range(6):
            try:
                yanit = self.oturum.get(self.url, headers={"Range": f"bytes={bas}-{son}"}, timeout=60)
                if yanit.status_code == 206 and len(yanit.content) == son - bas + 1:
                    return yanit
                hata = f"HTTP {yanit.status_code}"
            except requests.RequestException as e:
                hata = str(e)
            time.sleep(2**deneme)
        raise OSError(f"İndirilemedi: {self.url} ({hata})")

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.konum

    def seek(self, fark: int, nereden: int = 0) -> int:
        self.konum = {0: 0, 1: self.konum, 2: self.boyut}[nereden] + fark
        return self.konum

    def readinto(self, tampon) -> int:
        if self.konum >= self.boyut:
            return 0
        veri = self._al(self.konum, min(self.boyut, self.konum + len(tampon)) - 1).content
        tampon[: len(veri)] = veri
        self.konum += len(veri)
        return len(veri)
