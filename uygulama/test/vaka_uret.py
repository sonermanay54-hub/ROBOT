"""Çekirdeği (../cekirdek) rastgele ve kapalı döngü vakalarda çalıştırır, sonucu JSON yazar.
Sonra karsilastir.mjs aynı vakaları uygulamanın motorunda yineler.  python3 vaka_uret.py CIKTI.json"""
import json, math, random, sys
from pathlib import Path
sys.dont_write_bytecode = True
CEK = Path(__file__).resolve().parents[2] / "cekirdek"
sys.path[:0] = [str(CEK), str(CEK / "testler")]
from ortak import *  # noqa: F401,F403,E402
from robot_siniri.motor import Durum, Insan, Karar, Komut, Motor  # noqa: E402
from robot_siniri.kurallar import kurallari_coz, KuralHatasi  # noqa: E402
from robot_siniri.kayit import Kayit  # noqa: E402
import tempfile
R = random.Random(11); r = R.uniform
GUN0 = datetime(2026, 12, 25)

def cokgen():
    x, y = r(-1, 9), r(-1, 7)
    if R.random() < .5:
        g, d = r(.05, 4), r(.05, 4); return [[x, y], [x+g, y], [x+g, y+d], [x, y+d]]
    n = R.randint(3, 7); return [[x + r(.3, 2)*math.cos(2*math.pi*i/n), y + r(.3, 2)*math.sin(2*math.pi*i/n)] for i in range(n)]

def kurallar():
    l = []
    for i in range(R.randint(0, 5)):
        t = R.choice(["y", "y", "i", "h", "n", "s", "e"])
        l.append({"y": lambda: yasak(cokgen(), f"k{i}"), "i": lambda: izinli([[0,0],[r(5,10),0],[r(5,10),r(5,8)],[0,r(4,8)]], f"k{i}"), "h": lambda: hiz(r(0,1.4), f"k{i}"),
                  "n": lambda: insan(r(1.5,4), r(.2,1.4), f"k{i}"), "s": lambda: saat(R.choice(["22:00","13:59","14:00","14:01"]), R.choice(["08:00","14:00","15:00","13:00"]), f"k{i}"), "e": lambda: eklem(-45, 90, id=f"k{i}")}[t]())
        if R.random() < .1: l[-1]["etkin"] = False
    return l

def dj(d, saat):
    if d is None: return None
    o = {k: getattr(d, k) for k in ("t","x","y","yon","vx","vy","wz","insan_t","eklemler","eklem_t")}
    o["insanlar"] = None if d.insanlar is None else [{"x": i.x, "y": i.y, "hiz": i.hiz} for i in d.insanlar]
    o["saat"] = None if d.saat is None else (d.saat - GUN0).total_seconds()
    return o
kj = lambda k: {"vx": k.vx, "vy": k.vy, "wz": k.wz, "t": k.t, "sira": k.sira, "eklemler": k.eklemler}
cj = lambda c: {"karar": c.karar, "vx": c.vx, "vy": c.vy, "wz": c.wz, "kural": list(c.kural), "neden": c.neden, "eklemler": c.eklemler, "alarm": c.alarm}

diziler = []
for n in range(3000):   # her biri yeni motorla 1-3 adım
    m = Motor.metinden(f := dosya(*kurallar()), PROFIL); t, ad = r(0, 100), []
    x, y = r(-.5, 10.5), r(-.5, 8.5)
    for s in range(R.randint(1, 3)):
        k = lambda: r(-1.6, 1.6) if R.random() < .8 else 0.0
        d = Durum(t - R.choice([0,0,0,.1,.3,.6,-.1]), x + s*.01, y, r(-4, 4), k()*.6, k()*.6, k(), None if R.random() < .1 else tuple(Insan(r(0,10), r(0,8), R.choice([None,0,.6,1.5])) for _ in range(R.randint(0,3))),
                  R.choice([t,t,t,t-.2,t-.7,None,t+.2]), None if R.random() < .05 else GUNDUZ + timedelta(seconds=R.choice([0,0,0,-1,3,-60,7200]) + t % 1), {OMUZ: r(-90, 120)} if R.random() < .5 else None, t)
        ko = Komut(k(), k(), k(), t - R.choice([0,0,0,.1,.4]), s + 1 if R.random() < .95 else R.choice([None, 0]), {OMUZ: r(-120, 120)} if R.random() < .3 else {})
        ad.append([t, dj(d, 0), kj(ko), cj(m.karar_ver(t, d, ko))]); t += .05
    diziler.append({"dosya": json.loads(f), "adimlar": ad})
for n in range(40):     # kapalı döngü, durumu motorda birikir
    ks = [hiz(r(.3, 1.2), "h"), insan(2, .8, "n"), yasak(cokgen(), "y")]
    m = Motor.metinden(f := dosya(*ks), PROFIL); s = Sanal(m, r(1, 9), r(1, 7), r(-3, 3)); s.insanlar = (Insan(r(0,10), r(0,8), .3),)
    ad, v = [], (0, 0, 0)
    for i in range(200):
        if i % 40 == 0: v = (r(-1, 2), r(-.5, .5), r(-1, 1))
        d, t = s.durum(), s.t; ko = Komut(*v, t=t, sira=i + 1); c = s.adim(0, durum=d, komut=ko); ad.append([t, dj(d, 0), kj(ko), cj(c)])
    diziler.append({"dosya": json.loads(f), "adimlar": ad})

iyi = json.loads(dosya(yasak([[1,1],[2,1],[2,2]], "a"), hiz(.5, "b"), insan(2, 1, "c"), saat("22:00", "08:00", "d"), eklem(-45, 90, id="e")))
dosyalar = []
def bak(m):
    try: kurallari_coz(m); ok = True
    except KuralHatasi: ok = False
    dosyalar.append([m, ok])
bak(json.dumps(iyi))
BOZ = [None, True, 0, -1, 1e5, .5, "", "x", "22:00", "8:00", "24:00", "٢٢:00", [], {}, [[0,0],[1,1],[0,1],[1,0]], [[0,0],[1,0],[2,0]], [[0,0],[1,0],[1,0],[0,1]], [[0,0],[2,0],[1,0],[1,1]], "a", "_x", "a"*101, " "]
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
        for a in diziler[3000]["adimlar"][:60]:
            k = a[2]; c = a[3]
            ky.ekle(a[0], Komut(float("nan") if len(k) and a[0] > 1 else k["vx"], k["vy"], k["wz"]), Karar(c["karar"], c["vx"], c["vy"], c["wz"], tuple(c["kural"]), c["neden"], {}, c["alarm"]), (a[1]["x"], a[1]["y"]))
    kayit = (Path(g) / "o.jsonl").read_text("utf-8")
json.dump({"diziler": diziler, "dosyalar": dosyalar, "kayit": kayit}, open(sys.argv[1], "w"))
