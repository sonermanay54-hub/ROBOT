import signal; signal.signal(signal.SIGHUP, signal.SIG_IGN)
"""Ayrı tutulan sınama kümesi: ayar yapılırken hiç bakılmayan kişiler, odalar, kameralar."""
import sys,os; sys.argv=[sys.argv[0],'99']+sys.argv[1:]
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import sahne; from sahne import *
CIKTI=os.environ.get('CIKTI','kareler')
from uret import bilgi, ortak
KIS=['Business_Female_02','Business_Male_03','Medical_Female_01','Sports_Male_02','Chef_Female_01','Delivery_Male_01','Construction_Male_04','Security_Female_01']
GRUP=['normal']*4+['siper']*3+['karanlik']*2+['kalabalik']+['carsaf']*2; N=10
def grup(g):
    t=GRUP[g]; rn=random.Random(f'son{g}'); kamera(rn.uniform(1.9,2.7),rn.uniform(19,29),rn.uniform(3.2,4.8))
    for i in range(N):
        yol=f'{CIKTI}/{t}_{g:02d}{i}'; kn=random.Random(f'son{g}-{i}')
        if os.path.exists(yol+'.json'): continue
        kur(siper=t=='siper',karanlik=.035 if t=='karanlik' else 1,seed=7000+g,orn=4); kisi=[];yer=[]
        n=0 if i==0 else {'kalabalik':8}.get(t,kn.randint(1,3)); ad_=kn.sample(KIS,n)
        if t=='carsaf' and i: ad_=['Female_Adult_10']+ad_[:1]
        for ad in ad_:
            k=yukle(ad); me=pozla(k,kn.random()); k.mesh.hide_render=True; k.mesh.hide_viewport=True
            for _ in range(300):
                y=kn.uniform(3.8,5.2) if t=='siper' else kn.uniform(1.8,7.2); gen=.6*(y+.3); x=kn.uniform(2.6,5.4) if t=='siper' else sahne.KAM.x+kn.uniform(-gen,gen)
                if .2<x<7.8 and all(math.hypot(x-a,y-b)>.6 for a,b in yer): break
            yer.append((x,y)); kisi.append((koy(me,x,y,kn.uniform(0,6.28)),ad,x,y,max(v.co.z for v in me.vertices)))
        bpy.context.view_layer.update(); d=ortak(dict(tur=t,i=g*10+i,bos=f'{t}_{g:02d}0',insanlar=[bilgi(*k) for k in kisi])); ciz(yol+'.png'); json.dump(d,open(yol+'.json','w'))
if __name__=='__main__':
    p=int(sys.argv[2]); os.makedirs(CIKTI,exist_ok=True)
    for g in range(p,len(GRUP),4): grup(g)
