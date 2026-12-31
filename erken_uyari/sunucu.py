"""Tarayıcıda çalışan uygulama.

python -m erken_uyari.sunucu        # http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import shutil
import threading
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .olay import GirdiHatasi, kareleri_cikar, kural_oku, sonuc_cikar
from .tespit import MODEL, Bulucu

WEB = Path(__file__).parent / "web"
EN_COK_BAYT = 500 * 1024 * 1024


class Cevap(BaseModel):
    cevap: Literal["duman", "yanlis"]


def uygulama(model: Path = MODEL, olaylar: Path = Path("olaylar"), ornekler: Path = Path("ornekler"),
             bulucu=None) -> FastAPI:  # fmt: skip
    app = FastAPI(title="Orman Yangını Erken Uyarı")
    durumlar: dict[str, dict] = {}
    kilit = threading.Lock()

    def bul():
        nonlocal bulucu
        if bulucu is None:
            if not model.exists():
                raise GirdiHatasi(f"Model dosyası bulunamadı: {model.as_posix()}. Önce modeli eğitin.")
            bulucu = Bulucu(model)
        return bulucu

    def incele(no: str, adlar: list[str]) -> None:
        d, klasor = durumlar[no], olaylar / no
        try:
            with kilit:  # ekran kartında aynı anda tek iş
                b, tespitler = bul(), []
                for i in range(0, len(adlar), 4):
                    tespitler += b([str(klasor / f"{j}.jpg") for j in range(i, min(i + 4, len(adlar)))])
                    d["ilerleme"] = len(tespitler) / len(adlar)
            sonuc = sonuc_cikar(adlar, tespitler, kural_oku(model.with_name("kural.json")))
            (klasor / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False), encoding="utf-8")
            d.update(durum="bitti", sonuc=sonuc)
        except GirdiHatasi as e:
            d.update(durum="hata", hata=str(e))
        except Exception as e:
            d.update(durum="hata", hata=f"İnceleme tamamlanamadı: {e}")

    def baslat(ad: str, dosyalar: list[tuple[str, Path]], arka: BackgroundTasks) -> dict:
        no = uuid.uuid4().hex
        klasor = olaylar / no
        klasor.mkdir(parents=True)
        try:
            adlar = kareleri_cikar(dosyalar, klasor)
        except GirdiHatasi as e:
            shutil.rmtree(klasor)
            raise HTTPException(400, str(e)) from e
        durumlar[no] = {"ad": ad, "durum": "inceleniyor", "ilerleme": 0.0, "kare_sayisi": len(adlar)}
        arka.add_task(incele, no, adlar)
        return {"no": no}

    def getir(no: str) -> dict:
        if no not in durumlar:
            raise HTTPException(404, "Kayıt bulunamadı.")
        return durumlar[no]

    @app.get("/api/ornekler")
    def ornek_listesi() -> list[dict]:
        return [{"kod": y.parent.name, **json.loads(y.read_text(encoding="utf-8"))}
                for y in sorted(ornekler.glob("*/bilgi.json"))]  # fmt: skip

    @app.post("/api/ornekler/{kod}")
    def ornek_ac(kod: str, arka: BackgroundTasks) -> dict:
        secilen = next((y.parent for y in ornekler.glob("*/bilgi.json") if y.parent.name == kod), None)
        if secilen is None:
            raise HTTPException(404, "Örnek bulunamadı.")
        ad = json.loads((secilen / "bilgi.json").read_text(encoding="utf-8"))["ad"]
        return baslat(ad, [(p.name, p) for p in secilen.glob("*.jpg")], arka)

    @app.post("/api/olaylar")
    def yukle(dosyalar: list[UploadFile], arka: BackgroundTasks) -> dict:
        with TemporaryDirectory() as gecici:
            kayit, toplam = [], 0
            for i, d in enumerate(dosyalar):
                ad = Path(d.filename or "dosya").name
                yol = Path(gecici) / f"{i}{Path(ad).suffix.lower()}"
                with yol.open("wb") as f:
                    while parca := d.file.read(1 << 20):
                        toplam += len(parca)
                        if toplam > EN_COK_BAYT:
                            raise HTTPException(413, "Dosyalar 500 MB sınırını aşıyor.")
                        f.write(parca)
                kayit.append((ad, yol))
            baslik = kayit[0][0] if len(kayit) == 1 else f"{len(kayit)} fotoğraf"
            return baslat(baslik, kayit, arka)

    @app.get("/api/olaylar/{no}")
    def olay(no: str) -> dict:
        return getir(no)

    @app.get("/api/olaylar/{no}/{kare}.jpg")
    def kare_resmi(no: str, kare: int) -> FileResponse:
        if not 0 <= kare < getir(no)["kare_sayisi"]:
            raise HTTPException(404, "Kare bulunamadı.")
        return FileResponse(olaylar / no / f"{kare}.jpg", media_type="image/jpeg")

    @app.post("/api/olaylar/{no}/cevap")
    def cevapla(no: str, c: Cevap) -> dict:
        getir(no)["cevap"] = c.cevap
        (olaylar / no / "cevap.json").write_text(c.model_dump_json(), encoding="utf-8")
        return {"tamam": True}

    app.mount("/", StaticFiles(directory=WEB, html=True))
    return app


def ana() -> None:
    import uvicorn

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--model", type=Path, default=MODEL)
    a = p.parse_args()
    print(f"Orman Yangını Erken Uyarı: http://127.0.0.1:{a.port}")
    uvicorn.run(uygulama(a.model), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    ana()
