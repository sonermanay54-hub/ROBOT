"""Konumun kısmen bozulduğu üç hâlde çekirdek 0.5.0 sınırı geçebiliyor. Yalnız benzetim, boş 10 x 8 m oda.
eksen: konumun yalnız x'i ya da y'si donar, hız ve öbür eksen doğru.   gurultu: konum donar ama birkaç cm oynar, hız 0 görünür.
gecikme: konum ve hız D saniye geriden gelir, zaman damgası taze.
python3 kismi_donma.py eksen|gurultu|gecikme DEĞER TOHUM DENEME     (DEĞER: gurultu m, gecikme s, eksen için 0)"""
import sys, random, math; sys.dont_write_bytecode = True
from pathlib import Path; C = str(Path(__file__).resolve().parents[3] / 'cekirdek'); sys.path[:0] = [C, C + '/testler']
from dataclasses import replace
from ortak import *
tur, deger, tohum, N = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
R = random.Random(tohum); r = R.uniform; kotu = 0; en = (9, None)
for n in range(N):
    m = Motor.metinden(dosya(), PROFIL); bas = (r(.6, 9.4), r(.6, 7.4), r(-3.1, 3.1)); s = Sanal(m, *bas); an, don, gec = r(.3, 3), None, []
    kom = [(r(-1, 1.3), 0 if R.random() < .5 else r(-.8, .8), 0 if R.random() < .4 else r(-1.2, 1.2)) for _ in range(3)]; par = R.randint(10, 80); a = 9; eks = R.choice("xy")
    for i in range(200):
        g = d = s.durum(); gec.append(g)
        if s.t >= an:
            don = don or g
            if tur == "eksen": d = replace(g, **{eks: getattr(don, eks)})
            if tur == "gurultu": d = replace(don, t=g.t, x=don.x + R.gauss(0, deger), y=don.y + R.gauss(0, deger), vx=0.0, vy=0.0, wz=0.0, saat=g.saat)
            if tur == "gecikme": d = replace(gec[max(0, i - round(deger / .05))], t=g.t, saat=g.saat)
        s.adim(*kom[i // par % 3], durum=d); a = min(a, s.x - .4, s.y - .4, 9.6 - s.x, 7.6 - s.y)
    kotu += a < 0; en = min(en, (a, n))
print(f"{tur} {deger:g}: {N} denemede sınırı geçen {kotu}, " + (f"en kötü {-en[0]*100:.0f} cm (deneme {en[1]})" if en[0] < 0 else f"en az açıklık {en[0]*100:.0f} cm"))
