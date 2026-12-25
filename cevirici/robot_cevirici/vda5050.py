"""VDA 5050 3.0.1 zoneSet. Depo ve depo dışı araç filolarının ortak dili.

2.x sürümlerinde alan yoktur; bu çevirici yalnız 3.0.1 üretir.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from . import alan
from .ortak import AYNI, YOK, ZAYIF, CeviriHatasi, Sonuc, Yerlesim, asagi, en_dusuk_hiz, tamamla, temiz, tr

from robot_siniri.geometri import basit_mi  # noqa: E402  (yolu .ortak açar)

SURUM = "3.0.1"


def _alani(c):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in alan.kenarlar(c)) / 2


def _koseler(c):
    """Haritadaki köşeler, saat yönünün tersine. Alanı yok denecek kadar küçükse None."""
    p = []
    for q in c:
        q = (round(q[0], 6) + 0.0, round(q[1], 6) + 0.0)
        if not p or q != p[-1]:
            p.append(q)
    if len(p) > 1 and p[0] == p[-1]:
        p.pop()
    if len(p) < 3 or abs(_alani(p)) < 1e-7:
        return None
    if _alani(p) < 0:
        p.reverse()                      # belge: saat yönünün tersine
    if not basit_mi(p):
        raise CeviriHatasi("bir alanın köşeleri birbirine değecek kadar yakın; şekli sadeleştir")
    return [{"x": x, "y": y} for x, y in p]


def cevir(ks, yerlesim=Yerlesim(), harita_id="harita", uretici="URETICI", seri="SERI", harita=None,
          factsheet=None, zaman=None, header_id=0):
    """harita: (x0, y0, x1, y1). factsheet: robotun kendi bildirdiği özellikler (dict), varsa denetlenir."""
    if yerlesim.olcek != 1.0 or yerlesim.y_asagi:
        raise CeviriHatasi("VDA 5050 metre kullanır ve y yukarıdır")
    s = Sonuc("VDA 5050 3.0.1")
    destek = None
    if factsheet is not None:
        if not isinstance(factsheet, dict):
            raise CeviriHatasi("factsheet dosyası anlaşılamadı")
        destek = set((factsheet.get("typeSpecification") or {}).get("supportedZones") or [])
    il = yerlesim.ileri
    G, D = ks.genislik, ks.derinlik
    mekan = [il(p) for p in ((0, 0), (G, 0), (G, D), (0, D))]
    if harita:                           # belge: hiçbir bölge harita sınırını aşamaz
        x0, y0, x1, y1 = harita
        dis = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        cevre = all(x0 + 0.01 < x < x1 - 0.01 and y0 + 0.01 < y < y1 - 0.01 for x, y in mekan)
        if not alan.kes(mekan, dis):
            raise CeviriHatasi("mekan robot haritasının tamamen dışında; yerleşimi kontrol et")
    else:
        dis = [il(p) for p in ((-1, -1), (G + 1, -1), (G + 1, D + 1), (-1, D + 1))]
        cevre = False

    bolge = []
    engel_var = destek is None or "BLOCKED" in destek
    hiz_var = destek is None or "SPEED_LIMIT" in destek
    kesin = destek is not None
    bilinmez = "" if kesin else " Robotun bu özelliği desteklediği doğrulanmadı; desteklemiyorsa kural hiç uygulanmaz."
    red = "Robot, girilmez bölge (BLOCKED) desteklemediğini bildiriyor."
    for i, k in enumerate(ks.etkinler("yasak_alan")):
        if not engel_var:
            s.ekle(k, YOK, red)
            continue
        c = [il(p) for p in k.veri["cokgen"]]
        tasan = bool(harita) and not all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in c)
        n = 0
        for parca in alan.kes(c, dis) if tasan else [c]:
            v = _koseler(parca)
            if v:
                bolge.append({"zoneId": f"yasak-{i}-{n}", "zoneType": "BLOCKED", "zoneDescriptor": temiz(k.ad), "vertices": v})
                n += 1
        if not n and not tasan:
            raise CeviriHatasi(f"{temiz(k.id)}: alan çok küçük")
        s.ekle(k, AYNI if kesin and harita and not tasan else ZAYIF,
               ("Girilmez bölge oldu; robotun gövdesinin hiçbir parçası giremez." if n else "Tamamı robot haritasının dışında, bölge yazılmadı.")
               + (" Harita dışında kalan kısmı yazılamadı." if n and tasan else "") + bilinmez)
    izinli = ks.etkinler("izinli_alan")
    if engel_var:
        n = 0
        for parca in alan.disarisi([[il(p) for p in k.veri["cokgen"]] for k in izinli], mekan, dis):
            v = _koseler(parca)
            if v:
                bolge.append({"zoneId": f"disari-{n}", "zoneType": "BLOCKED", "zoneDescriptor": "İzinli alanın dışı",
                              "vertices": v})
                n += 1
        eksik = "" if cevre else (" Mekan haritanın kenarına dayanıyor: haritanın dışı için bölge yazılamaz, orada sınır yok." if harita
                                  else " Harita sınırı verilmedi: yalnız mekanın 1 m çevresi kapatıldı, ötesinde sınır yok.")
        for k in izinli:
            s.ekle(k, AYNI if kesin and cevre and len(izinli) == 1 else ZAYIF,
                   "'Yalnız burada' ayarı yok; dışarısı girilmez parçalara bölündü."
                   + (" Yan yana duran iki izinli alan arasında geçişe izin verir, bizim kural vermezdi." if len(izinli) > 1 else "")
                   + eksik + bilinmez)
        s.ekle(None, AYNI if kesin and cevre else ZAYIF, "Mekanın çevresi girilmez yapıldı." + eksik + bilinmez)
    else:
        for k in izinli + [None]:
            s.ekle(k, YOK, red)
    v = en_dusuk_hiz(ks)
    if v is not None:
        v = asagi(v, 3)
        for k in ks.etkinler("hiz_siniri"):
            if v <= 0:
                s.ekle(k, YOK, "Sıfır hızın anlamı bu biçimde tanımlı değil. Robotu durdur.")
            elif not hiz_var:
                s.ekle(k, YOK, "Robot, hız bölgesi (SPEED_LIMIT) desteklemediğini bildiriyor.")
            else:
                s.ekle(k, AYNI if kesin and harita else ZAYIF, f"{'Bütün haritaya' if harita else 'Yalnız mekana ve 1 m çevresine'} "
                       f"{tr(v, 3)} m/s hız bölgesi kondu." + bilinmez)
        if v > 0 and hiz_var:
            bolge.append({"zoneId": "hiz", "zoneType": "SPEED_LIMIT", "zoneDescriptor": "Hız sınırı",
                          "maximumSpeed": v, "vertices": _koseler(dis)})
    en_cok = (((factsheet or {}).get("protocolLimits") or {}).get("maximumArrayLengths") or {}).get("zoneSet.zones")
    if en_cok and len(bolge) > en_cok:       # 0 = sınır bildirilmemiş
        raise CeviriHatasi(f"{len(bolge)} bölge gerekiyor, robot en çok {en_cok} kabul ediyor. Şekilleri sadeleştir.")
    if bolge:
        ozet = hashlib.sha256(json.dumps([harita_id, bolge], sort_keys=True).encode()).hexdigest()[:16]
        kimlik = f"robot-siniri-{ozet}"      # içerik değişince kimlik de değişmek zorunda
        t = (zaman or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        bas = {"headerId": header_id, "timestamp": t, "version": SURUM, "manufacturer": uretici, "serialNumber": seri}
        s.dosyalar["zoneSet.json"] = _j({**bas, "zoneSet": {"mapId": harita_id, "zoneSetId": kimlik,
                                         "zoneSetDescriptor": "Robot Sınırı", "zones": bolge}})
        s.dosyalar["enableZoneSet.json"] = _j({**bas, "headerId": header_id, "actions": [{
            "actionType": "enableZoneSet", "actionId": f"ac-{ozet}", "blockingType": "NONE",
            "actionParameters": [{"key": "zoneSetId", "value": kimlik}]}]})
        s.kosullar += [
            "zoneSet.json tek başına bir şey yapmaz: robot onu kapalı alır. Sonra enableZoneSet.json gönderilir ve robotun "
            "durum mesajında ENABLED görülür. Görülmeden 'uygulandı' deme.",
            "Göndermek filo yazılımının işidir. Filo yazılımı sonradan başka bir bölge seti açarsa bizimki kapanır.",
        ]
        if not harita:
            s.kosullar.append("Robotun haritası mekandan dar ise bölgeler harita dışına taşar ve robot seti reddedebilir. --harita ver.")
        if not kesin:
            s.kosullar.append("Robotun factsheet dosyasını ver: hangi bölge türlerini desteklediğini orada yazar.")
    return tamamla(s, ks)


def _j(d):
    return (json.dumps(d, ensure_ascii=False, indent=1) + "\n").encode()
