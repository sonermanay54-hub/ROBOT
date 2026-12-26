"""Köşeye yakın robotun konumu donarsa mekândan taşabiliyor. Çekirdek 0.4.1, yalnız benzetim.
Eşik min(gövde + pay + kor, u0): u0 yandaki duvara olan (donmuş) uzaklık. kor büyüse de eşik u0'da kalıyor, robot
önündeki duvara donmuş yerinden hep "u0 kadar uzak" göründüğü için kör yol kilidine dek sürünüyor.
python3 kose_donma.py TOHUM DENEME"""
import sys, random; sys.dont_write_bytecode = True
from pathlib import Path; C = str(Path(__file__).resolve().parents[3] / 'cekirdek'); sys.path[:0] = [C, C + '/testler']
from ortak import *
def sur(x0, y0, v, an, iz=False):
    m = Motor.metinden(dosya(), PROFIL); s = Sanal(m, x0, y0); don = None      # mekân 10 x 8, robot +x'e gider
    for i in range(280):
        if don is None and s.t >= an: don = s.x
        k = s.adim(v, durum=s.durum() if don is None else s.durum(x=don, vx=0.0, vy=0.0))
        if iz and i % 20 == 0: print(f"t={s.t:5.2f} gerçek x={s.x:.2f} bildirilen x={don or s.x:.2f} kör yol={m._konum.kayip:.2f} {k.karar} {k.vx:.2f} {k.neden}")
    return 10 - .4 - s.x                                                       # gövdenin duvara uzaklığı
if __name__ == "__main__":
    R = random.Random(int(sys.argv[1])); l = []
    for _ in range(int(sys.argv[2])):
        a = (R.uniform(7.5, 9), R.uniform(7.1, 7.5), R.uniform(.3, 1), R.uniform(.5, 2.5)); l.append((sur(*a), a))
    e = min(l); print(f"{len(l)} deneme, duvarı geçen {sum(q[0] < 0 for q in l)}, en kötü {-e[0]*100:.0f} cm, örnek {[round(q, 3) for q in e[1]]}")
    if len(sys.argv) > 3: sur(*e[1], iz=True)
