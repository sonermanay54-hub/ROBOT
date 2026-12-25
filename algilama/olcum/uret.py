"""Geliştirme kareleri: CIKTI=klasor python uret.py 0   (0..3, dört parça; bpy gerekir)"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); import sahne; from sahne import *
CIKTI=os.environ.get('CIKTI','kareler')
TUR=dict(normal=70,siper=30,karanlik=25,cocuk=25,kalabalik=15,ayna=20,bos=15)
def isler():
    l=[]
    for t,n in TUR.items(): l+=[(t,i) for i in range(n)]
    random.Random(5).shuffle(l); return l
def bilgi(o,ad,x,y,h):
    g,a,k=gorunurluk(o); return dict(ad=ad,x=x,y=y,boy=h,gorunen=round(g,3),ayak=round(a,3),kutu=[round(v,1) for v in k])
def ortak(d): d['kare']={f'{x},{y}':izdusum(x,y) for x in range(0,9) for y in range(0,9)}; d['kamera']=[*sahne.KAM,math.degrees(sahne.EGIM)]; return d
def tekkare(t,i):
    yol=f'{CIKTI}/{t}_{i:03d}'
    if os.path.exists(yol+'.json'): return
    rn=random.Random(f'{t}{i}'); kamera(rn.uniform(2.0,2.6),rn.uniform(20,28))
    kur(ayna=t=='ayna',siper=t=='siper',karanlik=.035 if t=='karanlik' else 1,seed=rn.randrange(999),orn=4)
    n={'kalabalik':9,'bos':0}.get(t,rn.randint(1,3)); hv=COCUK if t=='cocuk' else YETISKIN; kisi=[];yer=[]
    for ad in rn.sample(hv,min(n,len(hv))):
        k=yukle(ad); me=pozla(k,rn.random()); k.mesh.hide_render=True; k.mesh.hide_viewport=True
        for _ in range(200):
            y=rn.uniform(1.5,7.2); y=rn.uniform(3.8,5.2) if t=='siper' else y; gen=.62*(y+.3); x=4+rn.uniform(-gen,gen)
            if t=='siper': x=rn.uniform(2.6,5.4)
            if .2<x<7.8 and all(math.hypot(x-a,y-b)>.6 for a,b in yer): break
        yer.append((x,y)); kisi.append((koy(me,x,y,rn.uniform(0,6.28)),ad,x,y,max(v.co.z for v in me.vertices)))
    bpy.context.view_layer.update(); d=ortak(dict(tur=t,i=i,insanlar=[bilgi(*k) for k in kisi])); ciz(yol+'.png'); json.dump(d,open(yol+'.json','w'))
def dizi(no,p,P,N=80):
    kamera(2.3,24); s=kur(siper=no==1,seed=no+3,orn=4); rn=random.Random(no); ks=[]
    yollar=[((1.0,2.6),(7.2,5.0)),((6.5,6.6),(2.0,4.6)),((3.6,7.0),(4.4,1.6))]
    for ad,(a,b) in zip(['Male_Adult_03','Female_Adult_07','Male_Adult_11'],yollar):
        k=yukle(ad); kal=[pozla(k,j/12) for j in range(12)]; k.mesh.hide_render=True; k.mesh.hide_viewport=True; ks.append((ad,a,b,kal))
    for f in range(p,N,P):
        yol=f'{CIKTI}/dizi{no}_{f:03d}'
        if os.path.exists(yol+'.json'): continue
        os_=[]
        for ad,a,b,kal in ks:
            L=math.hypot(b[0]-a[0],b[1]-a[1]); g=f/10*1.0; g=g%(2*L); ileri=g<L; u=(g if ileri else 2*L-g)/L
            x=a[0]+u*(b[0]-a[0]);y=a[1]+u*(b[1]-a[1]); yon=math.atan2(b[1]-a[1],b[0]-a[0])+(0 if ileri else math.pi)+math.pi/2
            me=kal[int(f/10/1.1*12)%12]; os_.append((koy(me,x,y,yon),ad,x,y,1.75))
        bpy.context.view_layer.update(); d=ortak(dict(tur=f'dizi{no}',i=f,insanlar=[bilgi(*o) for o in os_])); ciz(yol+'.png'); json.dump(d,open(yol+'.json','w'))
        for o in os_: D.objects.remove(o[0])
p=int(sys.argv[1]) if __name__=="__main__" else 0
if __name__=="__main__":
  for t,i in isler()[p::4]: tekkare(t,i)
  for n in (0,1): dizi(n,p,4)
