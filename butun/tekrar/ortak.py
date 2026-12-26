import sys, math, json, time
from pathlib import Path; R=str(Path(__file__).resolve().parents[2])
sys.path[:0]=[R+"/cekirdek",R+"/algilama"]; sys.dont_write_bytecode=True
import numpy as np
from robot_siniri import *
from robot_siniri.motor import *
from robot_siniri.kurallar import kurallari_coz
from robot_siniri.gecit import Gecit
from robot_algilama import *
from robot_algilama.algilayici import Kutu
from robot_algilama.kaynak import Sonuc
class Saat:
    t=100.0
    def __call__(s): return s.t
class Robot:
    """gercek x,y,yon; rapor(self)->Durum. gecikme .15, hizlanma 2, fren .8"""
    def __init__(s,saat,x,y,yon=0.,rapor=None):
        s.saat,s.x,s.y,s.yon,s.v,s.w=saat,x,y,yon,(0.,0.),0.; s.k=[(-1e9,0.,0.,0.)]; s.rapor=rapor; s.yol=0
    def durum(s): return Durum(s.saat(),s.x,s.y,s.yon,s.v[0],s.v[1],s.w)
    def durum_oku(s,t): d=s.durum(); return s.rapor(s,d) if s.rapor else d
    def uygula(s,vx,vy,wz,e): s.k.append((s.saat(),vx,vy,wz))
    def dur(s): s.uygula(0.,0.,0.,{})
    def kapat(s): pass
    def ilerle(s,dt=.05,n=5):
        t0=s.saat.t
        for i in range(n):
            h=dt/n; t=t0+(i+1)*h
            k=[q for q in s.k if q[0]<=t-.15+1e-9][-1]
            dx,dy=k[1]-s.v[0],k[2]-s.v[1]; u=math.hypot(dx,dy)
            a=2. if math.hypot(k[1],k[2])>=math.hypot(*s.v) else .8
            f=min(1,a*h/u) if u else 0
            s.v=(s.v[0]+f*dx,s.v[1]+f*dy); s.w+=max(-2*h,min(2*h,k[3]-s.w)); s.yon+=s.w*h
            c,q=math.cos(s.yon),math.sin(s.yon); s.x+=(c*s.v[0]-q*s.v[1])*h; s.y+=(q*s.v[0]+c*s.v[1])*h
            s.yol+=math.hypot(*s.v)*h
        s.saat.t=t0+dt
    @property
    def surat(s): return math.hypot(*s.v)
def kural(*k,w=10.,d=8.):
    return kurallari_coz(json.dumps(dict(surum="0.1",mekan=dict(ad="m",genislik=w,derinlik=d),kurallar=[dict(id=f"k{i}",ad=f"k{i}",etkin=True,**q) for i,q in enumerate(k)])))
def insan(dur=1.,yav=2.): return dict(tur="insan_mesafesi",dur=dur,yavasla=yav)
def yasak(*c): return dict(tur="yasak_alan",cokgen=[list(q) for q in c])
class KameraS:
    def __init__(s): s.neden=None
    def kusur(s): return None
def zemin(g=10.,d=8.,kam=(5.,-1.6,3.2,25),W=960,H=540,noktalar=None):
    kx,ky,kz,e=kam; e=math.radians(e); f=W/2/math.tan(math.radians(39))
    Rm=np.array([[1,0,0],[0,-math.sin(e),-math.cos(e)],[0,math.cos(e),-math.sin(e)]])
    def px(x,y,z=0.):
        p=Rm@(np.array([x,y,z])-(kx,ky,kz)); return f*p[0]/p[2]+W/2,f*p[1]/p[2]+H/2
    k4=noktalar or [(.25*g,.3*d),(.75*g,.3*d),(.75*g,.8*d),(.25*g,.8*d)]
    return Zemin([px(*p) for p in k4],k4,(W,H))
