"use strict";
const $ = (id) => document.getElementById(id);
const DURUM = { temiz: "Temiz", supheli: "Şüpheli", alarm: "Alarm" };
let olay = null, secili = 0, oynatici = null;

function goster(bolum) {
  for (const b of ["giris", "bekleme", "olay"]) $(b).hidden = b !== bolum;
  $("yeni").hidden = bolum !== "olay";
}

function hataGoster(metin) {
  $("hata").textContent = metin;
  $("hata").hidden = false;
  goster("giris");
}

async function istek(yol, secenek) {
  let y;
  try { y = await fetch(yol, secenek); } catch { throw new Error("Uygulamaya ulaşılamıyor. Açık olduğundan emin ol."); }
  const veri = await y.json().catch(() => ({}));
  if (!y.ok) throw new Error(typeof veri.detail === "string" ? veri.detail : "İşlem tamamlanamadı.");
  return veri;
}

async function incele(yol, secenek) {
  durdur();
  $("hata").hidden = true;
  $("bekleme-yazi").textContent = "Görüntüler hazırlanıyor";
  $("ilerleme").style.width = "0";
  goster("bekleme");
  try {
    const { no } = await istek(yol, { method: "POST", ...secenek });
    let d = await istek(`/api/olaylar/${no}`);
    while (d.durum === "inceleniyor") {
      $("bekleme-yazi").textContent = d.ilerleme ? "Duman aranıyor" : "Model açılıyor";
      $("ilerleme").style.width = `${d.ilerleme * 100}%`;
      await new Promise((r) => setTimeout(r, 400));
      d = await istek(`/api/olaylar/${no}`);
    }
    if (d.durum === "hata") throw new Error(d.hata);
    ac({ no, ad: d.ad, ...d.sonuc });
  } catch (e) { hataGoster(e.message); }
}

const anaKutu = (k) => k.kutular.find((x) => x.ana)?.kutu;
const alan = (k) => { const b = anaKutu(k); return b ? b[2] * b[3] : 0; };
const yaz = (s, h) => s.toLocaleString("tr-TR", { maximumFractionDigits: h });

function ac(veri) {
  olay = veri;
  const enBuyuk = Math.max(...olay.kareler.map(alan), 1e-9);
  $("ad").textContent = olay.ad;
  $("kareler").replaceChildren(...olay.kareler.map((k, i) => {
    const d = document.createElement("button");
    d.className = `kare ${k.durum}`;
    const img = Object.assign(document.createElement("img"), { src: `/api/olaylar/${olay.no}/${i}.jpg`, alt: "", loading: "lazy" });
    const bilgi = Object.assign(document.createElement("span"), { className: "bilgi" });
    bilgi.append(k.ad, Object.assign(document.createElement("b"), { textContent: DURUM[k.durum] }));
    const cubuk = Object.assign(document.createElement("span"), { className: "cubuk" });
    const dolu = document.createElement("i");
    dolu.style.width = `${(alan(k) / enBuyuk) * 100}%`;
    cubuk.append(dolu);
    d.append(img, bilgi, cubuk);
    d.onclick = () => { durdur(); sec(i); };
    return d;
  }));
  cevapla(null);
  $("soru").hidden = $("ayrintilar").hidden = olay.ilk_gorulme === null;
  $("ilk").textContent = olay.ilk_gorulme === null ? "Yok" : olay.kareler[olay.ilk_gorulme].ad;
  $("alarm-ani").textContent = olay.alarm_karesi === null ? "Yok" : olay.kareler[olay.alarm_karesi].ad;
  goster("olay");
  sec(olay.alarm_karesi ?? olay.ilk_gorulme ?? 0);
}

function neden(k) {
  if (k.durum === "alarm") return k.kutular.length ? "Duman aynı yerde art arda görüldü." : "Alarm verildi, duman bu karede seçilemiyor.";
  if (k.durum === "supheli") return "Aynı yerde yeniden görülür ve büyürse alarm verilir.";
  return "Bu karede duman bulunmadı.";
}

