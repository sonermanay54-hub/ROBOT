"""Çekirdeği (../cekirdek) rastgele ve kapalı döngü vakalarda çalıştırır, sonucu JSON yazar.
Sonra karsilastir.mjs aynı vakaları uygulamanın motorunda yineler.  python3 vaka_uret.py CIKTI.json [tohum]"""
import json, math, random, sys
from pathlib import Path
sys.dont_write_bytecode = True
CEK = Path(__file__).resolve().parents[2] / "cekirdek"
sys.path[:0] = [str(CEK), str(CEK / "testler")]
from ortak import *  # noqa: F401,F403,E402
from robot_siniri.motor import Durum, IkinciKonum, Insan, Karar, Komut, Motor, RobotProfili  # noqa: E402
from robot_siniri.kurallar import kurallari_coz, KuralHatasi  # noqa: E402
from robot_siniri.kayit import Kayit  # noqa: E402
import tempfile
from dataclasses import replace
R = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 11); r = R.uniform
GUN0 = datetime(2000, 1, 1)     # motorun saat farkını ölçtüğü başlangıç

def cokgen():
    x, y = r(-1, 9), r(-1, 7)
    if R.random() < .5:
        g, d = r(.05, 4), r(.05, 4); return [[x, y], [x+g, y], [x+g, y+d], [x, y+d]]
    n = R.randint(3, 7); return [[x + r(.3, 2)*math.cos(2*math.pi*i/n), y + r(.3, 2)*math.sin(2*math.pi*i/n)] for i in range(n)]

def sorumlu(v, id): return {"id": id, "tur": "sorumlu_baglantisi", "ad": "Telefon", "etkin": True, "en_cok_sessizlik": v}

def kurallar():
    l = []
    for i in range(R.randint(0, 5)):
        t = R.choice(["y", "y", "i", "h", "n", "s", "e", "b"])
        l.append({"y": lambda: yasak(cokgen(), f"k{i}"), "i": lambda: izinli([[0,0],[r(5,10),0],[r(5,10),r(5,8)],[0,r(4,8)]], f"k{i}"), "h": lambda: hiz(r(0,1.4), f"k{i}"),
                  "n": lambda: insan(r(1.5,4), r(.2,1.4), f"k{i}"), "s": lambda: saat(R.choice(["22:00","13:59","14:00","14:01"]), R.choice(["08:00","14:00","15:00","13:00"]), f"k{i}"), "e": lambda: eklem(-45, 90, id=f"k{i}"), "b": lambda: sorumlu(r(.5, 3), f"k{i}")}[t]())
        if R.random() < .1: l[-1]["etkin"] = False
    return l

def dj(d, saat):
    if d is None: return None
    o = {k: getattr(d, k) for k in ("t","x","y","yon","vx","vy","wz","insan_t","eklemler","eklem_t","insan_neden")}
    o["insanlar"] = None if d.insanlar is None else [{"x": i.x, "y": i.y, "hiz": i.hiz, "pay": i.pay} for i in d.insanlar]
    o["ikinci"] = None if d.ikinci is None else {k: getattr(d.ikinci, k) for k in ("t", "x", "y", "yon")}
    o["saat"] = None if d.saat is None else (d.saat - GUN0).total_seconds()
    return o
kj = lambda k: {"vx": k.vx, "vy": k.vy, "wz": k.wz, "t": k.t, "sira": k.sira, "eklemler": k.eklemler}
cj = lambda c: {"karar": c.karar, "vx": c.vx, "vy": c.vy, "wz": c.wz, "kural": list(c.kural), "neden": c.neden, "eklemler": c.eklemler, "alarm": c.alarm, "tam_dur": c.tam_dur}

diziler = []
def sinyal(m, ad, t, ts, sira): m.sorumlu_sinyali(t, ts, sira); ad.append(["sinyal", t, ts, sira])
def onay(m, ad, t): ad.append(["onay", t, m.sorumluyu_onayla(t)])
def prof(): return {"erisim": R.choice([0.0, 0.0, .68, .85])}
for n in range(3000):   # her biri yeni motorla 1-4 adım, bozuk veriler dahil
    p = prof(); m = Motor.metinden(f := dosya(*kurallar()), replace(PROFIL, **p)); t, ad = r(0, 100), []
    x, y = r(-.5, 10.5), r(-.5, 8.5)
    for s in range(R.randint(1, 4)):
        if R.random() < .8: sinyal(m, ad, t, t - R.choice([0, 0, 0, 1, -.2]), R.choice([s + 1, s + 1, 1]))
        if R.random() < .1: onay(m, ad, t)
        if R.random() < .05: m.durduruldu(t); ad.append(["durduruldu", t])
        k = lambda: r(-1.6, 1.6) if R.random() < .8 else 0.0
        hz = lambda a: None if R.random() < .02 else k() * a
        d = Durum(t - R.choice([0,0,0,.1,.3,.6,-.1]), x + s*.01, y + (.6 if R.random() < .03 else 0), r(-4, 4) if s == 0 or R.random() < .1 else yon, hz(.6), hz(.6), hz(1), None if R.random() < .1 else tuple(Insan(r(0,10), r(0,8), R.choice([None,0,.6,1.5]), R.choice([0.0, 0.0, .2, -1.0 if R.random() < .1 else .1])) for _ in range(R.randint(0,3))),
                  R.choice([t,t,t,t-.2,t-.7,None,t+.2]), None if R.random() < .05 else GUNDUZ + timedelta(seconds=R.choice([0,0,0,-1,3,-60,7200]) + t % 1), {OMUZ: r(-90, 120)} if R.random() < .5 else None, t, None, R.choice([None, None, "Kamera koptu"]))
        yon = d.yon
        ko = Komut(k(), k(), k(), t - R.choice([0,0,0,.1,.4]), s + 1 if R.random() < .95 else R.choice([None, 0]), {OMUZ: r(-120, 120)} if R.random() < .3 else {})
        ad.append([t, dj(d, 0), kj(ko), cj(m.karar_ver(t, d, ko))]); t += R.choice([.05, .05, .05, 1.2])
    diziler.append({"dosya": json.loads(f), "profil": p, "adimlar": ad})
