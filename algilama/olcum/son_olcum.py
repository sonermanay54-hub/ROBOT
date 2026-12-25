"""Ayrı tutulan kareler üzerinde bütün hattın ölçümü:  python son_olcum.py KLASOR [parca/kacparca]
'Korunan' = gerçek konum, bildirilen yerlerden birinin payı + 0,25 m (motorun insan yarıçapı) içinde."""
import glob, json, math, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from olc import KOSELER, buk, ortusme, webcam
from robot_algilama import BosOda, YoloxAlgilayici, Zemin

def kos(klasor, parca=0, kac=1, bukulme=0.0, tiklama=2.0, model="yolox_tiny.onnx"):
    alg = YoloxAlgilayici(Path(__file__).resolve().parents[1] / "model" / model, islemci=True, ip=1); R, F = [], []
    fs = sorted(glob.glob(f"{klasor}/*.json"))
    for f in fs[parca::kac]:
        d = json.load(open(f)); rn = np.random.default_rng(d["i"]); ham = cv2.imread(f[:-4] + "png"); h, w = ham.shape[:2]; k = webcam(ham, d["tur"], rn, bukulme)
        g = np.random.default_rng(d["i"] // 10)      # aynı odada aynı tıklama hatası
        z = Zemin([np.add(buk(d["kare"][a], w, h, bukulme), g.normal(0, tiklama, 2)) for a in KOSELER], [tuple(map(float, a.split(","))) for a in KOSELER], (w, h))
        ks = alg.bul(k); b = BosOda(); bk = cv2.imread(f"{klasor}/{d['bos']}.png"); b.ogren([webcam(bk, d["tur"], rn, bukulme) for _ in range(7)]); ek, kusur = b.bak(k, ks, z)
        for ad, kut in (("tek", ks), ("bos_oda", ks + ek)):
            Y = [z.yerler(q) for q in kut]; N = [n for y in Y for n in y]
            F.append(dict(tur=d["tur"], yol=ad, kusur=kusur, bos=not d["insanlar"], fantom=sum(bool(y) and min((math.dist((n.x, n.y), (i["x"], i["y"])) - n.pay for n in y for i in d["insanlar"]), default=9) > 1 for y in Y), yersiz=sum(not y for y in Y)))
            for i in d["insanlar"]:
                kt = np.clip(i["kutu"], 0, [w, h, w, h]); es = max(((ortusme(kt, q), n) for n, q in enumerate(kut)), default=(0, 0)); bul = es[0] > .25
                r = dict(tur=d["tur"], yol=ad, ad=i["ad"], gorunen=i["gorunen"], ayak=i["ayak"], uzak=math.dist((i["x"], i["y"]), d["kamera"][:2]), bulundu=bool(bul), korunan=any(math.dist((n.x, n.y), (i["x"], i["y"])) <= n.pay + .25 for n in N), kare=d["i"])
                if bul and Y[es[1]]: r["n"] = len(Y[es[1]]); r["hata"] = math.dist((Y[es[1]][0].x, Y[es[1]][0].y), (i["x"], i["y"]))
                R.append(r)
    return R, F

def ozet(R, F):
    for yol in ("tek", "bos_oda"):
        print("==", yol)
        for t in ("normal", "siper", "karanlik", "kalabalik", "carsaf"):
            r = [x for x in R if x["tur"] == t and x["yol"] == yol and x["gorunen"] >= .5]; f = [x for x in F if x["tur"] == t and x["yol"] == yol]
            if t == "carsaf": r = [x for x in r if x["ad"] == "Female_Adult_10"]
            e = [x["hata"] for x in r if x.get("n") == 1]
            print(f"{t:9} kişi {len(r):3} bulunan {sum(x['bulundu'] for x in r):3} korunan {sum(x['korunan'] for x in r):3} | tek yerli {len(e):3} hata ort {np.mean(e) if e else 0:.2f} p95 {np.percentile(e,95) if e else 0:.2f} | kare {len(f)} fantom {sum(x['fantom'] for x in f)} boş karede {sum(x['fantom'] for x in f if x['bos'])} oda kusuru {sum(bool(x['kusur']) for x in f)} yersiz {sum(x['yersiz'] for x in f)}")

if __name__ == "__main__":
    p = sys.argv[2].split("/") if len(sys.argv) > 2 else ["0", "1"]; a = kos(sys.argv[1], int(p[0]), int(p[1]), float(sys.argv[4]) if len(sys.argv) > 4 else 0.0)
    if len(sys.argv) > 3: json.dump(a, open(sys.argv[3], "w"))
    else: ozet(*a)
