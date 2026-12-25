"""temi: resmi açık SDK (Apache-2.0). Robotun üstünde çalışan Android uygulamasının kullanacağı değerler.

SDK kaynağı okunarak yazıldı, robotta ve SDK ile DENENMEDİ.
"""
from __future__ import annotations

import json

from .ortak import YOK, ZAYIF, CeviriHatasi, Sonuc, Yerlesim, en_dusuk_hiz, tamamla, tr

SEVIYE = [(1.2, "VERY_HIGH"), (0.9, "HIGH"), (0.7, "MEDIUM"), (0.5, "SLOW"), (0.3, "VERY_SLOW")]


def cevir(ks, yerlesim=Yerlesim()):
    if yerlesim.olcek != 1.0 or yerlesim.y_asagi:
        raise CeviriHatasi("temi haritası metre kullanır")
    s = Sonuc("temi")
    duvar = []

    def ekle(kid, c):
        p = [yerlesim.ileri(q) for q in c]
        p.append(p[0])                     # duvar bir çizgidir, kapatmazsak boşluk kalır
        duvar.append({"layerId": f"rs_{kid}", "layerCategory": 3,
                      "layerPoses": [{"x": round(a, 2) + 0.0, "y": round(b, 2) + 0.0, "theta": 0.0} for a, b in p]})
    neden = "Çevresine kapalı sanal duvar çizilir. Duvar bir çizgidir: robot içeride başlarsa içeride kalır."
    for i, k in enumerate(ks.etkinler("yasak_alan")):
        ekle(f"yasak_{i}", k.veri["cokgen"])
        s.ekle(k, ZAYIF, neden)
    iz = ks.etkinler("izinli_alan")
    if len(iz) == 1:
        ekle("izinli", iz[0].veri["cokgen"])
        s.ekle(iz[0], ZAYIF, neden)
    for k in iz if len(iz) > 1 else []:
        s.ekle(k, YOK, "Birden çok izinli alan duvar çizgisiyle anlatılamaz: duvarlar alanların arasını da keser.")
    G, D = ks.genislik, ks.derinlik
    ekle("mekan", [(0, 0), (G, 0), (G, D), (0, D)])
    s.ekle(None, ZAYIF, neden)
    cikti = {"upsertMapLayer": duvar}
    v = en_dusuk_hiz(ks)
    if v is not None:
        sev = next(((h, ad) for h, ad in SEVIYE if h <= v + 1e-9), None)
        for k in ks.etkinler("hiz_siniri"):
            if sev:
                s.ekle(k, ZAYIF, f"En yakın düşük seviye {sev[1]} ({tr(sev[0])} m/s). Yalnız 'şuraya git' sürüşünde geçerli."
                       + (" Robot yazılımı 137 veya yenisi olmalı." if sev[1] in ("VERY_SLOW", "VERY_HIGH") else ""))
            else:
                s.ekle(k, YOK, "temi'nin en yavaş seviyesi 0,3 m/s, bu kural ondan yavaş.")
        if sev:
            cikti["goToSpeed"] = sev[1]
    for k in ks.etkinler("insan_mesafesi"):
        s.ekle(k, YOK, "temi'de yalnız her engele uygulanan bir mesafe ayarı var; birimi yazmıyor, insana özel değil. Kullanmadık.")
    s.dosyalar["temi_ayar.json"] = (json.dumps(cikti, ensure_ascii=False, indent=1) + "\n").encode()
    if "goToSpeed" in cikti:
        s.kosullar.append("Robotun şimdiki hız seviyesi daha düşükse onu değiştirme, yoksa bu ayar robotu hızlandırır.")
    s.kosullar += ["Değerleri robotun üstünde çalışan bir Android uygulaması uygular (harita ve ayar izni ister). O uygulama henüz yok.",
                   "Koordinatın metre olduğu SDK'dan çıkarıldı, açıkça yazmıyor. İlk duvarı robotun ekranında gözle kontrol et."]
    return tamamla(s, ks)
