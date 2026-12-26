"""Ortak deneme vakalarını üretir: başka dilde yazılan motor (telefon uygulaması) aynı sonucu vermeli.

    python ortak_vaka_uret.py        ../ortak_vakalar.json yazar

Her vaka yeni bir motorla baştan sona sırayla oynatılır; motor önceki adımları hatırlar.
"""
import json
import math
from dataclasses import replace

from ortak import *
from robot_siniri import IkinciKonum

KARE = [[4, 3], [6, 3], [6, 5], [4, 5]]
VAKALAR = {
    "bos alan": ([], dict(x=3), lambda i: (0.5, 0, 0)),
    "duvara tam hiz": ([], dict(x=6), lambda i: (1.0, 0, 0)),
    "yasak alan": ([yasak(KARE)], dict(x=2), lambda i: (1.0, 0, 0)),
    "yasak alan donerek": ([yasak(KARE)], dict(x=2, y=3.2), lambda i: (0.9, 0.1, 0.6)),
    "kose kesme": ([yasak([[5.7, 5.52], [8.7, 5.52], [8.7, 9], [5.7, 9]])], dict(x=5, y=5),
                   lambda i: (1.0, 0, 0) if i < 9 else (0, 1.0, 0)),
    "iki izinli alan": ([izinli([[0, 2], [6, 2], [6, 6], [0, 6]]), izinli([[3, 2], [10, 2], [10, 6], [3, 6]], "i2")],
                        dict(x=2), lambda i: (0.8, 0, 0)),
    "iki hiz siniri": ([hiz(0.5), hiz(0.3, "h2")], dict(x=2), lambda i: (0.6, 0.8, 0.4)),
    "hiz sifir": ([hiz(0)], dict(x=2), lambda i: (0.6, 0, 0)),
    "duran insan": ([insan()], dict(x=2, insanlar=((7, 4, 0.0),)), lambda i: (1.0, 0, 0)),
    "hizi bilinmeyen insan": ([insan()], dict(x=2, insanlar=((7, 4, None),)), lambda i: (1.0, 0, 0)),
    "yaklasan insan": ([insan()], dict(x=2, insanlar=((8, 4, 1.0),), insan_vx=-1.0), lambda i: (1.0, 0, 0)),
    "insandan uzaklasma": ([insan()], dict(x=5, insanlar=((6.9, 4, 0.0),)), lambda i: (-0.3, 0, 0)),
    "gece basliyor": ([saat("14:00", "15:00")], dict(x=2, saat=datetime(2026, 12, 26, 13, 59, 57)), lambda i: (0.8, 0, 0)),
    "kol siniri": ([eklem(-45, 90)], dict(x=5, kol=0.0), lambda i: (0, 0, 0, -170.0)),
    "sorumlu susuyor": ([dict(id="b1", tur="sorumlu_baglantisi", ad="Sorumlu", etkin=True, en_cok_sessizlik=1.0)],
                        dict(x=2, sinyal=20), lambda i: (0.4, 0, 0)),
    "donuk konum, hiz sifir": ([yasak(KARE)], dict(x=1, bozuk=lambda i, d: dict(x=2.0, y=4.0, yon=0.0, vx=0.0, vy=0.0, wz=0.0) if i > 25 else {}),
                               lambda i: (0.8, 0, 0)),
    "donuk konum, hiz dogru": ([], dict(x=1, bozuk=lambda i, d: dict(x=2.0, y=4.0, yon=0.0) if i > 25 else {}), lambda i: (0.8, 0, 0)),
    "yon 60 derece yanlis": ([], dict(x=5, bozuk=lambda i, d: dict(yon=d.yon + math.pi / 3)), lambda i: (0.6, 0, 0)),
    "agir kalkan robot": ([yasak(KARE)], dict(x=1, hizlanma=0.8), lambda i: (0.7, 0, 0.1)),
    "yavas komut dur sayilir": ([], dict(x=5), lambda i: (0.04, 0, 0) if i % 2 else (0.06, 0, 0)),
    "blok ortasinda donma": ([], dict(x=7.1, bozuk=lambda i, d: dict(x=8.4, vx=0.0) if i > 36 else {}), lambda i: (0.9, 0, 0)),
    "3 s ara verip devam": ([], dict(x=2, ara=(30, 3.0)), lambda i: (0.8, 0, 0)),
    "esit sinirlar": ([hiz(0.4, "h1"), insan(), hiz(0.4, "h2")], dict(x=2, insanlar=((9, 4, 0.0),)), lambda i: (0.8, 0, 0)),
    "kosede donma": ([], dict(x=8.3, y=7.2, bozuk=lambda i, d: dict(x=8.6, vx=0.0) if i > 14 else {}), lambda i: (0.7, 0, 0)),
    "izinli alan kosesinde donarken donus": ([izinli([[1, 1], [6, 1], [6, 5], [1, 5]])],
        dict(x=4.6, y=4.42, bozuk=lambda i, d: dict(x=5.0, y=4.42, yon=0.1, vx=0.0, vy=0.0, wz=0.0) if i > 16 else {}), lambda i: (0.6, 0, 0.15)),
    "donmusken ileri geri": ([], dict(x=5, bozuk=lambda i, d: dict(x=5.0, vx=0.0)), lambda i: (0.9 if i % 20 < 10 else -0.9, 0, 0)),
    "insan yaninda donma": ([insan()], dict(x=2, y=7.4, insanlar=((6, 4, 0.0),), bozuk=lambda i, d: dict(x=2.3, vx=0.0) if i > 12 else {}), lambda i: (0.7, -0.2, 0)),
    "tek eksen donmus": ([], dict(x=8.4, y=2, bozuk=lambda i, d: dict(x=8.4, vx=0.0)), lambda i: (0.4, 0.4 if i % 20 < 10 else 0.1, 0)),
    "titreyerek donma": ([], dict(x=8.3, bozuk=lambda i, d: dict(x=8.5 + 0.03 * math.sin(7 * i), y=4 + 0.03 * math.cos(5 * i), vx=0.0) if i > 8 else {}),
                         lambda i: (0.6, 0, 0)),
    "ikinci kaynak uyusuyor": ([yasak(KARE)], dict(x=2, y=2.5, ikinci=lambda i, d: (d.t, 1.02 * d.x - 0.04, d.y, 1.01 * d.yon)), lambda i: (0.7, 0.1, 0.1)),
    "ikinci kaynak, kaymis konum": ([], dict(x=8.2, bozuk=lambda i, d: dict(x=d.x - 0.2), ikinci=lambda i, d: (d.t, d.x + 0.2, d.y, d.yon)), lambda i: (0.5, 0, 0)),
    "ikinci kaynak, yon yanlis": ([], dict(x=5, bozuk=lambda i, d: dict(yon=d.yon + 0.4), ikinci=lambda i, d: (d.t, d.x, d.y, d.yon - 0.4)), lambda i: (0.6, 0, 0)),
    "ikinci kaynak, gec gelen ikinci": ([], dict(x=5, ikinci=lambda i, d: (d.t - 0.1, d.x - (0.1 * d.vx), d.y, d.yon)), lambda i: (0.8, 0, 0)),
    "ikinci kaynak donuyor": ([], dict(x=3, ikinci=lambda i, d: (d.t, min(d.x, 3.8), d.y, d.yon)), lambda i: (0.8, 0, 0)),
    "ikinci kaynak kesiliyor": ([], dict(x=3, ikinci=lambda i, d: (d.t, d.x, d.y, d.yon) if i < 30 else None), lambda i: (0.6, 0, 0)),
    "genis erisim": ([yasak(KARE)], dict(x=2, erisim=0.85), lambda i: (1.0, 0, 0)),
}