KAPALI = len(diziler)
for n in range(60):     # kapalı döngü, durum motorda birikir; telefon ara ara susar, robot bazen söz dinlemez
    ks = [hiz(r(.3, 1.2), "h"), insan(2, .8, "n"), yasak(cokgen(), "y")] + ([sorumlu(1.0, "b")] if n % 2 else [])
    p = prof(); m = Motor.metinden(f := dosya(*ks), replace(PROFIL, **p)); s = Sanal(m, r(1, 9), r(1, 7), r(-3, 3)); s.insanlar = (Insan(r(0,10), r(0,8), .3),)
    ad, v, sus = [], (0, 0, 0), R.randint(40, 160)
    for i in range(200):
        if i % 40 == 0: v = (r(-1, 2), r(-.5, .5), r(-1, 1))
        if n % 7 == 3 and i == 120: s.v[0] += .8
        t = s.t
        if not sus <= i < sus + 30: sinyal(m, ad, t, t, i + 1)
        if i in (sus + 20, sus + 45): onay(m, ad, t)
        d = s.durum(); ko = Komut(*v, t=t, sira=i + 1); c = s.adim(0, durum=d, komut=ko); ad.append([t, dj(d, 0), kj(ko), cj(c)])
    diziler.append({"dosya": json.loads(f), "profil": p, "adimlar": ad})

for n in range(330):    # konum bekçisi: donmuş, yönü yanlış, kaymış veya sıçrayan konum; ağır robot; geciken karar; insan onayı
    ks = [hiz(r(.4, 1.0), "h")] + ([yasak(cokgen(), "y")] if n % 3 else []) + ([insan(2, .8, "n")] if n % 4 == 1 else [])
    p = {"erisim": R.choice([0.0, .68]), "hizlanma": R.choice([2.0, 1.0, .5]), "kor_yol": R.choice([.6, .4]), "en_kucuk_hiz": R.choice([.05, .1]), "ikinci_gerekli": n % 40 == 7, "ikinci_fark": R.choice([.3, .15]), "ikinci_kayma": R.choice([.03, .03, 0.0, .1])}
    iki, od, ole, odt, kay = n % 2 == 1, None, R.uniform(.95, 1.05), R.randint(1, 3), R.choice([0, 0, 0, 1, 2])
    m = Motor.metinden(f := dosya(*ks), replace(PROFIL, **p)); s = Sanal(m, r(2, 8), r(2, 6), r(-3, 3), hizlanma=R.choice([2.0, .6]), gecikme=R.choice([.15, .15, .4])); s.insanlar = (Insan(r(0,10), r(0,8), .3, R.choice([0.0, .2])),)
    ad, v, tur, bas, don = [], (0, 0, 0), n % 11, R.randint(20, 90), None
    for i in range(200):
        if i % 40 == 0: v = (r(-1, 1.4), r(-.5, .5), r(-1, 1) if R.random() < .6 else 0.0)
        if R.random() < .02: [s._fizik() for _ in range(R.randint(1, 30))]
        if R.random() < .012:       # durdur düğmesi: motora ölçüm gitmez, yalnız "durduruldu" bildirilir
            for _ in range(R.randint(4, 100)):
                m.durduruldu(s.t); ad.append(["durduruldu", s.t]); s.kuyruk.append((s.t + s.gecikme, (0, 0, 0)))
                for _ in range(5): s._fizik()
        d = s.durum()
        if iki:                     # ikinci kaynak: kayan odometri; ara sıra seyrek, eski, bozuk ya da kopuk
            if od is None: od, once = [s.x + r(-.1, .1), s.y + r(-.1, .1), s.yon + r(-.1, .1)], (s.x, s.y, s.yon); odo = IkinciKonum(s.t, *od)
            c_, s_ = math.cos(od[2] - once[2]), math.sin(od[2] - once[2]); ux, uy = (s.x - once[0]) * ole, (s.y - once[1]) * ole
            od = [od[0] + c_ * ux - s_ * uy, od[1] + s_ * ux + c_ * uy, od[2] + (s.yon - once[2]) * ole]; once = (s.x, s.y, s.yon)
            if i % odt == 0: odo = IkinciKonum(s.t - R.choice([0, 0, .03, .1]), *od)
            q = odo
            if kay == 1 and i > bas: q = replace(odo, x=odo.x + .01 * (i - bas))
            if kay == 2 and i > bas: q = replace(odo, yon=odo.yon + .5)
            if R.random() < .004: q = R.choice([None, replace(odo, x=None), replace(odo, t=s.t - .7), replace(odo, t=s.t + .2)])
            d = replace(d, ikinci=q)
        if i >= bas:
            don = don or d
            if tur == 1: d = replace(d, x=don.x, y=don.y, yon=don.yon, vx=0.0, vy=0.0, wz=0.0)
            if tur == 2: d = replace(d, x=don.x, y=don.y, yon=don.yon)
            if tur == 3: d = replace(d, yon=d.yon + 1.05)
            if tur == 4: d = replace(d, x=d.x + .012 * (i - bas))
            if tur == 6: d = replace(d, x=don.x, vx=0.0)
            if tur == 7: d = replace(d, yon=don.yon, wz=0.0)
            if tur == 8 and (i - bas) // 12 % 2 == 0: d = replace(d, x=don.x, y=don.y, yon=don.yon)
            if tur == 9: d = replace(d, x=don.x, y=don.y)
            if tur == 10: d = replace(d, x=don.x + R.gauss(0, .03), y=don.y + R.gauss(0, .03), vx=0.0, vy=0.0, wz=0.0)
            if tur == 5 and i > bas + 5: d = replace(d, x=d.x + 1.5)
        if R.random() < .05: d = replace(d, t=d.t - .05)
        if R.random() < .03: m.konumu_onayla(); ad.append(["konum", s.t])
        ko = Komut(*v, t=s.t, sira=i + 1); t = s.t; c = s.adim(0, durum=d, komut=ko); ad.append([t, dj(d, 0), kj(ko), cj(c)])
    diziler.append({"dosya": json.loads(f), "profil": p, "adimlar": ad})

