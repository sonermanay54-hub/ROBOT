"""baglanti.uygula takilir: bekci ve durdur() ayni kilidi bekler."""
from ortak import *
import threading
class R:
    def __init__(s): s.o=[]; s.b=time.monotonic(); s.n=0
    def yaz(s,a): s.o.append((round(time.monotonic()-s.b,2),a))
    def durum_oku(s,t): return Durum(t,5,4,0,0.,0.,0.)
    def uygula(s,vx,*a):
        s.n+=1; s.yaz(("uygula",vx))
        if s.n==10: time.sleep(2.0); s.yaz("takilma bitti")
    def dur(s): s.yaz("dur")
r=R(); g=Gecit(Motor(kural()),r); g.komut_ver(1.,sira=1); g.baslat(); i=1; b=time.monotonic(); dugme=None
def bas_():
    time.sleep(1.0); t=time.monotonic(); g.durdur(); print("durdur() dondu, sure",round(time.monotonic()-t,2))
threading.Thread(target=bas_).start()
while time.monotonic()-b<3: i+=1; g.komut_ver(1.,sira=i); time.sleep(.03)
g.bitir(); o=r.o; j=[q for q in range(len(o)) if o[q][1]=="takilma bitti"][0]; print(o[j-3:j+4])
