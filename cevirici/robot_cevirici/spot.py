"""Boston Dynamics Spot: herkese açık SDK mesajları (NoGoRegion kutuları, hız sınırı).

Kutular robotta kendiliğinden silinir, yenilenmeleri gerekir. Robotta denenmedi.
"""
from __future__ import annotations

import json
import math

from .dikdortgen import ort
from .ortak import YOK, ZAYIF, CeviriHatasi, Sonuc, Yerlesim, asagi, en_dusuk_hiz, tamamla, tr


def cevir(ks, yerlesim=Yerlesim(), cerceve="vision", en_cok=30, omur_s=10, azami_donus=1.0):
    if yerlesim.olcek != 1.0 or yerlesim.y_asagi:
        raise CeviriHatasi("Spot metre kullanır")
    if cerceve not in ("vision", "odom"):
        raise CeviriHatasi("Spot yalnız 'vision' veya 'odom' çerçevesini kabul eder")
    s = Sonuc("Boston Dynamics Spot")
    G, D = ks.genislik, ks.derinlik
    yasak = [k.veri["cokgen"] for k in ks.etkinler("yasak_alan")]
    P = [p for c in yasak for p in c] + [(0, 0), (G, D)]
    dis = (min(p[0] for p in P) - 1, min(p[1] for p in P) - 1, max(p[0] for p in P) + 1, max(p[1] for p in P) + 1)
    r, kayip = ort(yasak, [k.veri["cokgen"] for k in ks.etkinler("izinli_alan")],
                   [(0, 0), (G, 0), (G, D), (0, D)], dis, 0.05, en_cok)
    yari = math.radians(yerlesim.derece) / 2
    nesne = []
    for i, (x0, y0, x1, y1) in enumerate(r):
        m = yerlesim.ileri(((x0 + x1) / 2, (y0 + y1) / 2))
        nesne.append({"name": f"robot-siniri-{i}", "objectLifetime": f"{omur_s}s", "nogoRegionProperties": {"box": {
            "box": {"size": {"x": round(x1 - x0, 4), "y": round(y1 - y0, 4)}}, "frameName": cerceve,
            "frameNameTformBox": {"position": {"x": m[0], "y": m[1], "z": 0.0},
                                  "rotation": {"x": 0.0, "y": 0.0, "z": math.sin(yari), "w": math.cos(yari)}}}}})
    s.dosyalar["spot_yasak_kutular.json"] = (json.dumps(nesne, ensure_ascii=False, indent=1) + "\n").encode()
    neden = (f"{len(r)} yasak kutuyla örtüldü (çokgen kabul etmiyor"
             + (f", serbest alanın %{math.ceil(kayip * 100)} kadarı da kapandı" if kayip > 0.005 else "")
             + f"). Kutular {omur_s} saniyede silinir: yenileyen program durursa sınır da kalkar.")
    for k in ks.etkinler("yasak_alan") + ks.etkinler("izinli_alan") + [None]:
        s.ekle(k, ZAYIF, neden)
    v = en_dusuk_hiz(ks)
    if v is not None:
        e = asagi(v / math.sqrt(2), 3)          # eksen başına; çaprazda toplam hız sınırı aşmasın
        for k in ks.etkinler("hiz_siniri"):
            if e > 0:
                s.ekle(k, ZAYIF, f"Eksen başına {tr(e, 3)} m/s. Her hareket komutuna eklenmeli; kumanda veya başka program sınırsız gönderebilir.")
            else:
                s.ekle(k, YOK, "Sıfır hız bu ayarla anlatılamaz.")
        if e > 0:
            u = {"linear": {"x": e, "y": e}, "angular": azami_donus}
            a = {"linear": {"x": -e, "y": -e}, "angular": -azami_donus}
            s.dosyalar["spot_hiz.json"] = (json.dumps({"velLimit": {"maxVel": u, "minVel": a}}) + "\n").encode()
    for k in ks.etkinler("insan_mesafesi"):
        s.ekle(k, YOK, "Yalnız her engele uygulanan bir pay ayarı var, insana özel değil.")
    s.kosullar += ["Mekanın çevresinde yalnız en az 1 m'lik bir yasak şerit var. Robot onun dışından başlarsa sınır yok.",
                   "Kutunun konumu merkezinden sayıldı; belgede açıkça yazmıyor. İlk kutuyu tablet ekranında gözle kontrol et.",
                   "Spot'un vision çerçevesi her açılışta değişir ve yürüdükçe kayar: yerleşim her seferinde ölçülmeli.",
                   "Üreticinin SDK lisansı ve robot girişi gerekir. Gönderen program bu pakette yok."]
    return tamamla(s, ks)