def j(v):
    return round(v, 9) if isinstance(v, float) else v


def uret(kurallar, b, komut, adim=60):
    p = RobotProfili(eklemler=frozenset({OMUZ}), erisim=b.get("erisim", 0.0))
    m = Motor.metinden(dosya(*kurallar), p)
    s = Sanal(m, b["x"], b.get("y", 4.0), hizlanma=b.get("hizlanma", 2.0))
    s.saat0, kol, adimlar = b.get("saat", GUNDUZ), b.get("kol"), []
    ins = [list(i) for i in b.get("insanlar", ())]
    for i in range(adim):
        if b.get("ara") and i == b["ara"][0]:       # karar istenmiyor; bekçi robotu durdurmuş
            s.kuyruk.append((s.t + s.gecikme, (0.0, 0.0, 0.0)))
            for _ in range(round(b["ara"][1] / s.dt)):
                s._fizik()
        # Girdiler yuvarlanır ki dosyadan okuyan motor tam aynı sayıyı görsün.
        s.insanlar = tuple(Insan(j(x), j(y), h) for x, y, h in ins) if ins else None
        d = s.durum(**({"eklemler": {OMUZ: j(kol)}, "eklem_t": s.t} if kol is not None else {}))
        if b.get("bozuk"):
            d = replace(d, **b["bozuk"](i, d))
        d = Durum(j(d.t), j(d.x), j(d.y), j(d.yon), j(d.vx), j(d.vy), j(d.wz), insanlar=d.insanlar,
                  insan_t=j(d.t) if ins else None, saat=d.saat.replace(microsecond=round(d.saat.microsecond, -3) % 1000000),
                  eklemler=d.eklemler, eklem_t=j(d.t) if kol is not None else None)
        q = b["ikinci"](i, d) if b.get("ikinci") else None
        if q:
            d = replace(d, ikinci=IkinciKonum(*(j(float(v)) for v in q)))
        sinyal = b.get("sinyal") is not None and i < b["sinyal"]
        if sinyal:
            m.sorumlu_sinyali(d.t, d.t, i + 1)
        c = komut(i)
        k = Komut(float(c[0]), float(c[1]), float(c[2]), d.t, i + 1, {OMUZ: c[3]} if len(c) > 3 else {})
        s.t = d.t
        z = s.adim(0, durum=d, komut=k)
        kol = z.eklemler.get(OMUZ, kol) if kol is not None else None
        for q in ins:
            q[0] += b.get("insan_vx", 0.0) * p.dongu
        adimlar.append({
            "durum": {"t": d.t, "x": d.x, "y": d.y, "yon": d.yon, "vx": d.vx, "vy": d.vy, "wz": d.wz,
                      "insanlar": None if d.insanlar is None else [{"x": q.x, "y": q.y, "hiz": q.hiz} for q in d.insanlar],
                      "insan_t": d.insan_t, "saat": d.saat.isoformat(), "eklemler": d.eklemler, "eklem_t": d.eklem_t,
                      **({} if d.ikinci is None else {"ikinci": {"t": d.ikinci.t, "x": d.ikinci.x, "y": d.ikinci.y, "yon": d.ikinci.yon}})},
            "sorumlu_sinyali": i + 1 if sinyal else None,
            "komut": {"vx": k.vx, "vy": k.vy, "wz": k.wz, "t": k.t, "sira": k.sira, "eklemler": k.eklemler},
            "beklenen": {"karar": z.karar, "vx": j(z.vx), "vy": j(z.vy), "wz": j(z.wz),
                         "kural": list(z.kural), "eklemler": {a: j(v) for a, v in z.eklemler.items()}},
        })
    return {"kurallar": json.loads(dosya(*kurallar)), "profil": {"eklemler": [OMUZ], "erisim": p.erisim}, "adimlar": adimlar}


if __name__ == "__main__":
    c = {"aciklama": "simdi = durum.t. Karşılaştırma payı: hız 1e-4, eklem 1e-6. Üreten: testler/ortak_vaka_uret.py",
         "vakalar": {ad: uret(*v) for ad, v in VAKALAR.items()}}
    (KOK / "ortak_vakalar.json").write_text(json.dumps(c, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for ad, v in c["vakalar"].items():
        print(ad, {k: sum(a["beklenen"]["karar"] == k for a in v["adimlar"]) for k in ("gecir", "yavaslat", "dur")})
