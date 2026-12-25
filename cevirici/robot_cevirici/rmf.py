"""Open-RMF: yasak alan yoktur, yol çizgileri vardır. Alana giren çizgileri kapatırız.

İki çıktı: (1) çizgileri çıkarılmış yeni yol dosyası, kalıcı ve sağlam yol;
(2) çalışan sisteme gönderilecek kapatma isteği. İstekteki numaralar RMF'nin dosyayı okurken
verdiği numaralardır, dosyadaki sıra değildir (parse_graph.cpp taklit edildi, gerçeğiyle sınandı).
"""
from __future__ import annotations

import copy
import json

from robot_siniri import geometri as g

from .ortak import YOK, ZAYIF, CeviriHatasi, RobotProfili, Sonuc, Yerlesim, asagi, en_dusuk_hiz, tamamla, temiz, tr


def _hizi(ln, v):
    """Çizginin yeni sınırı. RMF 0 ve eksi değeri 'sınırsız' sayar."""
    eski = float(((ln[2] if len(ln) > 2 else None) or {}).get("speed_limit") or 0)
    return min(eski, v) if eski > 0 else v


def _seviyeler(graf):
    sv = graf.get("levels") if isinstance(graf, dict) else None
    if not isinstance(sv, dict) or not sv:
        raise CeviriHatasi("yol dosyasında 'levels' yok")
    return sv


def numaralar(graf):
    """(kat, dosyadaki sıra) -> RMF'nin verdiği çizgi numaraları (birden çok olabilir)."""
    no, sonuc = 0, {}
    for kat, sv in _seviyeler(graf).items():
        asansor = [bool(((v[2] if len(v) > 2 else None) or {}).get("lift")) for v in sv["vertices"]]
        for i, ln in enumerate(sv.get("lanes") or []):
            o = (ln[2] if len(ln) > 2 else None) or {}
            if "zone" in o:
                raise CeviriHatasi("yol dosyasında RMF 'zone' geçişi var; numaralar güvenle hesaplanamıyor")
            a, b = asansor[ln[0]], asansor[ln[1]]
            olay = (a != b) if (a or b) else ("demo_mock_floor_name" in o or "door_name" in o)
            adet = 2 if o.get("dock_name") and olay else 1
            sonuc[kat, i] = list(range(no, no + adet))
            no += adet
    return sonuc


