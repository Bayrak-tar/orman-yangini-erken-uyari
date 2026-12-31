"""Eğitilmiş modeli çalıştırır."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

from .alarm import Kutu

MODEL = Path("model/duman.pt")
BOYUT = 1024


class Bulucu:
    def __init__(self, yol: Path = MODEL, boyut: int = BOYUT):
        from ultralytics import YOLO

        self.model, self.boyut = YOLO(yol), boyut

    def __call__(self, goruntuler: Iterable, en_az: float = 0.05, yigin: int = 8) -> Iterator[list[tuple[Kutu, float]]]:
        liste = list(goruntuler)
        for i in range(0, len(liste), yigin):
            for s in self.model.predict(liste[i : i + yigin], imgsz=self.boyut, conf=en_az, verbose=False):
                yield [
                    (tuple(k), g) for k, g in zip(s.boxes.xywhn.tolist(), s.boxes.conf.tolist(), strict=True)
                ]  # fmt: skip
