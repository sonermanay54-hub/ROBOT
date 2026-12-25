"""Valetudo: buluta bağlı olmayan robot süpürgelerin açık yerel arayüzü (Apache-2.0).

Yalnız gönderilecek gövdeyi üretir, ağa hiçbir şey yollamaz. Gövde robottaki bütün listeyi
DEĞİŞTİRİR; bu yüzden mevcut liste (GET cevabı) istenir ve korunur.
"""
from __future__ import annotations

import json
import math

from .dikdortgen import ort
from .ortak import YOK, ZAYIF, CeviriHatasi, Sonuc, Yerlesim, tamamla, tr

YOL = "/api/v2/robot/capabilities/CombinedVirtualRestrictionsCapability"
BOY = 5          # cm; Midea 5 cm'lik piksele yuvarlar, dışa doğru biz yuvarlayalım
# Valetudo kaynağındaki sınırlar: Midea 10 bölge, Roborock toplam 68 köşe (17 bölge). Hepsine uyan: 10.
EN_COK_BOLGE = 10


def cevir(ks, yerlesim, mevcut=None, harita_boyu=None, sarj=None, en_cok=EN_COK_BOLGE):
    """mevcut: robottaki şimdiki liste (GET cevabı). harita_boyu: (en, boy) cm. sarj: şarj yerinin (x, y) cm'si."""
    if yerlesim.olcek != 100.0 or not yerlesim.y_asagi:
        raise CeviriHatasi("Valetudo santimetre kullanır ve y aşağı artar: olcek=100, y_asagi=True")
    if mevcut is None:
        raise CeviriHatasi("robottaki mevcut liste verilmedi. Göndermek onu silerdi. Boşsa boş liste ver")
    if not isinstance(mevcut, dict) or not all(isinstance(mevcut.get(a), list) for a in ("virtualWalls", "restrictedZones")):
        raise CeviriHatasi("mevcut liste anlaşılamadı")
    eski_b, eski_d = mevcut["restrictedZones"], mevcut["virtualWalls"]
    hak = min(en_cok - len(eski_b), (68 - 4 * len(eski_b) - 2 * len(eski_d)) // 4)
    s = Sonuc("Valetudo (robot süpürge)")
    il = yerlesim.ileri
    G, D = ks.genislik, ks.derinlik
    mekan = [il(p) for p in ((0, 0), (G, 0), (G, D), (0, D))]
    yasak = [[il(p) for p in k.veri["cokgen"]] for k in ks.etkinler("yasak_alan")]
    izinli = [[il(p) for p in k.veri["cokgen"]] for k in ks.etkinler("izinli_alan")]
    hep = mekan + [p for c in yasak for p in c]
    xs, ys = [p[0] for p in hep], [p[1] for p in hep]
    dis = [min(xs) - 50, min(ys) - 50, max(xs) + 50, max(ys) + 50]
    if harita_boyu:
        dis = [0, 0, max(harita_boyu[0], dis[2]), max(harita_boyu[1], dis[3])]
    dis[:2] = [max(0, dis[0]), max(0, dis[1])]       # haritanın köşesi (0,0), eksi yer yok
    if min(min(p) for p in mekan) < 0:
        raise CeviriHatasi("mekanın bir kısmı robot haritasının dışına düşüyor; ölçtüğün iki noktayı kontrol et")
    r, kayip = ort(yasak, izinli, mekan, dis, BOY, hak)
    r = [tuple(int(round(v)) for v in x) for x in r]
    if sarj and any(x0 <= sarj[0] <= x1 and y0 <= sarj[1] <= y1 for x0, y0, x1, y1 in r):
        raise CeviriHatasi("şarj yeri yasak bölgenin içinde kalıyor; robot yuvasından çıkamaz")
    yeni = [{"type": "regular", "points": {"pA": {"x": a, "y": b}, "pB": {"x": c, "y": b},
                                           "pC": {"x": c, "y": d}, "pD": {"x": a, "y": d}}} for a, b, c, d in r]
    s.dosyalar["valetudo_put.json"] = (json.dumps(
        {"virtualWalls": eski_d, "restrictedZones": eski_b + yeni}, ensure_ascii=False, indent=1) + "\n").encode()
    neden = ("Yasak yerler düz dikdörtgenlerle örtüldü"
             + (f"; sayı sınırı yüzünden serbest alanın %{math.ceil(kayip * 100)} kadarı da kapandı" if kayip > 0.005 else "")
             + ". Süpürge haritasını kaybederse sınırı da unutur (projenin kendi uyarısı).")
    for k in ks.etkinler("yasak_alan") + ks.etkinler("izinli_alan"):
        s.ekle(k, ZAYIF, neden)
    s.ekle(None, ZAYIF, neden + ("" if harita_boyu else " Harita boyu verilmedi: yalnız 50 cm'lik çerçeve."))
    for k in ks.etkinler("hiz_siniri"):
        s.ekle(k, YOK, "Süpürgede sürüş hızı ayarı yok. 'Fan hızı' emiş gücüdür, onunla karıştırmadık.")
    for k in ks.etkinler("saat"):
        s.ekle(k, YOK, "Süpürgenin 'rahatsız etme' saati hareketi yasaklamaz, o yüzden bilerek kullanmadık. "
                       "Dışarıdan zamanlayıcı gerekir.")
    s.kosullar += [
        f"Gövde PUT {YOL} adresine, süpürge yuvasındayken gönderilir. Sonra GET ile okuyup karşılaştır.",
        f"Robottaki {len(eski_b)} bölge ve {len(eski_d)} duvar korundu. Listeyi yeniden almadan ikinci kez çevirme, "
        "bizim eski bölgelerimiz de 'mevcut' sayılır.",
        "Süpürge haritayı yeniden çıkarırsa koordinatlar kayar: iki noktayı yeniden ölç ve yeniden çevir.",
        "Valetudo yalnız üzerine kurulabildiği modellerde var; süpürgenin kendi uygulamasında bu dosya işe yaramaz.",
    ]
    return tamamla(s, ks)
