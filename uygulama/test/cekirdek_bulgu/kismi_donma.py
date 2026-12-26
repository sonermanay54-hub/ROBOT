"""Konumun kısmen bozulduğu hâllerde çekirdek sınırı geçebiliyor (0.5.0'da bulundu, 0.6.0'da yeniden denendi). Yalnız benzetim, 10 x 8 m oda.
eksen: konumun yalnız x'i ya da y'si donar, hız ve öbür eksen doğru.   gurultu: konum donar ama birkaç cm oynar, hız 0 görünür.
gecikme: konum ve hız D saniye geriden gelir, zaman damgası taze.   yon: yalnız yön donar, dönüş hızı 0 görünür, yer doğru.
python3 kismi_donma.py eksen|gurultu|gecikme DEĞER TOHUM DENEME     [alan]    (DEĞER: gurultu m, gecikme s, eksen ve yon için 0)
alan yazılırsa sırayla boş oda, ortada yasak alan ve L biçimli izinli alan denenir, sürücü yarısında bir hedefe gider."""
import sys, random, math; sys.dont_write_bytecode = True
from pathlib import Path; C = str(Path(__file__).resolve().parents[3] / 'cekirdek'); sys.path[:0] = [C, C + '/testler']
from dataclasses import replace
from ortak import *
from robot_siniri import geometri as g
nokta_dogru = g.nokta_dogru_uzakligi; ODA, Y, L = [[0, 0], [10, 0], [10, 8], [0, 8]], [[4, 3], [6, 3], [6, 5], [4, 5]], [[1, 1], [9, 1], [9, 4], [5, 4], [5, 7], [1, 7]]
def git(d, h):              # hedefe dönüp yürüyen, sınır bilmeyen sürücü
    dx, dy = h[0] - d.x, h[1] - d.y; e = math.remainder(math.atan2(dy, dx) - d.yon, 2 * math.pi)
    return (0, 0, 0) if math.hypot(dx, dy) < .15 else (0 if abs(e) > .6 else h[2] * math.cos(e), 0, max(-1, min(1, 2 * e)))
tur, deger, tohum, N = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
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
    kom = [(r(-1, 1.3), 0 if R.random() < .5 else r(-.8, .8), 0 if R.random() < .4 else r(-1.2, 1.2)) for _ in range(3)]; par = R.randint(10, 80); a = 9; eks = R.choice("xy")
    for i in range(200):
        gd = d = s.durum(); gec.append(gd)
        if s.t >= an:
            don = don or gd
            if tur == "eksen": d = replace(gd, **{eks: getattr(don, eks)})
            if tur == "gurultu": d = replace(don, t=gd.t, x=don.x + R.gauss(0, deger), y=don.y + R.gauss(0, deger), vx=0.0, vy=0.0, wz=0.0, saat=gd.saat)
            if tur == "yon": d = replace(gd, yon=don.yon, wz=0.0)
            if tur == "gecikme": d = replace(gec[max(0, i - round(deger / .05))], t=gd.t, saat=gd.saat)
        s.adim(*(git(d, hedef) if hedef else kom[i // par % 3]), durum=d); a = min(a, acik(s.x, s.y))
    kotu += a < 0; en = min(en, (a, n))
print(f"{tur} {deger:g}: {N} denemede sınırı geçen {kotu}, " + (f"en kötü {-en[0]*100:.0f} cm (deneme {en[1]})" if en[0] < 0 else f"en az açıklık {en[0]*100:.0f} cm"))
