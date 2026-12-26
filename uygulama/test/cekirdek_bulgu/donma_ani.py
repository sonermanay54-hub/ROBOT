"""Donma anı ölçüm bloğunun ortasına gelirse kör yolun bir kısmı silinir. Çekirdek 0.4.0, yalnız benzetim."""
import sys, random, math; sys.dont_write_bytecode=True
from pathlib import Path; C=str(Path(__file__).resolve().parents[3]/'cekirdek'); sys.path[:0]=[C,C+'/testler']
from ortak import *
R=random.Random(int(sys.argv[1])); en=9; kotu=0; N=int(sys.argv[2]); ornek=None
for n in range(N):
    x0,v,an=R.uniform(4,7.5),R.uniform(.5,1.0),R.uniform(.5,2.5)
    m=Motor.metinden(dosya(),PROFIL); s=Sanal(m,x0,4); don=None      # duvar x=10, robot yarıçapı 0,40
    for i in range(160):
        if don is None and s.t>=an: don=s.x
        s.adim(v,durum=s.durum() if don is None else s.durum(x=don,vx=0.0,vy=0.0))
    a=10-.4-s.x
    if a<0: kotu+=1
    if a<en: en=a; ornek=(round(x0,3),round(v,3),round(an,3))
print(f"{N} deneme, duvarı geçen {kotu}, en kötü açıklık {en*100:.1f} cm, örnek (başlangıç x, hız, donma anı) {ornek}")