function sec(i) {
  secili = i;
  const k = olay.kareler[i], kutu = anaKutu(k), url = `/api/olaylar/${olay.no}/${i}.jpg`;
  $("buyuk").src = url;
  $("buyuk").alt = `${k.ad}: ${DURUM[k.durum]}`;
  $("sahne").querySelectorAll(".kutu").forEach((e) => e.remove());
  for (const { kutu: [x, y, en, boy], ana } of k.kutular) {
    const e = Object.assign(document.createElement("div"), { className: ana ? "kutu" : "kutu yan" });
    Object.assign(e.style, { left: `${(x - en / 2) * 100}%`, top: `${(y - boy / 2) * 100}%`, width: `${en * 100}%`, height: `${boy * 100}%` });
    $("sahne").append(e);
  }
  $("kare-ad").textContent = k.ad;
  $("durum").className = k.durum;
  $("durum-ad").textContent = { temiz: "Duman yok", supheli: "Şüpheli duman", alarm: "Duman alarmı" }[k.durum];
  $("durum-neden").textContent = neden(k);
  const ilkAlan = olay.ilk_gorulme === null ? 0 : alan(olay.kareler[olay.ilk_gorulme]);
  $("alan").textContent = kutu ? `%${yaz(alan(k) * 100, alan(k) < 0.01 ? 2 : 1)}` : "Yok";
  const kat = kutu ? alan(k) / ilkAlan : 0;
  $("buyume").textContent = !kutu ? "Yok" : i === olay.ilk_gorulme ? "Başlangıç" : Math.abs(kat - 1) < 0.05 ? "Aynı" : `${yaz(kat, 1)} kat`;
  yakinlas(url);
  $("kareler").childNodes.forEach((d, j) => d.setAttribute("aria-pressed", j === i));
  const d = $("kareler").childNodes[i], s = $("kareler");
  s.scrollLeft = d.offsetLeft - s.offsetLeft - (s.clientWidth - d.offsetWidth) / 2;
}

/* Bütün karelerde aynı bölgeyi gösterir ki dumanın büyümesi izlenebilsin. */
function yakinlas(url) {
  const kutular = olay.kareler.map(anaKutu).filter(Boolean);
  $("yakin-alani").hidden = !kutular.length;
  if (!kutular.length) return;
  const uc = (f, e, b) => f(...kutular.map((k) => k[e] + b * k[e + 2] / 2));
  const x0 = uc(Math.min, 0, -1), x1 = uc(Math.max, 0, 1), y0 = uc(Math.min, 1, -1), y1 = uc(Math.max, 1, 1);
  const img = $("yakin").firstElementChild;
  img.onload = () => {
    const W = $("yakin").clientWidth, H = $("yakin").clientHeight, w = img.naturalWidth, h = img.naturalHeight;
    const olcek = Math.max(W / w, H / h, Math.min(W / ((x1 - x0) * w * 1.8), H / ((y1 - y0) * h * 1.8), 3));
    const kis = (v, en) => Math.min(0, Math.max(en, v));
    Object.assign(img.style, {
      width: `${w * olcek}px`, height: `${h * olcek}px`,
      left: `${kis(W / 2 - (x0 + x1) / 2 * w * olcek, W - w * olcek)}px`, top: `${kis(H / 2 - (y0 + y1) / 2 * h * olcek, H - h * olcek)}px`,
    });
  };
  img.src = url;
}

function durdur() {
  clearInterval(oynatici);
  oynatici = null;
  $("oynat").textContent = "Baştan oynat";
}

$("oynat").onclick = () => {
  if (oynatici) return durdur();
  sec(0);
  if (olay.kareler.length < 2) return;
  $("oynat").textContent = "Durdur";
  oynatici = setInterval(() => { sec(secili + 1); if (secili >= olay.kareler.length - 1) durdur(); }, 700);
};

function cevapla(cevap) {
  document.querySelectorAll("[data-cevap]").forEach((d) => d.setAttribute("aria-pressed", d.dataset.cevap === cevap));
  $("cevap-notu").textContent = { duman: "Duman olarak kaydedildi.", yanlis: "Yanlış alarm olarak kaydedildi." }[cevap] ?? "";
}
document.querySelectorAll("[data-cevap]").forEach((d) => {
  d.onclick = async () => {
    try {
      await istek(`/api/olaylar/${olay.no}/cevap`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ cevap: d.dataset.cevap }) });
      cevapla(d.dataset.cevap);
    } catch (e) { $("cevap-notu").textContent = e.message; }
  };
});

function yukle(dosyalar) {
  if (!dosyalar.length) return;
  const govde = new FormData();
  for (const d of dosyalar) govde.append("dosyalar", d);
  incele("/api/olaylar", { body: govde });
}
$("sec").onclick = () => $("dosya").click();
$("dosya").onchange = (e) => { yukle([...e.target.files]); e.target.value = ""; };
$("yeni").onclick = () => { durdur(); goster("giris"); };
for (const olayAdi of ["dragover", "dragleave", "drop"]) {
  $("birak").addEventListener(olayAdi, (e) => {
    e.preventDefault();
    $("birak").classList.toggle("uzerinde", olayAdi === "dragover");
    if (olayAdi === "drop") yukle([...e.dataTransfer.files]);
  });
}

istek("/api/ornekler").then((liste) => {
  $("ornek-alani").hidden = !liste.length;
  $("ornekler").replaceChildren(...liste.map((o) => {
    const d = Object.assign(document.createElement("button"), { className: "dugme", textContent: o.ad });
    d.onclick = () => incele(`/api/ornekler/${encodeURIComponent(o.kod)}`);
    return d;
  }));
}).catch((e) => hataGoster(e.message));
