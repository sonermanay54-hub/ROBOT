"""Yarım konum hataları, yanında kayan odometriyle (ikinci konum kaynağı). Tek kaynaklı hali: uygulama/test/cekirdek_bulgu/kismi_donma.py
python3 kismi_donma_iki.py eksen|gurultu|gecikme|yon DEĞER TOHUM DENEME [alan]    (gurultu m, gecikme s, eksen ve yon için 0)"""
import sys, random, math; sys.dont_write_bytecode = True
from pathlib import Path; C = str(Path(__file__).resolve().parents[1]); sys.path[:0] = [C, C + '/testler']
from dataclasses import replace
from ortak import *
from robot_siniri import geometri as g
nokta_dogru = g.nokta_dogru_uzakligi; ODA, Y, L = [[0, 0], [10, 0], [10, 8], [0, 8]], [[4, 3], [6, 3], [6, 5], [4, 5]], [[1, 1], [9, 1], [9, 4], [5, 4], [5, 7], [1, 7]]
def git(d, h):              # hedefe dönüp yürüyen, sınır bilmeyen sürücü
    dx, dy = h[0] - d.x, h[1] - d.y; e = math.remainder(math.atan2(dy, dx) - d.yon, 2 * math.pi)
    return (0, 0, 0) if math.hypot(dx, dy) < .15 else (0 if abs(e) > .6 else h[2] * math.cos(e), 0, max(-1, min(1, 2 * e)))
tur, deger, tohum, N = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
sys.path.insert(0, C + '/inceleme'); import fuzz; import robot_siniri; from robot_siniri import motor as _mm; fuzz.M = _mm
class GR:
    def __init__(k, s): k.s = s
    x = property(lambda k: k.s.x); y = property(lambda k: k.s.y); a = property(lambda k: k.s.yon); t = property(lambda k: k.s.t)
R = random.Random(tohum); r = R.uniform; kotu = 0; en = (9, None)
for n in range(N):
    kn = n % 3 if len(sys.argv) > 5 else 0; kur, c = [((), ODA), ((yasak(Y),), Y), ((izinli(L),), L)][kn]
    def acik(x, y):
        a = min(x, y, 10 - x, 8 - y)
        if kn: e = min(nokta_dogru((x, y), *k) for k in g.kenarlar(c)); a = min(a, e if g.icinde((x, y), c) == (kn == 2) else -e)
        return a - .4
    m = Motor.metinden(dosya(*kur), PROFIL)
    while True:
        bas = (r(.6, 9.4), r(.6, 7.4), r(-3.1, 3.1))
        if acik(*bas[:2]) > .15: break
    hedef = (r(-2, 12), r(-2, 10), r(.4, 1)) if len(sys.argv) > 5 and n % 2 else None; s = Sanal(m, *bas); an, don, gec = r(.3, 3), None, []
    kom = [(r(-1, 1.3), 0 if R.random() < .5 else r(-.8, .8), 0 if R.random() < .4 else r(-1.2, 1.2)) for _ in range(3)]; par = R.randint(10, 80); odo = None; a = 9; eks = R.choice("xy")
    for i in range(200):
        gd = d = s.durum(); gec.append(gd)
        if s.t >= an:
            don = don or gd
            if tur == "eksen": d = replace(gd, **{eks: getattr(don, eks)})
            if tur == "gurultu": d = replace(don, t=gd.t, x=don.x + R.gauss(0, deger), y=don.y + R.gauss(0, deger), vx=0.0, vy=0.0, wz=0.0, saat=gd.saat)
            if tur == "yon": d = replace(gd, yon=don.yon, wz=0.0)
            if tur == "gecikme": d = replace(gec[max(0, i - round(deger / .05))], t=gd.t, saat=gd.saat)
        odo = odo or fuzz.Odometri(GR(s), random.Random(n), .02)
        d = replace(d, ikinci=odo.oku())
        s.adim(*(git(d, hedef) if hedef else kom[i // par % 3]), durum=d); a = min(a, acik(s.x, s.y))
    kotu += a < 0; en = min(en, (a, n))
print(f"{tur} {deger:g}: {N} denemede sınırı geçen {kotu}, " + (f"en kötü {-en[0]*100:.0f} cm (deneme {en[1]})" if en[0] < 0 else f"en az açıklık {en[0]*100:.0f} cm"))
