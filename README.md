# Orman Yangını Erken Uyarı

Orman kamerasından gelen görüntülerde dumanı daha küçükken bulan ve alarm veren yapay zekâ aracı. Bilgisayarınızda çalışır, görüntüler dışarı gönderilmez.

Tek karede görülen duman yalnızca şüphelidir. Aynı yerde yeniden görülür ve büyürse alarm verilir. Sis, bulut ve toz yüzünden çıkan yanlış alarmları azaltmak için art arda kareler birlikte değerlendirilir.

![Duman alarmı ekranı: kamera görüntüsünde işaretlenen duman, yakın plan ve alarm saati](docs/ekran.png)

## Sonuçlar

Model, eğitimde hiç görmediği kameraların görüntüleriyle ölçüldü. 166 yangın dizisinin 124'ünü yakaladı. 192 dumansız bölümün 18'inde yanlış alarm verdi. Yakalanan yangınlarda alarm, dumanın ilk göründüğü kareden ortanca 2 dakika sonra geldi.

Art arda karelere bakmak, tek kareye bakmaya göre yanlış alarmı yaklaşık yarıya indirdi:

| | Art arda kareler | Tek kare |
|---|---|---|
| Yakalanan yangın | 124/166 (%75) | 125/166 (%75) |
| Yanlış alarm | 18/192 (%9) | 33/192 (%17) |
| Ortanca gecikme | 2 dakika | 0,2 dakika |

Sonuç kameralara göre değişiyor:

| Kameralar | Yöntem | Yakalanan yangın | Yanlış alarm |
|---|---|---|---|
| HPWREN (ABD) | Art arda kareler | 60/77 (%78) | 5/76 (%7) |
| HPWREN (ABD) | Tek kare | 52/77 (%68) | 6/76 (%8) |
| Şili | Art arda kareler | 64/89 (%72) | 13/116 (%11) |
| Şili | Tek kare | 73/89 (%82) | 27/116 (%23) |

Test fotoğraflarında mAP50 0,647. Model yolo26s'ten başlayarak 1024 piksel boyutla, RTX 4060 dizüstü ekran kartında 35 tur eğitildi. En iyi sonucu veren 25. tur kullanıldı.

## Sınırlar

- Yaklaşık dört yangından birini kaçırıyor.
- Başarı kameradan kameraya değişiyor. Alarm kuralının seçildiği ayar kameralarında yangınların yalnızca %52'sini yakaladı.
- Art arda karelere bakmak Şili kameralarında yakalamayı %82'den %72'ye düşürüyor.
- Türkiye'den görüntülerle denenmedi.
- Resmî bir uyarı sisteminin yerine geçmez. Yangın görürseniz 112'yi arayın.

## Kurulum

Python 3.11 veya üstü gerekir. Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

NVIDIA ekran kartı için PyTorch'un CUDA sürümünü [pytorch.org](https://pytorch.org/get-started/locally/) adresindeki komutla kurun.

## Kullanım

`baslat.bat` dosyasına çift tıklayın veya şunu yazın:

```powershell
.\.venv\Scripts\python -m erken_uyari.sunucu
```

Açılan sayfaya bir video ya da aynı kameradan art arda çekilmiş en çok 60 fotoğraf yükleyin. Sayfadaki üç hazır örnekle de deneyebilirsiniz. Biri, modelin kaçırdığı bir yangındır.

## Modeli eğitme

```powershell
.\.venv\Scripts\python -m erken_uyari.hazirla   # veriyi indirir ve ayırır
.\.venv\Scripts\python -m erken_uyari.egit      # modeli eğitir
.\.venv\Scripts\python -m erken_uyari.olc       # hiç görmediği kameralarda ölçer
```

## Veri

- [pyro-sdis](https://huggingface.co/datasets/pyronear/pyro-sdis): gözetleme kameralarından 12.378 fotoğraf.
- [wildfires2025](https://huggingface.co/datasets/pyronear/wildfires2025): art arda karelerden oluşan diziler. Buradan [HPWREN](https://www.hpwren.ucsd.edu/FIgLib/) ve Şili kameraları kullanılır.

İki veri de Pyronear tarafından Apache 2.0 lisansıyla yayımlandı. HPWREN görüntülerinin kaynağı https://www.hpwren.ucsd.edu/ adresidir.

Kameralar kuleye göre ayrılır: test edilen kulelerin hiçbir açısı eğitimde yer almaz. Aynı gün çekilmiş HPWREN yangınları da iki tarafa birden konmaz.

## Geliştirme

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff check .
```

## Lisans

[AGPL-3.0](LICENSE). Model, aynı lisansı kullanan Ultralytics YOLO ile eğitildi.
