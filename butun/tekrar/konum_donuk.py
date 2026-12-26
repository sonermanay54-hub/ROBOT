"""Konum/yon algisi donuk ama damgasi taze."""
from ortak import *
from dataclasses import replace
def kos(rapor,ks,hedef,x,y,yon,vx=1.,n=400,wz=0.):
    s=Saat(); r=Robot(s,x,y,yon,rapor); m=Motor(ks); g=Gecit(m,r,saat=s); en=9; al=set(); nd={}
    for i in range(n):
        g.komut_ver(vx,0,wz,sira=i+1); k=g.adim(); nd[k.neden]=nd.get(k.neden,0)+1
        if k.alarm: al.add(k.alarm)
        r.ilerle()
        if r.surat>.05: en=min(en,hedef(r.x,r.y))
    return dict(en_yakin_merkez=round(en,2),son=(round(r.x,2),round(r.y,2)),alarm=al,neden=nd)
ks=kural(insan(),yasak((7,0),(10,0),(10,8),(7,8)))
P=(6.5,4)
def ins(d): return replace(d,insanlar=(Insan(*P),),insan_t=d.t)
ku=lambda x,y: 7-x
print("dogru     ",kos(lambda r,d:replace(d,insanlar=(),insan_t=d.t),ks,ku,2,4,0))
def don(r,d,hiz=True):
    if r.x>3: d=replace(d,x=3.,y=4.); 
    if r.x>3 and not hiz: d=replace(d,vx=0.,vy=0.)
    return d
for h in (True,False):
    print("konum donuk hiz",h,kos(lambda r,d:replace(don(r,d,h),insanlar=(),insan_t=d.t),ks,ku,2,4,0,n=160))
    print("  + insan (merkez arasi, sinir 1.65)",kos(lambda r,d:ins(don(r,d,h)),kural(insan()),lambda x,y:math.hypot(x-P[0],y-P[1]),2,4,0,n=90))
for a in (30,60,90,180):
    print("yon yanlis",a,kos(lambda r,d:replace(d,yon=d.yon+math.radians(a),insanlar=(),insan_t=d.t),ks,ku,2,4,0,n=160))
    print("  + insan",kos(lambda r,d:ins(replace(d,yon=d.yon+math.radians(a))),kural(insan()),lambda x,y:math.hypot(x-P[0],y-P[1]),2,4,0,n=160))
