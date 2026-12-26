"""Sınır programı çalışırken öldürülürse ne olur?  Geçit ayrı süreçte, robot ayrı süreçte; geçit SIGKILL ile öldürülür.
    python olum.py          Robot benzetimi son komutu sürdürür (kendi zaman aşımı yok) ve zaman aşımıyla ikinci kez."""
import math, multiprocessing as mp, os, signal, sys, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "cekirdek")]
from robot_siniri import Durum, Gecit, Motor, RobotProfili, kurallari_yukle
from robot_siniri.baglanti.temel import RobotBaglantisi
KS = kurallari_yukle(Path(__file__).with_name("kurallar") / "fuar-standi.json")

class Hat(RobotBaglantisi):
    def __init__(self, ortak, kuyruk): self.o, self.k = ortak, kuyruk
    def durum_oku(self, simdi):
        from datetime import datetime
        t, x, v = self.o[:]; return Durum(t=t, x=x, y=4.0, vx=v, vy=0.0, wz=0.0, insanlar=(), insan_t=t, saat=datetime(2026, 12, 26, 14, 0))
    def uygula(self, vx, vy, wz, eklemler): self.k.put(vx)
    def dur(self): self.k.put(0.0)

def gecit_sureci(o, k):
    g = Gecit(Motor(KS, RobotProfili(erisim=.7, fren=1.0)), Hat(o, k)); g.baslat()
    while True: g.komut_ver(vx=1.5); time.sleep(.05)

def dene(asim):
    o, k = mp.Array("d", [time.monotonic(), 2.0, 0.0]), mp.Queue(); p = mp.Process(target=gecit_sureci, args=(o, k), daemon=True); p.start()
    x, v, h, son, olum, bas = 2.0, 0.0, 0.0, time.monotonic(), None, time.monotonic()
    while True:
        time.sleep(.005); s = time.monotonic(); dt = min(.05, s - o[0])
        while not k.empty(): h, son = k.get(), s
        hedef = 0.0 if asim and s - son > asim else h; v += max(-1.2 * dt, min(2.0 * dt, hedef - v)); x += v * dt; o[:] = [s, x, v]
        if olum is None and x > 4.0: os.kill(p.pid, signal.SIGKILL); olum = (s, x)
        if olum and (v < .01 or s - olum[0] > 8 or x > 10): p.join(); return x - olum[1], s - olum[0], v
        if s - bas > 30: p.kill(); return None

if __name__ == "__main__":
    for ad, a in (("robotun kendi zaman aşımı yok", None), ("robotta 0,5 s zaman aşımı var", .5)): print(ad, "-> öldürüldükten sonra gidilen yol %.2f m, süre %.1f s, son hız %.2f m/s" % dene(a))