iyi = json.loads(dosya(yasak([[1,1],[2,1],[2,2]], "a"), hiz(.5, "b"), insan(2, 1, "c"), saat("22:00", "08:00", "d"), eklem(-45, 90, id="e"), sorumlu(2, "f")))
dosyalar = []
def bak(m):
    try: kurallari_coz(m); ok = True
    except KuralHatasi: ok = False
    dosyalar.append([m, ok])
bak(json.dumps(iyi))
for adet in (7, 8): bak(dosya(*[yasak([[round(5 + 2*math.cos(2*math.pi*i/125), 6), round(4 + 2*math.sin(2*math.pi*i/125), 6)] for i in range(125)], f"p{q}") for q in range(adet)], *([yasak([[0,0],[1,0],[1,1]], "son")] if adet == 8 else [])))
BOZ = [.5, 10, 10.1, .49, None, True, 0, -1, 1e5, .5, "", "x", "22:00", "8:00", "24:00", "٢٢:00", [], {}, [[0,0],[1,1],[0,1],[1,0]], [[0,0],[1,0],[2,0]], [[0,0],[1,0],[1,0],[0,1]], [[0,0],[2,0],[1,0],[1,1]], "a", "_x", "a"*101, " "]
for yol in [["surum"],["mekan"],["kurallar"],["mekan","ad"],["mekan","genislik"],["fazla"],["mekan","fazla"]] + [["kurallar",i,a] for i, k in enumerate(iyi["kurallar"]) for a in list(k)+["fazla"]]:
    for b in BOZ + ["SIL"]:
        d = json.loads(json.dumps(iyi)); h = d
        for a in yol[:-1]: h = h[a]
        if b == "SIL": h.pop(yol[-1], None)
        else: h[yol[-1]] = b
        bak(json.dumps(d, ensure_ascii=False))
ham = json.dumps(iyi)
for m in [ham.replace('"azami_hiz": 0.5', '"azami_hiz": 0.5, "azami_hiz": 3'), ham.replace("0.5", "NaN"), ham[:-3], "\ufeff" + ham, "", "null", ham + "x", ham.replace('"ad": "Oda"', '"ad": "a\\":{\\"b"'), ham.replace('"ad": "Oda"', '"ad": "x", "\\u0061d": "y"')]: bak(m)

with tempfile.TemporaryDirectory() as g:
    with Kayit(Path(g) / "o.jsonl", aralik=0) as ky:
        for a in [q for q in diziler[KAPALI]["adimlar"] if not isinstance(q[0], str)][:60]:
            k = a[2]; c = a[3]
            ky.ekle(a[0], Komut(float("nan") if len(k) and a[0] > 1 else k["vx"], k["vy"], k["wz"]), Karar(c["karar"], c["vx"], c["vy"], c["wz"], tuple(c["kural"]), c["neden"], {}, c["alarm"]), (a[1]["x"], a[1]["y"]))
    kayit = (Path(g) / "o.jsonl").read_text("utf-8")
json.dump({"diziler": diziler, "dosyalar": dosyalar, "kayit": kayit}, open(sys.argv[1], "w"))
