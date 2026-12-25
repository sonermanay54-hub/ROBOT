"""Kamera kayma denetimi ne kadar doğru?  python kayma_olcumu.py KLASOR   (ayrı tutulan kareler)"""
import glob, json, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from olc import webcam
from robot_algilama import Kutu
from robot_algilama.kamera import YerBekcisi
S = {}
def say(ad, k): S.setdefault(ad, []).append("ölçülemedi" if k is None else "kaymış" if k > YerBekcisi.KAYMA else "yerinde")
T = lambda k, M: cv2.warpAffine(k, np.float32(M), (k.shape[1], k.shape[0]), borderMode=cv2.BORDER_REFLECT)
onceki = None
for g in sorted({f[:-5] for f in glob.glob(f"{sys.argv[1]}/*0.png")}):
    K = []
    for i, f in enumerate(sorted(glob.glob(g + "?.png"))):
        d = json.load(open(f[:-3] + "json")); K.append((webcam(cv2.imread(f), d["tur"], np.random.default_rng(i)), [Kutu(*n["kutu"], 1.0) for n in d["insanlar"]]))
    b = YerBekcisi(); b.kur(*K[1])
    for k, q in K[2:]:
        say("oynamadı", b._kayma(k, q)); say("20 piksel kaydı", b._kayma(T(k, [[1, 0, 20], [0, 1, 8]]), q)); say("8 piksel kaydı", b._kayma(T(k, [[1, 0, 8], [0, 1, 0]]), q)); say("2 derece döndü", b._kayma(T(k, cv2.getRotationMatrix2D((480, 270), 2, 1)), q))
        if onceki: say("başka oda", onceki._kayma(k, q))
    onceki = b
for ad, l in S.items(): print(f"{ad:16} {len(l):3} kare: " + ", ".join(f"{x} %{100 * l.count(x) / len(l):.0f}" for x in ("yerinde", "kaymış", "ölçülemedi")))
