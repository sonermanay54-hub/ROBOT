"""Robot yürürken durdurulup 3 s veya daha çok beklenirse konum boş yere kilitleniyor: durma sırasında Gecit
motora ölçüm vermiyor. Çekirdek 0.4.0, yalnız benzetim."""
import sys; sys.dont_write_bytecode=True
from pathlib import Path; C=str(Path(__file__).resolve().parents[3]/'cekirdek'); sys.path[:0]=[C,C+'/testler']
from ortak import *
from robot_siniri.motor import Motor
from robot_siniri.gecit import Gecit
import inspect
class Bag:
    zaman_asimi=.5
    def __init__(s): s.h=(0,0,0)
    def durum_oku(s,t): return S.durum()
    def uygula(s,vx,vy,wz,e=None): s.h=(vx,vy,wz)
    def dur(s): s.h=(0,0,0)
def dene(kes, sn):
    global S
    m=Motor.metinden(dosya(hiz(1.0)),PROFIL); S=Sanal(m,2,4); b=Bag(); g=Gecit(m,b,saat=lambda:S.t)
    n=0
    def tur(ver):
        nonlocal n
        n+=1
        if ver: g.komut_ver(vx=.8,sira=n)
        k=g.adim(); S.kuyruk.append((S.t+S.gecikme,b.h))
        for _ in range(5): S._fizik()
        return k.neden
    for _ in range(50): tur(True)
    if kes=='acil': g.durdur()
    for _ in range(int(sn/.05)): tur(False)
    if kes=='acil': g.devam()
    return {tur(True) for _ in range(20)}
for a in ('acil','komut gelmiyor'):
    for s in (1,3,10): print(a,s,dene(a,s))
