"""Yapay sahnelerde ölçüm:  python olc.py KARELER_KLASORU MODEL.onnx [--esik 0.3] [--bukulme 0]
Gerçek konum Blender'dan bilinir (kalçanın zemine izdüşümü). Gerçek insanla ölçüm DEĞİLDİR."""
import argparse, collections, glob, json, math, sys
from pathlib import Path
import cv2, numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2] / "cekirdek")]
from robot_algilama import YoloxAlgilayici, Zemin

KOSELER = ["2,2", "6,2", "6,6", "2,6"]


def webcam(kare, tur, rn, bukulme=0.0):
    """Webcam etkisi: hafif bulanıklık, gürültü, JPEG; istenirse mercek bükülmesi."""
    k = kare.astype(np.float32)
    k = k * 3.0 + rn.normal(0, 14, k.shape) if tur == "karanlik" else k + rn.normal(0, 3, k.shape)
    k = cv2.GaussianBlur(np.clip(k, 0, 255).astype(np.uint8), (3, 3), 0.7)
    if bukulme:
        k = cv2.remap(k, *_harita(kare.shape, bukulme), cv2.INTER_LINEAR)
    return cv2.imdecode(cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 85])[1], 1)


def _harita(s, k1):
    h, w = s[:2]; f = w / (2 * math.tan(math.radians(35))); K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    d = cv2.undistortPoints(np.stack([xx, yy], -1).reshape(-1, 1, 2), K, np.array([k1, 0, 0, 0]), P=K)
    return d[:, 0, 0].reshape(h, w).astype(np.float32), d[:, 0, 1].reshape(h, w).astype(np.float32)


def buk(p, w, h, k1):
    if not k1: return p
    f = w / (2 * math.tan(math.radians(35))); x, y = (p[0] - w / 2) / f, (p[1] - h / 2) / f; r = 1 + k1 * (x * x + y * y)
    return x * r * f + w / 2, y * r * f + h / 2


def ortusme(a, k):
    i = max(0, min(a[2], k.x2) - max(a[0], k.x1)) * max(0, min(a[3], k.y2) - max(a[1], k.y1))
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (k.x2 - k.x1) * (k.y2 - k.y1) - i + 1e-9)


def olc(klasor, alg, bukulme=0.0, tiklama=2.0, sec=None):
    sat, bosluk = [], []
    for f in sorted(glob.glob(f"{klasor}/*.json")):
        d = json.load(open(f)); kare = cv2.imread(f[:-4] + "png")
        if kare is None or (sec and d["tur"] not in sec): continue
        rn = np.random.default_rng(d["i"] + 1000 * len(d["tur"]))
        h, w = kare.shape[:2]; k = webcam(kare, d["tur"], rn, bukulme)
        px = [np.add(buk(d["kare"][a], w, h, bukulme), rn.normal(0, tiklama, 2)) for a in KOSELER]
        z = Zemin(px, [tuple(map(float, a.split(","))) for a in KOSELER], (w, h))
        ks = alg.bul(k); bos = set(range(len(ks)))
        ins = [i for i in d["insanlar"]]
        cift = sorted(((ortusme(np.clip(i["kutu"], 0, [w, h, w, h]), q), a, b) for a, i in enumerate(ins) for b, q in enumerate(ks)), reverse=True)
        es = {}
        for o, a, b in cift:
            if o > 0.25 and a not in es and b in bos: es[a] = b; bos.discard(b)
        for a, i in enumerate(ins):
            r = dict(tur=d["tur"], kare=d["i"], ad=i["ad"], gorunen=i["gorunen"], ayak=i["ayak"], uzak=math.dist((i["x"], i["y"]), d["kamera"][:2]), bulundu=a in es)
            if a in es:
                q = ks[es[a]]; yer = z.yerler(q); r["n"] = len(yer)
                ay = z.zemine((q.x1 + q.x2) / 2, q.y2); r["ayak_hata"] = math.dist(ay, (i["x"], i["y"])) if ay else None
                if ay:   # kameradan uzaklık yönünde işaretli hata (+: gerçekten uzak gösterildi)
                    r["uzak_hata"] = math.dist(ay, d["kamera"][:2]) - r["uzak"]
                if yer:
                    r["en_yakin"] = min(math.dist((n.x, n.y), (i["x"], i["y"])) for n in yer)
                    r["disarida"] = min(math.dist((n.x, n.y), (i["x"], i["y"])) - n.pay for n in yer)
                    r["pay"] = yer[0].pay
            sat.append(r)
        bosluk.append((d["tur"], len(bos)))
    return sat, bosluk


def ozet(sat, bosluk):
    yuz = lambda l, p: float(np.percentile(l, p)) if l else float("nan")
    for t in sorted({r["tur"] for r in sat} | {t for t, _ in bosluk}):
        g = [r for r in sat if r["tur"] == t and r["gorunen"] >= .5]; az = [r for r in sat if r["tur"] == t and 0.1 <= r["gorunen"] < .5]
        b = [r for r in g if r["bulundu"]]; e = [r["ayak_hata"] for r in b if r["ayak_hata"] is not None]; y = [r["en_yakin"] for r in b if "en_yakin" in r]
        dis = [r["disarida"] for r in b if "disarida" in r]; uz = [r["uzak_hata"] for r in b if "uzak_hata" in r]
        f = [n for q, n in bosluk if q == t]
        print(f"{t:10} kare {len(f):3} kişi {len(g):3} kaçan {len(g)-len(b):3} | yarıdan az görünen {len(az):2} kaçan {sum(not r['bulundu'] for r in az):2} | ayak hata ort {np.mean(e) if e else 0:.2f} p95 {yuz(e,95):.2f} yön {np.mean(uz) if uz else 0:+.2f} | aday hata p95 {yuz(y,95):.2f} | pay dışı>.25m {sum(x>.25 for x in dis):2}/{len(dis)} çokaday {sum(r['n']>1 for r in b)} yersiz {sum(r['n']==0 for r in b)} | fazladan kutu {sum(f)}")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("klasor"); a.add_argument("model"); a.add_argument("--esik", type=float, default=.3); a.add_argument("--bukulme", type=float, default=0); a.add_argument("--json")
    a = a.parse_args(); s, b = olc(a.klasor, YoloxAlgilayici(a.model, a.esik, islemci=True), a.bukulme); ozet(s, b)
    if a.json: json.dump(s, open(a.json, "w"))
