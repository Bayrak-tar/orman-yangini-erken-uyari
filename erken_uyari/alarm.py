"""Art arda gelen karelerdeki tespitlerden alarm kararı verir.

Tek karede görülen duman yalnızca şüphelidir. Aynı yerde yeniden görülürse ve
yeterince büyürse alarma dönüşür.
"""

from __future__ import annotations

from dataclasses import dataclass, field

Kutu = tuple[float, float, float, float]  # x, y, en, boy (0-1 arası, merkez)


@dataclass(frozen=True)
class Kural:
    guven: float = 0.25  # bu değerin altındaki tespitler yok sayılır
    gerekli: int = 3  # alarm için gereken görülme sayısı
    pencere: int = 5  # görülmelerin sayıldığı son kare sayısı
    buyume: float = 1.0  # en büyük alan / ilk alan; 1.0 büyüme şartını kapatır


@dataclass
class Iz:
    """Aynı yerdeki tespitlerin kare kare kaydı."""

    kutular: dict[int, Kutu] = field(default_factory=dict)
    guvenler: dict[int, float] = field(default_factory=dict)
    alarm: int | None = None

    @property
    def ilk(self) -> int:
        return min(self.kutular)

    @property
    def son(self) -> int:
        return max(self.kutular)

    def alan(self, kare: int) -> float:
        _, _, en, boy = self.kutular[kare]
        return en * boy

    def buyume(self) -> float:
        return max(map(self.alan, self.kutular)) / max(self.alan(self.ilk), 1e-9)


def ayni_yer(a: Kutu, b: Kutu) -> bool:
    """Kutular çakışıyor veya aralarında bir kutu boyundan az mesafe var mı?"""
    return all(abs(a[i] - b[i]) <= (a[i + 2] + b[i + 2]) / 2 + max(a[i + 2], b[i + 2]) / 2 for i in (0, 1))


class AlarmTakibi:
    def __init__(self, kural: Kural | None = None):
        self.kural = kural or Kural()
        self.izler: list[Iz] = []
        self.kare = -1

    def ekle(self, tespitler: list[tuple[Kutu, float]]) -> list[Iz]:
        """Yeni karenin tespitlerini işler, bu karede alarm veren izleri döndürür."""
        self.kare += 1
        k = self.kural
        canli = [iz for iz in self.izler if self.kare - iz.son < k.pencere]
        for kutu, guven in sorted(tespitler, key=lambda t: -t[1]):
            if guven < k.guven:
                continue
            adaylar = [iz for iz in canli if iz.son < self.kare and ayni_yer(iz.kutular[iz.son], kutu)]
            if adaylar:
                iz = min(adaylar, key=lambda i: sum(abs(i.kutular[i.son][e] - kutu[e]) for e in (0, 1)))
            else:
                iz = Iz()
                self.izler.append(iz)
            iz.kutular[self.kare] = kutu
            iz.guvenler[self.kare] = guven
        yeni = []
        for iz in self.izler:
            if iz.alarm is None and iz.son == self.kare:
                gorulme = sum(self.kare - i < k.pencere for i in iz.kutular)
                if gorulme >= k.gerekli and iz.buyume() >= k.buyume:
                    iz.alarm = self.kare
                    yeni.append(iz)
        return yeni


def ilk_alarmlar(kareler: list[list[tuple[Kutu, float]]], kural: Kural) -> list[int]:
    """Bir dizide verilen bütün alarmların kare numaraları."""
    takip = AlarmTakibi(kural)
    return [takip.kare for t in kareler for _ in takip.ekle(t)]