def cevir(ks, graf, yerlesim=Yerlesim(), profil=RobotProfili(), filo="filo", kat=None):
    if yerlesim.olcek != 1.0 or yerlesim.y_asagi:
        raise CeviriHatasi("RMF yol dosyası metre kullanır ve y yukarıdır")
    sv = _seviyeler(graf)
    if kat is None:
        if len(sv) != 1:
            raise CeviriHatasi(f"birden çok kat var ({', '.join(map(str, sv))}); kuralın hangisi için olduğunu söyle")
        kat = next(iter(sv))
    if kat not in sv:
        raise CeviriHatasi(f"{kat} adında kat yok")
    s = Sonuc("Open-RMF")
    pay = profil.yaricap + profil.pay
    mekan = [(0.0, 0.0), (ks.genislik, 0.0), (ks.genislik, ks.derinlik), (0.0, ks.derinlik)]
    yasak = [k.veri["cokgen"] for k in ks.etkinler("yasak_alan")]
    izinli = [k.veri["cokgen"] for k in ks.etkinler("izinli_alan")]

    def iceride(a, b, c):
        return g.icinde(a, c) and g.icinde(b, c) and g.bolge_sinir_uzakligi((a, b), c) >= pay

    def uygun(a, b):
        if not iceride(a, b, mekan) or (izinli and not any(iceride(a, b, c) for c in izinli)):
            return False
        return not any(g.icinde(a, c) or g.bolge_sinir_uzakligi((a, b), c) < pay for c in yasak)

    noktalar = []
    for v in sv[kat]["vertices"]:
        noktalar.append(yerlesim.geri((float(v[0]), float(v[1]))))
    cizgiler = sv[kat].get("lanes") or []
    kapali = []
    for i, ln in enumerate(cizgiler):
        if not (isinstance(ln[0], int) and isinstance(ln[1], int) and 0 <= ln[0] < len(noktalar) and 0 <= ln[1] < len(noktalar)):
            raise CeviriHatasi(f"{i}. çizgi olmayan bir noktaya bağlı")
        if not uygun(noktalar[ln[0]], noktalar[ln[1]]):
            kapali.append(i)
    if len(kapali) == len(cizgiler):
        raise CeviriHatasi("bütün yollar kapanıyor. Yerleşim (x, y, açı) yanlış olabilir")
    v = en_dusuk_hiz(ks)
    v = asagi(v, 3) if v is not None else None

    yeni = copy.deepcopy(graf)
    kalan = []
    for i, ln in enumerate(yeni["levels"][kat].get("lanes") or []):
        if i in set(kapali):
            continue
        if v:
            o = dict((ln[2] if len(ln) > 2 else None) or {})
            o["speed_limit"] = _hizi(ln, v)
            ln = [ln[0], ln[1], o]
        kalan.append(ln)
    yeni["levels"][kat]["lanes"] = kalan
    import yaml
    s.dosyalar["yol_sinirli.yaml"] = yaml.safe_dump(yeni, allow_unicode=True, sort_keys=False).encode()

    try:
        no = numaralar(graf)
    except CeviriHatasi as h:
        s.kosullar.append(f"Canlı kapatma isteği üretilmedi: {h}. Yalnız yeni yol dosyasını kullan.")
    else:
        kn = sorted(n for i in kapali for n in no[kat, i])
        s.dosyalar["lane_request.json"] = (json.dumps(
            {"fleet_name": filo, "open_lanes": [], "close_lanes": kn}) + "\n").encode()
        if v:
            s.dosyalar["speed_limit_request.json"] = (json.dumps({"fleet_name": filo, "speed_limits": [
                {"lane_index": n, "speed_limit": _hizi(ln, v)}
                for i, ln in enumerate(cizgiler) if i not in set(kapali) for n in no[kat, i]],
                "remove_limits": []}) + "\n").encode()
        s.kosullar.append("lane_request.json lane_closure_requests, speed_limit_request.json speed_limit_requests konusuna gider. "
                          "İkisi de ESKİ yol dosyasıyla çalışan sistem içindir; adaptör yeniden başlarsa yeniden gönderilmeli. "
                          "yol_sinirli.yaml yüklendiyse bunları GÖNDERME, numaralar tutmaz.")
        if v:
            s.kosullar.append("Hız isteği, çalışırken sonradan konmuş daha düşük sınırların da üstüne yazar; öyle bir sınır varsa onu koru.")
    if len(sv) > 1:
        s.kosullar.append(f"Kurallar yalnız {temiz(kat)} katına uygulandı. Öteki katlarda hiçbir sınır yok.")
    neden = (f"{len(cizgiler)} yol çizgisinin {len(kapali)} tanesi kapandı (kenara {tr(pay)} m pay). Yalnız plan engellenir: "
             "robot çizgiden saparsa ya da elle sürülürse durdurulmaz.")
    for k in ks.etkinler("yasak_alan") + ks.etkinler("izinli_alan") + [None]:
        s.ekle(k, ZAYIF, neden)
    for k in ks.etkinler("hiz_siniri"):
        if not v:
            s.ekle(k, YOK, "RMF sıfır hızı 'sınırsız' sayar. Robotu durdur.")
        else:
            s.ekle(k, ZAYIF, f"{temiz(kat)} katının açık çizgilerine en çok {tr(v, 3)} m/s yazıldı. Uymak robotun adaptörüne bağlı, RMF kendisi frenlemez.")
    return tamamla(s, ks)
