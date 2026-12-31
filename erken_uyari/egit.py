"""Duman bulan YOLO modelini eğitir.

python -m erken_uyari.egit                  # 8 GB ekran kartı için ayarlı
python -m erken_uyari.egit --devam          # yarıda kalan eğitimi sürdürür
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def ana() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--veri", type=Path, default=Path("veri/yolo/veri.yaml"))
    p.add_argument("--model", default="yolo26s.pt")
    p.add_argument("--tur", type=int, default=40)
    p.add_argument("--boyut", type=int, default=1024, help="duman küçük olduğu için yüksek tutulur")
    p.add_argument("--yigin", type=int, default=8)
    p.add_argument("--isci", type=int, default=2, help="veri okuyan işlem; 16 GB RAM için 2")
    p.add_argument("--aygit", default=None, help="0 = ilk ekran kartı, cpu = işlemci")
    p.add_argument("--devam", action="store_true")
    a = p.parse_args()

    from ultralytics import YOLO

    cikti = Path("calisma").resolve()
    son = cikti / "egitim" / "weights" / "last.pt"
    if a.devam:
        YOLO(son).train(resume=True)
    else:
        YOLO(a.model).train(
            data=str(a.veri), epochs=a.tur, imgsz=a.boyut, batch=a.yigin, workers=a.isci, device=a.aygit,
            project=str(cikti), name="egitim", exist_ok=True, patience=10, close_mosaic=8,
            scale=0.3, degrees=2.0, hsv_h=0.01, hsv_s=0.4, hsv_v=0.4, seed=0,
        )  # fmt: skip
    Path("model").mkdir(exist_ok=True)
    shutil.copy(cikti / "egitim" / "weights" / "best.pt", "model/duman.pt")
    print("Model kaydedildi: model/duman.pt")


if __name__ == "__main__":
    ana()
