"""Olay kaydını (olaylar.jsonl) denetler ve yazdırılabilir Türkçe rapora çevirir.

    python rapor.py olaylar.jsonl --kurallar kurallar.json --muhur muhurler.jsonl -o rapor.html

Yalnız standart kütüphane kullanır ve çekirdekten kod almaz: kaydı yazan programdan bağımsız
ikinci bir göz olsun diye. Çıktı tek dosyadır, içinde betik ve dış bağlantı yoktur.

İlke: bozuk zincir, eksik süre ve uyuşmayan mühür raporun EN ÜSTÜNDE yazar. Okunamayan
satır atlanmaz, sayılır. PROTOTİPTİR; bilirkişi raporu veya sertifikalı kayıt cihazı değildir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

SURUM = "0.1"
SIFIR = "0" * 64
ALANLAR = ("t", "karar", "kural", "neden", "istenen", "uygulanan", "konum")
KARARLAR = {"gecir": "Geçti", "yavaslat": "Yavaşlattı", "dur": "Durdurdu"}
OLAYLAR = {"isaret": "Olay işareti kondu", "acil_dur": "Durdur düğmesine basıldı",
           "devam": "Devam verildi", "kapanis": "Kayıt düzgün kapatıldı",
           "kural_degisti": "Kurallar değiştirildi",
           "konum_onayi": "Robotun yeri bakılıp onaylandı"}
SISTEM = {"_mekan": "Mekânın dış sınırı", "_robot": "Robotun kendi üst sınırı",
          "_sistem": "Güvenli duruş (veri veya sistem sorunu)", "_kullanici": "Durdur düğmesi"}
BOSLUK = 2.5            # s: çalışan geçit en geç 1 s'de bir satır yazar
DONGU = 0.1             # s: "tekrar" ile toplanan adımların arası ortalama bunu geçerse boşluk sayılır
EN_COK_OLAY = 150       # tabloda


# ---- okuma ve denetim -------------------------------------------------------
class _Bicim(ValueError):
    pass


def _tek(ciftler):
    d = {}
    for k, v in ciftler:
        if k in d:
            raise _Bicim(f"“{k}” alanı iki kez yazılmış")
        d[k] = v
    return d


def _yok(ad):
    raise _Bicim(f"{ad} sayı değildir")


def coz(ham: bytes):
    return json.loads(ham.decode("utf-8"), object_pairs_hook=_tek, parse_constant=_yok)


def ozetle(s: dict) -> str:
    d = {k: v for k, v in s.items() if k != "ozet"}
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                     allow_nan=False).encode("utf-8", "backslashreplace")).hexdigest()


def sayi(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        v = float(v)
    except OverflowError:
        return None
    return v if math.isfinite(v) and abs(v) < 1e12 else None


def _bicim(s) -> str | None:
    if not isinstance(s, dict):
        return "satır bir kayıt değil"
    eksik = [a for a in ALANLAR + ("onceki_ozet", "ozet") if a not in s]
    if eksik:
        return "eksik alan: " + ", ".join(eksik)
    if sayi(s["t"]) is None:
        return "zaman (t) sayı değil"
    if s["karar"] not in ("gecir", "yavaslat", "dur"):
        return "bilinmeyen karar"
    if not isinstance(s["kural"], list) or not all(isinstance(k, str) for k in s["kural"]):
        return "kural listesi bozuk"
    if not isinstance(s["istenen"], dict) or not isinstance(s["uygulanan"], dict):
        return "komut alanı bozuk"
    if s.get("olay") is not None and not isinstance(s["olay"], str):
        return "olay alanı bozuk"
    k = s["konum"]
    if k is not None and not (isinstance(k, list) and len(k) == 2 and None not in map(sayi, k)):
        return "konum bozuk"
    return None


def denetle(ham: bytes) -> dict:
    """Bütün satırları gezer; ilk hatada durmaz.
    {"satirlar": [dict | None], "sorunlar": [(satır no, tür, yazı)], "kopuk": {no}}
    kopuk: bu satırdan hemen önce zincir bağı kanıtlanamıyor."""
    parcalar = ham.split(b"\n")
    yarim = parcalar.pop() if parcalar else b""
    satirlar, sorunlar, kopuk, yer = [], [], set(), {}
    for i, p in enumerate(parcalar + ([yarim] if yarim else []), 1):
        s = None
        if yarim and i == len(parcalar) + 1:
            sorunlar.append((i, "yarim", "Son satır yarım kalmış; yazılırken güç veya program kesilmiş olabilir."))
        else:
            try:
                s = coz(p)
                b = _bicim(s)
                if b:
                    sorunlar.append((i, "bicim", f"Satır beklenen biçimde değil ({b})."))
                    s = None
            except _Bicim as h:
                sorunlar.append((i, "bicim", f"Satır kabul edilmedi: {h}."))
            except (ValueError, RecursionError):
                sorunlar.append((i, "okunmuyor", "Satır okunamıyor."))
        satirlar.append(s)
        if s and isinstance(s["ozet"], str):
            yer.setdefault(s["ozet"], i)
    onceki = SIFIR
    for i, s in enumerate(satirlar, 1):
        if s is None:
            onceki = None
            kopuk.add(i)
            continue
        try:
            saglam = ozetle(s) == s["ozet"]
        except (ValueError, RecursionError):
            saglam = False
        if not saglam:
            sorunlar.append((i, "icerik", "Satırın içeriği, yazıldıktan sonra değiştirilmiş (kendi özetiyle uyuşmuyor)."))
        if s["onceki_ozet"] != onceki:
            kopuk.add(i)
            baska = yer.get(s["onceki_ozet"]) if isinstance(s["onceki_ozet"], str) else None
            if onceki is None:
                pass                        # nedeni önceki satırda yazıldı
            elif i == 1:
                sorunlar.append((i, "bag", "Kayıt baştan başlamıyor: öndeki satırlar yok."))
            elif baska and baska != i - 1:
                sorunlar.append((i, "bag", f"Satırın yeri değişmiş ya da kopyalanmış: {i - 1}. satırı değil, {baska}. satırı izliyor."))
            else:
                sorunlar.append((i, "bag", f"{i - 1}. ve {i}. satır birbirine bağlı değil: arada satır silinmiş, "
                                           "eklenmiş ya da önceki satır yeniden yazılmış."))
        onceki = s["ozet"]
    sorunlar.sort(key=lambda x: x[0])
    return {"satirlar": satirlar, "sorunlar": sorunlar, "kopuk": kopuk,
            "dosya_ozeti": hashlib.sha256(ham).hexdigest()}


def kod_coz(yazi: str) -> dict:
    """"142 a3f9-01bc-..." biçimindeki kısa kodu mühre çevirir."""
    m = re.fullmatch(r"\s*(\d+)[\s:]+([0-9a-fA-F][0-9a-fA-F\- ]*)", yazi)
    on = re.sub(r"[^0-9a-f]", "", m.group(2).lower()) if m else ""
    if len(on) < 16:
        raise ValueError(f"mühür kodu okunamadı: {yazi!r}")
    return {"satir": int(m.group(1)), "son_ozet": on, "saat": None}


def muhurleri_oku(yol) -> list[dict]:
    l = []
    for i, p in enumerate(Path(yol).read_bytes().removeprefix(b"\xef\xbb\xbf").splitlines(), 1):
        if p.strip():
            try:
                m = coz(p)
            except (ValueError, RecursionError):
                raise ValueError(f"mühür dosyasının {i}. satırı okunamadı") from None
            if (not isinstance(m, dict) or type(m.get("satir")) is not int or m["satir"] < 0
                    or not isinstance(m.get("son_ozet"), str) or len(m["son_ozet"]) < 16):
                raise ValueError(f"mühür dosyasının {i}. satırı bozuk")
            l.append(m)
    return l


def muhur_denetle(d: dict, muhurler: list[dict]) -> dict:
    """{"tutan", "toplam", "son": son tutan satır, "saat", "sorunlar"}"""
    n, tutan, son, saat, sorun, notlar = len(d["satirlar"]), 0, 0, None, [], []
    tek = {(m["satir"], m["son_ozet"].lower()): m for m in reversed(muhurler)}     # aynı mühür bir kez, en eskisi
    muhurler = [m for m in reversed(tek.values()) if m["satir"] > 0]                # 0 satırlık mühür bir şey göstermez
    if any("imza" in m for m in muhurler):
        notlar.append("Mühürde imza var ama bu araç imzayı denetlemez.")
    zaman = {q["no"]: q["duvar"] for q in d.get("r", []) if q["saat_kendi"]}
    for m in muhurler:
        k = m["satir"]
        ne_zaman = f" ({_kisa(m['saat'])})" if isinstance(m.get("saat"), str) else ""
        if k > n:
            sorun.append(f"Mühür{ne_zaman} alınırken kayıtta {k} satır vardı, şimdi {n} satır var. "
                         f"{'En az' if d['sorunlar'] else 'Sondan en az'} {k - n} satır eksik.")
            continue
        s = d["satirlar"][k - 1]
        if s is not None and isinstance(s["ozet"], str) and s["ozet"].startswith(m["son_ozet"].lower()):
            tutan += 1
            mz = _saat(m.get("saat"))
            if mz and k in zaman and (zaman[k] - mz).total_seconds() > 60:
                notlar.append(f"{k}. satırın mührü ({_kisa(m['saat'])}) satırın kendisinden önce alınmış görünüyor. Saatlerden biri yanlış.")
            if k >= son:
                son, saat = k, m.get("saat")
        else:
            sorun.append(f"{k}. satırda alınan mühür{ne_zaman} tutmuyor. Kayıt mühürden sonra değiştirilmiş ya da yeniden yazılmış.")
    return {"tutan": tutan, "toplam": len(muhurler), "son": son, "saat": saat, "sorunlar": sorun, "notlar": notlar[:5]}


# ---- zaman, bölümler, tutarlılık -------------------------------------------
def _saat(v):
    if not isinstance(v, str) or len(v) > 40:
        return None
    try:
        z = datetime.fromisoformat(v)
        return z if z.tzinfo and 1990 < z.year < 2200 else None
    except ValueError:
        return None


def _hiz(k):
    a, b = sayi(k.get("vx")), sayi(k.get("vy"))
    return None if a is None or b is None else math.hypot(a, b)


def _toplanmis(s: dict, sure: float) -> bool:
    """Aradaki aynı kararlı adımlar "tekrar" sayısıyla tek satırda mı toplandı? O zaman süre kayıtlıdır."""
    n = s.get("tekrar")
    return isinstance(n, int) and not isinstance(n, bool) and n > 0 and sure / (n + 1) <= DONGU + 1e-6


def zamanla(d: dict, esik: float) -> None:
    """Her satıra x (çizim zamanı, s) ve duvar (gerçek saat ya da None) verir, boşlukları bulur."""
    top = [(i, s) for i, s in enumerate(d["satirlar"], 1) if s]
    bosluklar, oturumlar, r = [], [], []
    for sira, (i, s) in enumerate(top):
        yeni = sira == 0 or isinstance(s.get("oturum"), dict) or sayi(s["t"]) < sayi(top[sira - 1][1]["t"])
        if yeni:
            oturumlar.append({"bas": i, "bilgi": s.get("oturum") if isinstance(s.get("oturum"), dict) else None})
        r.append({"no": i, "s": s, "t": sayi(s["t"]), "oturum": len(oturumlar) - 1, "yeni": yeni,
                  "duvar": _saat(s.get("saat")), "saat_kendi": _saat(s.get("saat")) is not None})
    ilk_dilim = next((q["duvar"].tzinfo for q in r if q["duvar"]), None)
    gruplar = [[] for _ in oturumlar]
    for q in r:
        q["duvar"] = q["duvar"].astimezone(ilk_dilim) if q["duvar"] else None
        gruplar[q["oturum"]].append(q)
    # Saati yazılmamış satır: aynı oturumda saati bilinen en yakın önceki (yoksa ilk) satırdan hesapla
    for bol in gruplar:
        cipa = next((q for q in bol if q["duvar"]), None)
        kaynak = None                       # duvar saati ile sayaç farkının ölçüldüğü satır
        for q in bol:
            q["kayma"] = None
            if q["saat_kendi"]:
                cipa = q
                if kaynak is None:
                    kaynak = q
                kay = (q["duvar"] - kaynak["duvar"]).total_seconds() - (q["t"] - kaynak["t"])
                if abs(kay) > esik:
                    q["kayma"], kaynak = kay, q
            elif cipa and abs(q["t"] - cipa["t"]) < 1e8:
                q["duvar"] = cipa["duvar"] + timedelta(seconds=q["t"] - cipa["t"])
    hepsi = bool(r) and all(q["duvar"] for q in r)
    taban = 0.0
    for j, q in enumerate(r):
        if hepsi:
            q["x"] = (q["duvar"] - r[0]["duvar"]).total_seconds()
        else:
            if j and q["yeni"]:
                taban = r[j - 1]["x"] + 5.0         # gerçek ara bilinmiyor; çizimde 5 s bırakılır
            if q["yeni"]:
                t0 = q["t"]
            q["x"] = taban + q["t"] - t0
        q["kopuk"] = q["no"] in d["kopuk"]
        q["ara"] = None
        if j:
            o = r[j - 1]
            sure = q["x"] - o["x"] if hepsi or not q["yeni"] else None
            if q["yeni"]:
                q["ara"] = {"sure": sure, "tur": "karisik" if q["kopuk"] and not q["s"].get("oturum") else "yeniden",
                            "duzgun": o["s"].get("olay") == "kapanis"}
            elif q["t"] - o["t"] > esik and not _toplanmis(q["s"], q["t"] - o["t"]):
                q["ara"] = {"sure": q["t"] - o["t"], "tur": "bosluk", "duzgun": False}
            elif q["kayma"]:
                q["ara"] = {"sure": abs(q["kayma"]), "tur": "ileri" if q["kayma"] > 0 else "geri", "duzgun": False}
            if q["ara"]:
                bosluklar.append((o, q))
    if hepsi and len({q["duvar"].date() for q in r}) > 1:
        for q in r:
            q["cokgun"] = True
    d.update(r=r, oturumlar=oturumlar, bosluklar=bosluklar, gercek_saat=hepsi)


def _icinde(p, c):
    x, y, ic = p[0], p[1], False
    for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ic = not ic
    return ic


def tutarlilik(d: dict, kurallar: dict | None) -> list[tuple]:
    """Zincir sağlam olsa bile kaydın kendi içinde çelişen yerleri. [(satır kaydı, yazı)]"""
    b, r = [], d["r"]
    aktif = [k for k in (kurallar or {}).get("kurallar", []) if k["etkin"]]
    sinir = min([k["azami_hiz"] for k in aktif if k["tur"] == "hiz_siniri"], default=None)
    durus = None
    onceki_alarm, icerde, asim = None, set(), False
    mesafe = min([k["dur"] for k in aktif if k["tur"] == "insan_mesafesi"], default=None)
    suren, simdi_ = set(), set()

    def ekle(q, yazi):                      # süren bir durum yalnız başladığında yazılır
        simdi_.add(yazi)
        if yazi not in suren:
            b.append((q, yazi))
    izin_son = []                           # son 2 saniyenin izinleri
    for j, q in enumerate(r):
        s = q["s"]
        suren, simdi_ = simdi_, set()
        i_, u = _hiz(s["istenen"]), _hiz(s["uygulanan"])
        if (u is not None and i_ is not None and u > i_ + 0.001):
            ekle(q, "İzin verilen hız istenenden yüksek. Katman hız artıramaz; bu satır yanlış ya da uydurma.")
        wz_i, wz_u = sayi(s["istenen"].get("wz")), sayi(s["uygulanan"].get("wz"))
        if s["karar"] == "dur" and (u or wz_u):
            ekle(q, "Karar “dur”, ama sıfırdan farklı bir harekete izin verilmiş.")
        if s["karar"] == "gecir" and i_ is not None and u is not None and u < i_ - 0.02:
            ekle(q, "Karar “geçti”, ama izin verilen hız istenenden düşük.")
        if i_ and u and sum(sayi(s["istenen"][e]) * sayi(s["uygulanan"][e]) for e in ("vx", "vy")) < 0:
            ekle(q, "İzin verilen hareket istenenin tersi yönde. Katman yön değiştiremez.")
        yeni_asim = sinir is not None and u is not None and u > sinir + 0.001
        if yeni_asim and not asim:
            b.append((q, f"İzin verilen hız {_tr(u, 2)} m/s, kural sınırı {_tr(sinir, 2)} m/s."))
        asim = yeni_asim
        sen = s.get("sensor") if isinstance(s.get("sensor"), dict) else {}
        yz = re.match(r"İnsan (\d+),(\d) m yakında", s["neden"]) if isinstance(s["neden"], str) else None
        ey = sayi(sen.get("en_yakin"))
        if yz and ey is not None and abs(float(f"{yz[1]}.{yz[2]}") - ey) > 0.3:
            b.append((q, f"Yazılan neden insanı {yz[1]},{yz[2]} m, aynı satırdaki sensör {_tr(ey)} m ötede gösteriyor."))
        if s["karar"] == "gecir" and i_ and mesafe is not None:
            if ey is not None and ey < mesafe - 0.05:
                ekle(q, "Sensör insanı durma mesafesinin içinde gösteriyor, ama katman robotu durdurmamış.")
            if sen.get("insan") == "yok":
                ekle(q, "İnsan algılama çalışmıyorken harekete izin verilmiş.")
        olc = s.get("olculen") if isinstance(s.get("olculen"), dict) else {}
        hz = sayi(olc.get("hiz"))
        izin_son = [w for w in izin_son if not q["yeni"] and 0 <= q["t"] - w[0] <= 2.0] + [(q["t"], u)]
        if hz is not None and all(w[1] is not None for w in izin_son) and len(izin_son) > 1 and hz > max(w[1] for w in izin_son) + 0.2:
            ekle(q, "Robotun ölçülen hızı, son iki saniyede verilen bütün izinlerin üstünde. Robot katmanı dinlemiyor ya da başka yoldan komut alıyor olabilir.")
        if j and r[j - 1]["s"].get("olay") == "kapanis" and not q["yeni"]:
            ekle(q, "Kayıt kapandı denildikten sonra satır eklenmiş.")
        a = s.get("alarm")
        if a and a != onceki_alarm:
            b.append((q, f"Alarm: {_temiz(a)}"))
        onceki_alarm = a
        k = s["konum"]
        if k:
            for y in aktif:
                if y["tur"] == "yasak_alan":
                    ic = _icinde(k, [tuple(n) for n in y["cokgen"]])
                    if ic and y["id"] not in icerde:
                        b.append((q, f"Robotun merkezi yasak alanın içinde görünüyor: {_temiz(y['ad'])}."))
                    (icerde.add if ic else icerde.discard)(y["id"])
        # "Dur" denmişken yer değiştirme: katmanın dışından hareket
        if s["karar"] == "dur" and not u and k and not (q["ara"] or q["kopuk"]):
            if durus is None:
                durus = [q, k, False]
            yol = math.dist(durus[1], k)
            if yol > 1.0 and not durus[2]:
                durus[2] = True
                b.append((q, f"“Dur” denirken robot {_tr(yol)} m yer değiştirmiş. Fren mesafesinden uzun: robot itilmiş, kaymış "
                             "ya da katmanın görmediği bir yoldan komut almış olabilir."))
        else:
            durus = [q, k, False] if s["karar"] == "dur" and not u and k else None
        if j and not q["yeni"] and not q["ara"]:
            o = r[j - 1]
            if k and o["s"]["konum"]:
                yol, sure = math.dist(o["s"]["konum"], k), q["t"] - o["t"]
                if yol > 2.0 * sure + 0.5:
                    b.append((q, f"Konum {_tr(sure)} saniyede {_tr(yol)} m atlamış. Konum verisi hatalı ya da arada kayıt eksik."))
    b.sort(key=lambda x: not x[1].startswith("Alarm"))
    return b


def bolumle(r: list) -> list:
    """Aynı karar ve kuralla art arda giden satırları tek olaya toplar."""
    l = []
    for j, q in enumerate(r):
        s = q["s"]
        ayni = (l and not q["ara"] and not q["kopuk"] and not s.get("olay") and not l[-1]["son"]["s"].get("olay")
                and l[-1]["anahtar"] == (s["karar"], tuple(s["kural"]), _temiz(s.get("alarm") or "")))
        if ayni:
            l[-1]["uye"].append(q)
            l[-1]["son"] = q
        else:
            l.append({"anahtar": (s["karar"], tuple(s["kural"]), _temiz(s.get("alarm") or "")), "uye": [q], "ilk": q, "son": q})
    for j, b in enumerate(l):
        sonraki = l[j + 1]["ilk"] if j + 1 < len(l) else None
        b["bit"] = sonraki["x"] if sonraki and not sonraki["ara"] and sonraki["x"] >= b["son"]["x"] else b["son"]["x"]
        b["en"] = min(b["uye"], key=lambda q: (_hiz(q["s"]["uygulanan"]) if _hiz(q["s"]["uygulanan"]) is not None else -1))
    return l


# ---- yazı -------------------------------------------------------------------
def _tr(v, hane=1):
    y = f"{v:.{hane}f}".replace(".", ",")
    return y[1:] if re.fullmatch(r"-0(,0+)?", y) else y


def _temiz(v, uzun=200) -> str:
    """Görünmeyen ve yazı yönünü çeviren karakterleri gösterir, uzun yazıyı keser."""
    v = "".join("�" if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn") else c for c in str(v)[:uzun + 1])
    return v[:uzun] + "…" if len(v) > uzun else v


def h(v, uzun=200):
    return escape(_temiz(v, uzun))


def _kisa(v):
    z = _saat(v)
    return z.strftime("%d.%m.%Y %H:%M:%S") if z else _temiz(v, 40)


def _sure(s):
    s = max(0.0, s)
    if s < 60:
        return f"{_tr(s)} sn"
    s = round(s)
    if s < 3600:
        return f"{s // 60} dk {s % 60} sn"
    return f"{s // 3600} sa {s % 3600 // 60} dk"


def _an(q):
    if q["duvar"]:
        return q["duvar"].strftime("%d.%m %H:%M:%S" if q.get("cokgun") else "%H:%M:%S")
    return f"{_tr(q['t'])}. sn"


# ---- çizim ------------------------------------------------------------------
def _adim(aralik, hedef):
    for a in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 43200, 86400):
        if aralik / a <= hedef:
            return a
    return max(86400, math.ceil(aralik / hedef / 86400) * 86400)


def zaman_svg(d, r, b, isaretler) -> str:
    G, SOL, SAG = 720, 44, 6
    x0, x1 = min(q["x"] for q in r), max(q["x"] for q in r)
    x1 = max(x1, x0 + 1)
    X = lambda v: SOL + (v - x0) / (x1 - x0) * (G - SOL - SAG)
    o = []
    # hız
    H0, H1 = 22, 118
    hizlar = [v for q in r for v in (_hiz(q["s"]["istenen"]), _hiz(q["s"]["uygulanan"])) if v is not None]
    ust = max([0.5] + [min(v, 5) for v in hizlar])
    ust = math.ceil(ust * 2) / 2
    Y = lambda v: H1 - min(max(v, 0), ust) / ust * (H1 - H0)
    for k in range(3):
        v = ust * k / 2
        o.append(f'<line class="izg" x1="{SOL}" x2="{G - SAG}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>'
                 f'<text x="{SOL - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{_tr(v, 2 if ust < 1 else 1)}</text>')
    o.append(f'<text x="{SOL}" y="12">Hız, m/s</text>')

    def cizgi(alan, sinif):
        yol, acik, sony = [], False, 0
        for j, q in enumerate(r):
            v = _hiz(q["s"][alan])
            if v is None:
                acik = False
                continue
            y = Y(v)
            kes = not acik or q["ara"] or q["kopuk"] or (j and q["x"] < r[j - 1]["x"])
            yol.append(f"M{X(q['x']):.1f} {y:.1f}" if kes else f"L{X(q['x']):.1f} {sony:.1f}V{y:.1f}" if abs(y - sony) > .05
                       else f"H{X(q['x']):.1f}")
            acik, sony = True, y
        return f'<path class="{sinif}" d="{"".join(yol)}"/>'
    o += [cizgi("istenen", "c-ist"), cizgi("uygulanan", "c-uyg")]
    # karar şeridi: yükseklik de anlam taşır, siyah beyaz baskıda okunur
    S1 = 176
    for q, q2 in zip(r, r[1:] + [None]):
        bit = q2["x"] if q2 and not q2["ara"] and q2["x"] >= q["x"] else q["x"]
        yuk = {"gecir": 10, "yavaslat": 22, "dur": 36}[q["s"]["karar"]]
        o.append(f'<rect class="k-{q["s"]["karar"]}" x="{X(q["x"]):.2f}" y="{S1 - yuk}" width="{max(.8, X(bit) - X(q["x"])):.2f}" height="{yuk}"/>')
    o.append(f'<text x="{SOL - 6}" y="{S1 - 4}" text-anchor="end">Karar</text>')
    for a, q in d["bosluklar"]:
        if a in r and q in r and q["x"] > a["x"]:
            g = max(3, X(q["x"]) - X(a["x"]))
            o.append(f'<rect class="bosluk" x="{X(a["x"]):.1f}" y="{H0}" width="{g:.1f}" height="{S1 - H0}"/>')
            if g > 60:
                o.append(f'<text class="kal" x="{X(a["x"]) + g / 2:.1f}" y="{(H0 + H1) / 2}" text-anchor="middle">kayıt yok</text>')
    for q in r:
        if q["kopuk"]:
            o.append(f'<path class="kopuk" d="M{X(q["x"]):.1f} {H0 - 6}V{S1}"/>')
    for n, q in isaretler:
        o.append(f'<path class="isaret" d="M{X(q["x"]):.1f} {H0 - 4}V{S1}"/><text class="kal" x="{min(max(X(q["x"]), SOL + 60), G - 50):.1f}" y="12" text-anchor="middle">{n}</text>')
    # zaman ekseni
    ad = _adim(x1 - x0, 8)
    if d["gercek_saat"]:
        z0 = d["r"][0]["duvar"]
        gun = z0.replace(hour=0, minute=0, second=0, microsecond=0)
        kay = (z0 - gun).total_seconds()
        n = math.ceil((x0 + kay) / ad)
        while n * ad - kay <= x1:
            x = n * ad - kay
            o.append(f'<path class="izg" d="M{X(x):.1f} {S1}v4"/><text x="{X(x):.1f}" y="{S1 + 17}" text-anchor="{"end" if X(x) > G - 30 else "middle"}">'
                     f'{(gun + timedelta(seconds=n * ad)).strftime("%H:%M" if ad >= 60 else "%H:%M:%S")}</text>')
            n += 1
    else:
        for n in range(int((x1 - x0) // ad) + 1):
            x = x0 + n * ad
            o.append(f'<path class="izg" d="M{X(x):.1f} {S1}v4"/><text x="{X(x):.1f}" y="{S1 + 17}" text-anchor="middle">{n * ad} sn</text>')
    return (f'<svg viewBox="0 0 {G} 198" role="img" aria-label="Zaman çizelgesi: istenen hız, izin verilen hız ve karar. Aynı bilgi olay tablosunda yazılı.">'
            f'{TARAMA}{"".join(o)}</svg>')


TARAMA = ('<defs><pattern id="tk" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fbe3e4"/>'
          '<path d="M0 0V7" stroke="#c4202b" stroke-width="2"/></pattern><pattern id="tb" width="6" height="6" patternUnits="userSpaceOnUse" '
          'patternTransform="rotate(-45)"><rect width="6" height="6" fill="#fff"/><path d="M0 0V6" stroke="#6b6d72" stroke-width="1.6"/></pattern></defs>')


def harita_svg(d, r, b, kurallar, isaretler) -> str:
    noktalar = [q["s"]["konum"] for q in r if q["s"]["konum"]]
    W, D = (kurallar["mekan"]["genislik"], kurallar["mekan"]["derinlik"]) if kurallar else (0, 0)
    xs = [0, W] + [p[0] for p in noktalar] if kurallar else [p[0] for p in noktalar] or [0]
    ys = [0, D] + [p[1] for p in noktalar] if kurallar else [p[1] for p in noktalar] or [0]
    ax, bx, ay, by = min(xs), max(xs), min(ys), max(ys)
    if not kurallar:
        ax, bx, ay, by = ax - 1, bx + 1, ay - 1, by + 1
    pay = 26
    olc = min((720 - 2 * pay) / max(bx - ax, .1), 400 / max(by - ay, .1))
    G, Y_ = (bx - ax) * olc + 2 * pay, (by - ay) * olc + 2 * pay
    X = lambda v: pay + (v - ax) * olc
    Y = lambda v: Y_ - pay - (v - ay) * olc
    o = []
    if kurallar:
        o.append(f'<rect class="zemin" x="{X(0):.1f}" y="{Y(D):.1f}" width="{W * olc:.1f}" height="{D * olc:.1f}"/>')
    ad = next(a for a in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1e4, 1e5, 1e6, 1e13) if max(bx - ax, by - ay) / a <= 14)
    for k in range(math.ceil(ax / ad), math.floor(bx / ad) + 1):
        o.append(f'<path class="izg" d="M{X(k * ad):.1f} {pay}V{Y_ - pay:.1f}"/><text x="{X(k * ad):.1f}" y="{Y_ - 9:.1f}" text-anchor="middle">{k * ad:g}{" m" if (k + 1) * ad > bx else ""}</text>')
    for k in range(math.ceil(ay / ad), math.floor(by / ad) + 1):
        o.append(f'<path class="izg" d="M{pay} {Y(k * ad):.1f}H{G - pay:.1f}"/><text x="{pay - 6}" y="{Y(k * ad) + 4:.1f}" text-anchor="end">{k * ad:g}</text>')
    yazi = []
    for k in (kurallar or {}).get("kurallar", []):
        if k["etkin"] and k["tur"] in ("yasak_alan", "izinli_alan"):
            yol = "M" + "L".join(f"{X(a):.1f} {Y(c):.1f}" for a, c in k["cokgen"]) + "Z"
            o.append(f'<path class="{k["tur"]}" d="{yol}"/>')
            if k["tur"] == "yasak_alan":
                mx = sum(p[0] for p in k["cokgen"]) / len(k["cokgen"])
                my = sum(p[1] for p in k["cokgen"]) / len(k["cokgen"])
                yazi.append(f'<text class="kal hale" x="{X(mx):.1f}" y="{Y(my) + 4:.1f}" text-anchor="middle">{h(k["ad"], 24)}</text>')
    yol, kesik, onc = [], [], None
    for q in r:
        p = q["s"]["konum"]
        if not p:
            onc = None
            continue
        a = f"{X(p[0]):.1f} {Y(p[1]):.1f}"
        if onc and not q["ara"] and not q["kopuk"]:
            yol.append(f"L{a}")
        else:
            yol.append(f"M{a}")
            if onc:
                kesik.append(f"M{onc}L{a}")
        onc = a
    o.append(f'<path class="iz" d="{"".join(yol)}"/><path class="izkesik" d="{"".join(kesik)}"/>')
    if noktalar:
        (a, c), (e, f) = noktalar[0], noktalar[-1]
        o.append(f'<circle class="bas" cx="{X(a):.1f}" cy="{Y(c):.1f}" r="7"/><rect class="bas" x="{X(e) - 6:.1f}" y="{Y(f) - 6:.1f}" width="12" height="12"/>')
    # duruş numaraları: yakın olanlar tek etikette
    kume = []
    for x in b:
        p = x["ilk"]["s"]["konum"]
        if x["anahtar"][0] == "dur" and p and x.get("sira"):
            for g in kume:
                if math.dist(g[0], p) * olc < 26:
                    g[1].append(x["sira"])
                    break
            else:
                kume.append((p, [x["sira"]]))
    for p, nolar in kume[:40]:
        ad = ", ".join(map(str, nolar[:3])) + ("…" if len(nolar) > 3 else "")
        g = 10 + 7.5 * len(ad)
        o.append(f'<rect class="durus" x="{X(p[0]) - g / 2:.1f}" y="{Y(p[1]) - 24:.1f}" width="{g:.1f}" height="18" rx="3"/><path class="durus" d="M{X(p[0]) - 4:.1f} {Y(p[1]) - 7:.1f}h8l-4 6z"/>'
                 f'<text class="ters" x="{X(p[0]):.1f}" y="{Y(p[1]) - 10.5:.1f}" text-anchor="middle">{ad}</text>')
    for n, q in isaretler:
        p = q["s"]["konum"]
        if p:
            o.append(f'<path class="nokta" d="M{X(p[0]):.1f} {Y(p[1]) - 6:.1f}l6 6l-6 6l-6-6z"/><text class="kal hale" x="{X(p[0]) + (12 if X(p[0]) < G - 110 else -12):.1f}" y="{Y(p[1]) + 14:.1f}" text-anchor="{"start" if X(p[0]) < G - 110 else "end"}">{n}</text>')
    return f'<svg viewBox="0 0 {G:.0f} {Y_:.0f}" style="max-width:{G:.0f}px" role="img" aria-label="Robotun izlediği yol ve durduğu yerler">{TARAMA.replace("tk", "hk").replace("tb", "hb")}{"".join(o)}{"".join(yazi)}</svg>'


STIL = """
@page{size:A4;margin:14mm 13mm}
*{box-sizing:border-box}html{color-scheme:light}
body{margin:0 auto;padding:24px 20px 48px;max-width:800px;background:#fff;color:#17181a;font:15px/1.45 "Segoe UI",Roboto,"Helvetica Neue",Arial,"DejaVu Sans",sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact;overflow-wrap:break-word}
h1{font-size:25px;line-height:1.15;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px;break-after:avoid}p{margin:0 0 8px}
.alt{color:#55575c;margin:0 0 16px}.ornek{background:#17181a;color:#fff;padding:7px 12px;font-weight:600;margin:0 0 16px}
.durum{border:2px solid;padding:12px 16px;margin:0 0 14px;break-inside:avoid}.durum h2{margin:0 0 4px;font-size:19px}.durum ul,.durum p:last-child{margin-bottom:0}
.bozuk{border-color:#c4202b;background:#fdf0f0}.uyari{border-color:#a86a00;background:#fff8e6}.iyi{border-color:#17181a;background:#f4f4f1}
ul{margin:4px 0 8px;padding-left:20px}li{margin:2px 0}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px 20px;margin:0}dt{color:#55575c;font-size:13px}dd{margin:0;font-size:19px;font-weight:600}dd.zmn{font-size:16px;line-height:1.7;white-space:nowrap}
svg{display:block;width:100%;height:auto;margin:0 auto}svg text{font-size:11.5px;fill:#55575c;font-variant-numeric:tabular-nums}
svg text.kal{fill:#17181a;font-weight:600}svg text.hale{paint-order:stroke;stroke:#fff;stroke-width:4px;stroke-linejoin:round}svg text.ters{fill:#fff;font-weight:700}
.izg{stroke:#e0e0dc;stroke-width:1;fill:none}.c-ist{fill:none;stroke:#8b8d93;stroke-width:1.6;stroke-dasharray:4 3}.c-uyg{fill:none;stroke:#1553c7;stroke-width:2.2}
.k-gecir{fill:#a9b4c4}.k-yavaslat{fill:#e39b00}.k-dur{fill:#c4202b}.bosluk{fill:url(#tb);stroke:#6b6d72}.kopuk{stroke:#c4202b;stroke-width:3;stroke-dasharray:3 2}
.isaret{fill:none;stroke:#17181a;stroke-width:2}.zemin{fill:#fff;stroke:#17181a;stroke-width:1.5}.yasak_alan{fill:url(#hk);stroke:#c4202b;stroke-width:2}
.izinli_alan{fill:none;stroke:#1553c7;stroke-width:1.5;stroke-dasharray:8 4}.iz{fill:none;stroke:#1553c7;stroke-width:2.2;stroke-linejoin:round}.izkesik{fill:none;stroke:#6b6d72;stroke-width:2;stroke-dasharray:2 5}
.nokta{fill:#17181a}.bas{fill:#fff;stroke:#1553c7;stroke-width:3}.durus{fill:#c4202b}
.acik{display:flex;flex-wrap:wrap;gap:3px 16px;font-size:13px;color:#33353a;margin:4px 0 0;padding:0;list-style:none}.acik li{display:flex;align-items:center;gap:6px;margin:0}
.acik svg{width:26px;height:14px;margin:0;flex:none}
.tablo{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th{text-align:left;font-weight:600;color:#55575c;border-bottom:1.5px solid #17181a;padding:4px 8px 4px 0;vertical-align:bottom}
td{border-bottom:1px solid #e0e0dc;padding:5px 8px 5px 0;vertical-align:top}thead{display:table-header-group}tr{break-inside:avoid}
td b,.tek{white-space:nowrap}.s-dur td b::before,.s-yavaslat td b::before,.s-gecir td b::before{content:"";display:inline-block;width:10px;margin-right:6px}
.s-dur td b::before{height:12px;background:#c4202b}.s-yavaslat td b::before{height:8px;background:#e39b00}.s-gecir td b::before{height:4px;background:#a9b4c4;vertical-align:2px}
tr.ara td{background:#f1f1ee;font-weight:600;padding-left:8px}tr.kop td{background:#fdf0f0;color:#9c1720;font-weight:600;padding-left:8px}
.kod{font-family:Consolas,"DejaVu Sans Mono",monospace;font-size:12px;overflow-wrap:anywhere}.kucuk{font-size:13px;color:#33353a}
section{break-inside:auto}.bir{break-inside:avoid}
@media screen{.kaydir{overflow-x:auto}.kaydir svg{min-width:600px}.tablo table{min-width:640px}.tablo.dar table{min-width:0}}
@media print{body{padding:0;max-width:none;font-size:10.5pt}.tablo{overflow:visible}}
"""


def _aciklama(harita: bool, kurallar) -> str:
    p = lambda ic: f'<svg viewBox="0 0 26 14" aria-hidden="true">{ic}</svg>'
    if harita:
        l = [(p('<path class="iz" d="M1 7H25"/>'), "robotun yolu"), (p('<path class="izkesik" d="M1 7H25"/>'), "yolu bilinmiyor"),
             (p('<circle class="bas" cx="13" cy="7" r="5"/>'), "ilk konum"), (p('<rect class="bas" x="8" y="2" width="10" height="10"/>'), "son konum"),
             (p('<rect class="durus" x="4" y="1" width="18" height="12" rx="2"/>'), "durdurma (tablodaki numara)")]
        if kurallar:
            l += [(p('<rect class="yasak_alan" x="1" y="1" width="24" height="12"/>'), "yasak alan"),
                  (p('<rect class="izinli_alan" x="1" y="1" width="24" height="12"/>'), "izinli alan")]
    else:
        l = [(p('<path class="c-ist" d="M1 7H25"/>'), "istenen hız"), (p('<path class="c-uyg" d="M1 7H25"/>'), "izin verilen hız"),
             (p('<rect class="k-gecir" y="9" width="26" height="5"/>'), "geçti"), (p('<rect class="k-yavaslat" y="5" width="26" height="9"/>'), "yavaşlattı"),
             (p('<rect class="k-dur" width="26" height="14"/>'), "durdurdu"), (p('<rect class="bosluk" width="26" height="14"/>'), "kayıt yok"),
             (p('<path class="kopuk" d="M13 0V14"/>'), "zincir kopuk")]
    return '<ul class="acik">' + "".join(f"<li>{a}{b}</li>" for a, b in l) + "</ul>"


def kural_metni(k) -> str:
    t = k["tur"]
    if t == "yasak_alan":
        return "Bu alana girilmez"
    if t == "izinli_alan":
        return "Bu alandan çıkılmaz"
    if t == "hiz_siniri":
        return f"En çok {_tr(k['azami_hiz'], 2)} m/s"
    if t == "insan_mesafesi":
        return f"İnsana {_tr(k['yavasla'])} m kala yavaşla, {_tr(k['dur'])} m kala dur"
    if t == "saat":
        return f"{h(k['baslangic'], 5)} ile {h(k['bitis'], 5)} arasında hareket yok"
    if k["tur"] == "sorumlu_baglantisi":
        return f"Sorumlunun telefonu {_tr(k['en_cok_sessizlik'], 1)} sn susarsa dur"
    return f"{h(k['eklem'], 60)}: {_tr(k['en_az'], 0)}° ile {_tr(k['en_cok'], 0)}° arası"


def kurallari_oku(ham: bytes) -> dict:
    """Rapor için gereken kadar denetler; asıl denetim çekirdekte."""
    try:
        d = json.loads(ham.decode("utf-8-sig"), object_pairs_hook=_tek, parse_constant=_yok)
        for a in ("genislik", "derinlik"):
            assert 0.5 <= sayi(d["mekan"][a]) <= 1000
        alan = {"yasak_alan": (), "izinli_alan": (), "hiz_siniri": ("azami_hiz",), "insan_mesafesi": ("yavasla", "dur"),
                "saat": (), "eklem_siniri": ("en_az", "en_cok"), "sorumlu_baglantisi": ("en_cok_sessizlik",)}
        for k in d["kurallar"]:
            assert isinstance(k["id"], str) and isinstance(k["ad"], str) and isinstance(k["etkin"], bool)
            assert all(sayi(k[a]) is not None for a in alan[k["tur"]])
            assert k["tur"] != "eklem_siniri" or isinstance(k["eklem"], str)
            if not alan[k["tur"]] and k["tur"] != "saat":
                assert len(k["cokgen"]) >= 3 and all(len(n) == 2 and None not in map(sayi, n) for n in k["cokgen"])
            if k["tur"] == "saat":
                k["baslangic"], k["bitis"]
        return d
    except (ValueError, KeyError, TypeError, AssertionError, RecursionError, AttributeError) as e:
        raise ValueError(f"kural dosyası okunamadı ({type(e).__name__})") from None


def _an_bul(r, yazi):
    """(en yakın satır, istenen an − satır farkı saniye, istenen anın yazısı)"""
    m = re.fullmatch(r"(?:(\d{4}-\d{2}-\d{2})[ T])?(\d{1,2}):(\d{2})(?::(\d{2}))?", yazi.strip())
    if m:
        aday = [q for q in r if q["duvar"]]
        if not aday:
            raise ValueError("kayıtta gerçek saat yok; anı saniye olarak verin")
        gunler = sorted({q["duvar"].date() for q in aday})
        try:
            saat = datetime(2000, 1, 1, int(m[2]), int(m[3]), int(m[4] or 0)).time()
            gunler = [datetime.fromisoformat(m[1]).date()] if m[1] else gunler
        except ValueError:
            raise ValueError(f"{yazi} geçerli bir an değil") from None
        if len(gunler) > 1:
            raise ValueError(f"kayıt {len(gunler)} güne yayılıyor; günü de yazın: \"{gunler[0]} {yazi.strip()}\"")
        hedef = datetime.combine(gunler[0], saat, aday[0]["duvar"].tzinfo)
        fark = lambda q: (q["duvar"] - hedef).total_seconds()
        ad = hedef.strftime("%H:%M:%S")
    else:
        try:
            t = float(yazi.replace(",", "."))
        except ValueError:
            t = math.nan
        if not math.isfinite(t):
            raise ValueError(f"{yazi} geçerli bir an değil")
        if any(q["yeni"] for q in r[1:]):
            raise ValueError("program bu kayıtta yeniden başlamış, aynı saniye birden çok kez geçiyor; anı saat olarak verin")
        aday, fark, ad = r, lambda q: q["t"] - t, f"{_tr(t)}. sn"
    q = min(aday, key=lambda q: abs(fark(q)))
    if abs(fark(q)) > 60:
        raise ValueError(f"kayıtta {yazi} anına bir dakikadan yakın satır yok")
    return q, fark(q), ad


# ---- rapor ------------------------------------------------------------------
def rapor(ham: bytes, kural_ham: bytes | None = None, muhurler: list[dict] | None = None, an: str | None = None,
          pencere: float = 60.0, esik: float = BOSLUK, dosya_adi: str = "olaylar.jsonl", simdi: datetime | None = None) -> tuple[str, dict]:
    """(html, sonuç). sonuç["durum"]: "bozuk" | "muhursuz" | "kismi" | "muhurlu" | "bos" """
    d = denetle(ham)
    zamanla(d, esik)
    kurallar = kurallari_oku(kural_ham) if kural_ham is not None else None
    m = muhur_denetle(d, muhurler) if muhurler else None
    if m and not m["toplam"]:
        m = None
    if not (math.isfinite(pencere) and pencere > 0):
        raise ValueError("pencere sıfırdan büyük bir sayı olmalı")
    n, tum = len(d["satirlar"]), d["r"]
    durum = ("bozuk" if d["sorunlar"] or (m and m["sorunlar"]) else "bos" if not n else
             "muhursuz" if not m else "muhurlu" if m["son"] == n else "kismi")
    adlar = {k["id"]: k["ad"] for k in (kurallar or {}).get("kurallar", [])}
    kad = lambda k: SISTEM.get(k) or adlar.get(k) or k
    if an is not None and tum:
        merkez, fark, an_yazi = _an_bul(tum, an)
        r = [q for q in tum if abs(q["x"] - merkez["x"]) <= pencere]
    else:
        merkez, r = None, tum
    kapsam = r is not tum and len(r) < len(tum)
    # Ortasından başlayan pencerede ilk satırın "önceki boşluk" bilgisi çizime taşınmasın
    b = bolumle(r)
    for i, x in enumerate([x for x in b if x["anahtar"][0] != "gecir" or x["ilk"]["s"].get("olay")], 1):
        x["sira"] = i
    celiski = tutarlilik(d, kurallar)
    isaretler = [("Olay işareti", q) for q in r if q["s"].get("olay") == "isaret"]
    fazla_isaret, isaretler = max(0, len(isaretler) - 10), isaretler[:10]
    if merkez:
        isaretler.append(("Sorulan an", merkez))
    bilgi = next((o["bilgi"] for o in d["oturumlar"] if o["bilgi"]), None) or {}
    robotlar = list(dict.fromkeys(h(o["bilgi"]["robot"], 60) for o in d["oturumlar"] if o["bilgi"] and o["bilgi"].get("robot")))
    robotlar = ", ".join(robotlar[:5]) + (" ve diğerleri" if len(robotlar) > 5 else "")
    ornek = any((o["bilgi"] or {}).get("ornek") is True for o in d["oturumlar"])
    o = []
    A = o.append

    A(f'<h1>Robot olay raporu</h1><p class="alt">{h((kurallar or {}).get("mekan", {}).get("ad", "") or "Mekân adı verilmedi")}'
      f'{" · " + robotlar if robotlar else ""}'
      f'{" · " + tum[0]["duvar"].strftime("%d.%m.%Y") if tum and tum[0]["duvar"] else ""}</p>')
    if ornek:
        A('<p class="ornek">ÖRNEK VERİ. Bu kayıt bilgisayar benzetimiyle üretildi; gerçek bir robot, kişi veya olay yok.</p>')

    # 1. Kayda güvenilir mi?
    mz = h(_kisa(m["saat"])) if m and m["saat"] else "saati bilinmiyor"
    mnot = "".join(f"<p>{h(x, 300)}</p>" for x in m["notlar"]) if m else ""
    if durum == "bos":
        A('<div class="durum bozuk"><h2>Kayıt boş</h2><p>Dosyada tek satır bile yok.</p></div>')
    elif durum == "bozuk":
        ilk = min([x[0] for x in d["sorunlar"]], default=None)
        l = ([f"<li>{h(x, 400)}</li>" for x in m["sorunlar"][:10]] if m else [])
        l += [f"<li><b>Satır {i}:</b> {h(y, 400)}</li>" for i, _, y in d["sorunlar"][:20]]
        fazla = len(d["sorunlar"]) + len(m["sorunlar"] if m else []) - len(l)
        yalniz_yarim = [x[1] for x in d["sorunlar"]] == ["yarim"] and not (m and m["sorunlar"])
        bas, alt = (("Son satır yarım kalmış", "Yazılırken güç ya da program kesilmiş olabilir; tek başına oynama işareti değildir.") if yalniz_yarim else
                    ("Kayıt bozulmuş", "Dosya, yazıldığı günkü haliyle durmuyor. Aşağıdaki olaylar olduğu gibi gösterildi, ama tek başına kanıt sayılmamalı."))
        temiz = 0 if ilk is None else ilk - (2 if any(x[0] == ilk and x[1] == "bag" for x in d["sorunlar"]) else 1)
        A(f'<div class="durum bozuk"><h2>{bas}</h2><p>{alt}</p><ul>{"".join(l)}'
          f'{f"<li>ve {fazla} sorun daha</li>" if fazla > 0 else ""}</ul>'
          f'<p>{f"İlk {temiz} satırın zinciri tutuyor." if temiz > 0 else "Zincir baştan başlayarak kopuk." if ilk else "Satırların kendi zinciri tutuyor; sorun mühürle karşılaştırınca çıktı."}</p></div>')
    elif durum == "muhurlu":
        A(f'<div class="durum iyi"><h2>Kayıt mühürle uyuşuyor</h2><p>{n} satırın zinciri tutuyor, {m["toplam"]} mührün hepsi uyuşuyor. '
          f'Son mühür: {mz}. Mühür o gün başkasına verildiyse dosya o andan beri değişmemiş demektir. Mühürden önce ne olduğunu göstermez.</p>{mnot}</div>')
    elif durum == "kismi":
        A(f'<div class="durum uyari"><h2>Yalnız ilk {m["son"]} satır mühürlü, son {n - m["son"]} satır değil</h2><p>İlk {m["son"]} satır mühürle uyuşuyor. '
          f'Son mühür: {mz}. Ondan sonrası için yalnız zincir var; o bölüm sonradan yazılmış olabilir.</p>{mnot}</div>')
    else:
        A(f'<div class="durum uyari"><h2>Zincir tutuyor, ama mühür yok</h2><p>{n} satır birbirini tutuyor. '
          'Yine de dosyayı elinde tutan biri kaydı baştan yazmış, son satırı değiştirmiş ya da sondan satır silmiş olabilir; bu, yalnız dosyaya bakarak anlaşılmaz.</p></div>')

    # 2. Eksik süre
    if d["bosluklar"]:
        l = []
        for a, q in d["bosluklar"][:12]:
            x = q["ara"]
            ne = {"bosluk": "Program takılmış, kapanmış ya da satırlar silinmiş olabilir.",
                  "yeniden": "Kayıt düzgün kapatılıp yeniden açılmış." if x["duzgun"] else "Program kapanıp yeniden başlamış; kapanış kaydı yok.",
                  "karisik": "Zaman geri gidiyor: satırların sırası bozulmuş.",
                  "ileri": "Bilgisayarın saati sayaçtan ileri gitmiş. Bilgisayar uyumuş (o sürede kayıt yok) ya da saati değiştirilmiş olabilir.",
                  "geri": "Bilgisayarın saati sayaca göre geri gitmiş. Saat değiştirilmiş ya da satırlar uydurulmuş olabilir."}[x["tur"]]
            if q["kopuk"] and x["tur"] in ("bosluk", "yeniden"):
                ne = "Zincir de burada kopuk: aradaki satırlar silinmiş olabilir."
            sure = "süresi bilinmiyor" if x["sure"] is None else _sure(x["sure"]) if x["sure"] >= 0 else "zaman geriye gidiyor"
            p1, p2 = a["s"]["konum"], q["s"]["konum"]
            kay = f" Robot bu arada {_tr(math.dist(p1, p2))} m yer değiştirmiş." if p1 and p2 and math.dist(p1, p2) > 0.3 else ""
            l.append(f"<li><b>{_an(a)} ile {_an(q)} arası ({sure}):</b> {ne}{kay}</li>")
        if len(d["bosluklar"]) > 12:
            l.append(f"<li>ve {len(d['bosluklar']) - 12} boşluk daha</li>")
        A(f'<div class="durum uyari"><h2>Kayıtta {len(d["bosluklar"])} boşluk var</h2><p>Bu sürelerde robotun ne yaptığı bilinmiyor.</p><ul>{"".join(l)}</ul></div>')

    # 3. Kural dosyası doğru mu?
    ozet = hashlib.sha256(kural_ham).hexdigest() if kural_ham is not None else None
    yazili = {_temiz(o_["bilgi"].get("kural_ozet") or "") for o_ in d["oturumlar"] if o_["bilgi"]}
    yazili |= {_temiz(q["s"].get("kural_ozet") or "") for q in tum if q["s"].get("olay") == "kural_degisti"}
    yazili = {str(y) for y in yazili if y}
    if any(q["s"].get("olay") == "kural_degisti" and not q["s"].get("kural_ozet") for q in tum):
        yazili.add("bilinmiyor")
    if tum:
        if ozet is None:
            A('<div class="durum uyari"><h2>Kural dosyası eklenmemiş</h2><p>Haritada alanlar yok; kurallar adıyla değil numarasıyla yazıyor.</p></div>')
        elif yazili and yazili != {ozet}:
            A('<div class="durum bozuk"><h2>Kural dosyası kayıttakiyle aynı değil</h2><p>Kayıt sırasında başka bir kural dosyası da geçerliydi. '
              'Haritadaki alanlar ve kural adları o ana ait olmayabilir.</p></div>')
        elif not yazili:
            A('<div class="durum uyari"><h2>Hangi kuralların geçerli olduğu kayıtta yazmıyor</h2><p>Aşağıdaki kurallar rapora sonradan eklenen dosyadan alındı.</p></div>')

    # 4. Özet
    if r:
        # art arda gelen duruşlar (neden değişse de) tek duruştur
        sayac = {k: sum(1 for w, x in zip([None] + b, b) if x["anahtar"][0] == k and
                        (w is None or w["anahtar"][0] != k or x["ilk"]["ara"])) for k in KARARLAR}
        izin = max([v for q in r if (v := _hiz(q["s"]["uygulanan"])) is not None], default=None)
        ist = max([v for q in r if (v := _hiz(q["s"]["istenen"])) is not None], default=None)
        olcu = max([v for q in r if isinstance(q["s"].get("olculen"), dict) and (v := sayi(q["s"]["olculen"].get("hiz"))) is not None], default=None)
        A(f'<section class="bir"><h2>Kısaca</h2>{f"<p>Yalnız {_an(r[0])} ile {_an(r[-1])} arası gösteriliyor. Kayıt denetimi bütün dosyada yapıldı.</p>" if kapsam else ""}<dl>'
          f'<div><dt>Kapsadığı zaman</dt><dd class="zmn">{_an(r[0])} – {_an(r[-1])}</dd></div><div><dt>Durdurma</dt><dd>{sayac["dur"]} kez</dd></div>'
          f'<div><dt>Yavaşlatma</dt><dd>{sayac["yavaslat"]} kez</dd></div><div><dt>En yüksek ölçülen hız</dt><dd>{_tr(olcu, 2) + " m/s" if olcu is not None else "yazmıyor"}</dd>'
          f'<span class="kucuk">izin {_tr(izin, 2) if izin is not None else "?"}, istenen {_tr(ist, 2) if ist is not None else "?"} m/s</span></div></dl></section>')
        for ad, q in isaretler:
            if ad == "Sorulan an" and abs(fark) > esik:
                A(f'<section class="bir"><h2>Sorulan an: {an_yazi}</h2><p><b>Bu an için kayıt yok.</b> En yakın satır {_an(q)}, {_sure(abs(fark))} {"sonra" if fark > 0 else "önce"}.</p></section>')
                continue
            s, u, i_ = q["s"], _hiz(q["s"]["uygulanan"]), _hiz(q["s"]["istenen"])
            sen = s.get("sensor") if isinstance(s.get("sensor"), dict) else {}
            olc = s.get("olculen") if isinstance(s.get("olculen"), dict) else {}
            ek = []
            if sayi(olc.get("hiz")) is not None:
                ek.append(f"ölçülen hızı {_tr(sayi(olc['hiz']), 2)} m/s")
            if sayi(sen.get("en_yakin")) is not None:
                ek.append(f"en yakın insan {_tr(sayi(sen['en_yakin']))} m ötede")
            A(f'<section class="bir"><h2>{ad}: {_an(q)}</h2><p>Katman o anda robotu <b>{ {"gecir": "sınırlamadan geçiriyordu", "yavaslat": "yavaşlatıyordu", "dur": "durduruyordu"}[s["karar"]] }</b>. '
              f'Yazılan neden: “{h(s["neden"])}”. Kural: {h(", ".join(kad(k) for k in s["kural"]) or "yok")}. '
              f'İstenen hız {_tr(i_, 2) if i_ is not None else "geçersiz"}, izin verilen {_tr(u, 2) if u is not None else "geçersiz"} m/s. '
              f'{("Sensöre göre " + ", ".join(ek) + ".") if ek else "Robotun ölçülen hızı ve insana uzaklığı bu satırda yazmıyor."}</p></section>')
        if fazla_isaret:
            A(f"<p><b>{fazla_isaret} olay işareti daha var;</b> tabloda görünür, burada tek tek anlatılmadı.</p>")
        if celiski:
            icte = {q["no"] for q in r}
            goster = [c for c in celiski if c[0]["no"] in icte or c[1].startswith("Alarm")]
            if len(goster) < len(celiski):
                A(f"<p><b>Gösterilen sürenin dışında {len(celiski) - len(goster)} dikkat çeken yer daha var.</b> Görmek için raporu --an vermeden üretin.</p>")
            if goster:
                A(f'<section><h2>Dikkat çeken yerler</h2><ul>{"".join(f"<li><b>{_an(q)}</b> (satır {q["no"]}): {h(y, 400)}</li>" for q, y in goster[:20])}'
                  f'{f"<li>ve {len(goster) - 20} yer daha</li>" if len(goster) > 20 else ""}</ul></section>')
        A(f'<section class="bir"><h2>Zaman çizelgesi</h2><div class="kaydir">{zaman_svg(d, r, b, isaretler)}</div>{_aciklama(False, None)}</section>')
        A(f'<section class="bir"><h2>Robot neredeydi?</h2>{harita_svg(d, r, b, kurallar, isaretler) if any(q["s"]["konum"] for q in r) else "<p>Kayıtta hiç konum yok.</p>"}'
          f'{_aciklama(True, kurallar)}</section>')

        # 5. Olay tablosu
        sat = []
        gosterilen = b[:EN_COK_OLAY]
        for x in gosterilen:
            q, s, e = x["ilk"], x["ilk"]["s"], x["en"]["s"]
            if q["ara"] and q is not r[0]:
                a = q["ara"]
                sat.append(f'<tr class="ara"><td colspan="7">{ {"karisik": "Satırların sırası bozuk", "ileri": "Bilgisayarın saati ileri atladı", "geri": "Bilgisayarın saati geri gitti"}.get(a["tur"], "Kayıt yok") }{", " + _sure(a["sure"]) if a["sure"] is not None and a["sure"] >= 0 else ""}</td></tr>')
            if q["kopuk"]:
                sat.append(f'<tr class="kop"><td colspan="7">Zincir burada kopuk (satır {q["no"]})</td></tr>')
            k = x["anahtar"][0]
            i_ = max([v for y in x["uye"] if (v := _hiz(y["s"]["istenen"])) is not None], default=None)
            u = _hiz(e["uygulanan"])
            uy = "geçersiz sayı" if i_ is None else "dönüş" if not i_ and sayi(s["istenen"].get("wz")) else f'{_tr(i_, 2)} → {_tr(u, 2) if u is not None else "?"}'
            olay = s.get("olay")
            nd = (h(OLAYLAR.get(olay, olay)) + ". " if olay else "") + h(e["neden"])
            sat.append(f'<tr class="s-{k}"><td>{x.get("sira", "")}</td><td>{_an(q)}</td><td class="tek">{_sure(x["bit"] - q["x"])}</td><td><b>{KARARLAR[k]}</b></td>'
                       f'<td>{h(", ".join(kad(z) for z in s["kural"])) or "yok"}</td><td>{nd}</td><td class="tek">{uy}</td></tr>')
        A(f'<section><h2>Ne oldu?</h2><p class="kucuk">Aynı kararla geçen satırlar birleştirildi. Hız, o bölümdeki en yüksek istek ve en düşük izindir (m/s).</p>'
          f'<div class="tablo"><table><thead><tr><th>No</th><th>Saat</th><th>Süre</th><th>Katman</th><th>Kural</th><th>Neden</th><th>İstenen → izin</th></tr></thead><tbody>{"".join(sat)}</tbody></table></div>'
          f'{f"<p><b>{len(b) - EN_COK_OLAY} olay daha var, sığmadığı için gösterilmedi.</b> Belli bir ana bakmak için raporu --an ile yeniden üretin.</p>" if len(b) > EN_COK_OLAY else ""}</section>')
        if kurallar:
            say, onc = {}, set()
            for x in b:                         # kesintisiz devrede kaldıysa bir kez sayılır
                simdiki = set(x["anahtar"][1]) if x["anahtar"][0] != "gecir" else set()
                for k in simdiki - (set() if x["ilk"]["ara"] else onc):
                    say[k] = say.get(k, 0) + 1
                onc = simdiki
            sat = [f'<tr><td>{h(k["ad"])}</td><td>{kural_metni(k)}{"" if k["etkin"] else " (kapalı)"}</td><td>{say.get(k["id"], 0)}</td></tr>' for k in kurallar["kurallar"]]
            sat += [f'<tr><td>{h(kad(k))}</td><td>Katmanın kendi denetimi</td><td>{v}</td></tr>' for k, v in say.items() if k.startswith("_")]
            sat += [f'<tr><td>{h(k)}</td><td>Bu kural eklenen dosyada yok</td><td>{v}</td></tr>' for k, v in list(say.items())[:200] if not k.startswith("_") and k not in adlar]
            A(f'<section class="bir"><h2>Kurallar</h2><div class="tablo dar"><table><thead><tr><th>Kural</th><th>Ne diyor?</th><th>Kaç kez devreye girdi</th></tr></thead><tbody>{"".join(sat)}</tbody></table></div></section>')

        # 6. Kayıtta olmayanlar
        yok = []
        if not d["gercek_saat"]:
            yok.append("Gerçek saat. Saniyeler programın açılışından sayılıyor; olayın günü ve saati bu dosyadan bilinemez.")
        if not all(o_["bilgi"] for o_ in d["oturumlar"]):
            yok.append("Hangi robot, hangi yazılım sürümü ve hangi kural dosyası (her açılışta).")
        elif not all(o_["bilgi"].get("onaylayan") for o_ in d["oturumlar"]):
            yok.append("Kuralları kimin onayladığı.")
        if not all(isinstance(q["s"].get("sensor"), dict) and "insan" in q["s"]["sensor"] for q in tum):
            yok.append("Sensörlerin durumu: insan algılama çalışıyor muydu, veri kaç saniyelikti?")
        if not all(isinstance(q["s"].get("olculen"), dict) and "hiz" in q["s"]["olculen"] for q in tum):
            yok.append("Robotun ölçülen hızı. Kayıt izin verilen hızı yazıyor, robotun gerçekte yaptığını değil.")
        if tum[-1]["s"].get("olay") != "kapanis":
            yok.append("Kapanış satırı. Kayıt hâlâ sürüyordu, program çöktü ya da sondan satır silindi.")
        if yok:
            A(f'<section class="bir"><h2>Bu kayıtta eksik olanlar</h2><ul>{"".join(f"<li>{h(y)}</li>" for y in yok)}</ul></section>')

    A('<section class="bir"><h2>Bu rapor neyi kanıtlamaz?</h2><ul>'
      '<li>Yazılanların doğru olduğunu. Sensör yanlış ölçtüyse kayıt da yanlıştır.</li>'
      '<li>Robotun başka bir yoldan komut almadığını. Katman, üreticinin kendi uygulamasını veya robotun kendi kararını görmez.</li>'
      '<li>Birinin yaralanıp yaralanmadığını, temas olup olmadığını veya kimin kusurlu olduğunu.</li>'
      '<li>Mühürden önceki bir oynamayı. Mühür, dosyanın yalnız o andan sonra değişmediğini gösterir.</li></ul></section>')
    simdi = simdi or datetime.now().astimezone()
    A(f'<section class="bir kucuk"><h2>Dosya bilgisi</h2><p>{h(dosya_adi, 100)}, {n} satır. Rapor {simdi.strftime("%d.%m.%Y %H:%M")} tarihinde rapor aracı {SURUM} ile üretildi. '
      f'{" ".join(f"{ad_}: {h(bilgi[a], 80)}." for a, ad_ in (("model", "Robot"), ("yazilim", "Yazılım")) if bilgi.get(a))}'
      f'{f" Kuralları onaylayan: {h(bilgi["onaylayan"], 60)}." if bilgi.get("onaylayan") else ""}</p><p class="kod">Dosya özeti (SHA-256): {d["dosya_ozeti"]}'
      f'{f"<br>Son satırın özeti: {h(tum[-1]["s"]["ozet"], 64)}" if tum else ""}{f"<br>Kural dosyası özeti: {ozet}" if ozet else ""}</p>'
      '<p>Robot Sınırı bir prototiptir. Sertifikalı güvenlik ürünü ya da onaylı kayıt cihazı değildir; bu belge bilirkişi raporu yerine geçmez.</p></section>')
    html = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f'<title>Robot olay raporu{" (örnek)" if ornek else ""}</title><style>{STIL}</style></head><body>{"".join(o)}</body></html>')
    return html, {"durum": durum, "satir": n, "sorunlar": d["sorunlar"], "muhur": m, "bosluk": len(d["bosluklar"]),
                  "celiski": [(q["no"], y) for q, y in celiski], "olay": len(b)}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Robot olay kaydını denetler, okunur rapora çevirir.")
    a.add_argument("kayit")
    a.add_argument("--kurallar", help="o gün geçerli olan kurallar.json")
    a.add_argument("--muhur", help="ayrı yerde saklanan muhurler.jsonl")
    a.add_argument("--kod", action="append", default=[], help='mesajla gönderilmiş kısa kod: "142 a3f9-..."')
    a.add_argument("--an", help="olay anı: 14:02:31 ya da saniye")
    a.add_argument("--pencere", type=float, default=60, help="olay anının iki yanında kaç saniye gösterilsin")
    a.add_argument("-o", "--cikti", default="rapor.html")
    s = a.parse_args(argv)
    try:
        ham = Path(s.kayit).read_bytes()
        kural = Path(s.kurallar).read_bytes() if s.kurallar else None
        muhur = (muhurleri_oku(s.muhur) if s.muhur else []) + [kod_coz(k) for k in s.kod]
        if Path(s.cikti).resolve() in {Path(y).resolve() for y in (s.kayit, s.kurallar, s.muhur) if y}:
            raise ValueError("çıktı dosyası girdi dosyasının üstüne yazılamaz")
        if s.muhur and not muhur:
            raise ValueError("mühür dosyası boş")
        html, son = rapor(ham, kural, muhur, s.an, s.pencere, dosya_adi=Path(s.kayit).name)
        Path(s.cikti).write_text(html, encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"Rapor üretilemedi: {e}", file=sys.stderr)
        return 2
    except Exception as e:                  # noqa: BLE001 - beklenmeyen hata "bozuk kayıt" ile karışmasın
        print(f"Rapor üretilemedi, araçta beklenmeyen hata: {type(e).__name__}: {e}", file=sys.stderr)
        return 3
    ad = {"bozuk": "KAYIT BOZULMUŞ", "bos": "KAYIT BOŞ", "muhursuz": "Zincir tutuyor, mühür yok",
          "kismi": "Mühürle uyuşuyor, son satırlar mühürsüz", "muhurlu": "Mühürle uyuşuyor"}[son["durum"]]
    print(f"{ad}. {son['satir']} satır, {son['bosluk']} boşluk, {len(son['celiski'])} dikkat çeken yer. Rapor: {s.cikti}")
    return 1 if son["durum"] in ("bozuk", "bos") else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
