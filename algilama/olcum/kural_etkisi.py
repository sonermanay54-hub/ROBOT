"""Kaçırmalar kuralı nasıl etkiliyor?  python kural_etkisi.py KLASOR 0|1 [0|1]
Yürüyen üç insanın kareleri (10 kare/s) + sanal robot + çekirdekteki motor. Robot karede görünmez.
Algılamalı satırlarda, kamera robotun çevresini görmüyorsa durma denetimi de açıktır (InsanliBaglanti)."""
import glob, json, math, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from olc import KOSELER, webcam
from robot_algilama import InsanliBaglanti, Takip, YoloxAlgilayici, Zemin
from robot_siniri import Durum, Insan, Komut, Motor
KURAL = json.dumps({"surum": "0.1", "mekan": {"ad": "Oda", "genislik": 8.0, "derinlik": 7.8}, "kurallar": [{"id": "k", "tur": "insan_mesafesi", "ad": "Uzak dur", "etkin": True, "yavasla": 1.5, "dur": 0.7}, {"id": "h", "tur": "hiz_siniri", "ad": "Yavaş", "etkin": True, "azami_hiz": 0.4}]})
GECIKME = 0.20      # kamera + algılama
HIZ = 0.4           # robotun hızı, m/s

def hazirla(klasor, n):
    fs = sorted(glob.glob(f"{klasor}/dizi{n}_*.json")); J = [json.load(open(f)) for f in fs]; rn = np.random.default_rng(n)
    alg = YoloxAlgilayici(Path(__file__).resolve().parents[1] / "model/yolox_tiny.onnx", islemci=True, ip=2)
    z = Zemin([np.add(J[0]["kare"][a], rn.normal(0, 2, 2)) for a in KOSELER], [tuple(map(float, a.split(","))) for a in KOSELER], (960, 540))
    B = [[(k, z.yerler(k)) for k in alg.bul(webcam(cv2.imread(f[:-4] + "png"), "dizi", rn))] for f in fs]
    global CEVRE; CEVRE = InsanliBaglanti(None, type("K", (), {"zemin": z}), Motor.metinden(KURAL), duvar=("sol", "sag", "uzak", "yakin")); CEVRE.r = CEVRE.cevre()
    return [[(i["x"], i["y"]) for i in j["insanlar"]] for j in J], B

def kos(G, B, bas, yon, kaynak, tutma, kacir, tohum):
    """Döner: (robot dur mesafesinin içinde ilerlerken geçen süre, gidilen yol, en küçük aralık [robot hareketliyken])."""
    m, tk, rn = Motor.metinden(KURAL), Takip(tutma, min(tutma, .5)), np.random.default_rng(tohum); x, y = bas; v = 0.0; kuyruk = []; ihlal = yol = 0.0; en = 9.0; ins = (); son = -1; sirali = []; dt = .05
    for f in range(len(B)):          # kareler gerçekleşme anına göre takipten geçer
        t = f / 10; bul = [b for b in B[f] if rn.random() >= kacir]
        sirali.append((t, [Insan(px, py) for px, py in G[f]] if kaynak == "gercek" else tk.guncelle(t, bul)))
    for a in range(int(len(B) / 10 / dt)):
        t = a * dt; f = int(round((t - GECIKME) * 10 - .499))
        if f >= 0:
            t0, y0 = sirali[f]
            if kaynak == "gercek": ins = tuple(y0)
            else:
                ins = []
                for yer, *_ in y0:
                    for n in yer:
                        u = math.hypot(n.x - x, n.y - y); k = max(0, u - n.pay) / u if u else 0; ins.append(Insan(x + (n.x - x) * k, y + (n.y - y) * k))
                ins = tuple(ins) if CEVRE._cevre_gorunuyor(x, y, CEVRE.r) else None
        c = m.karar_ver(t, Durum(t=t, x=x, y=y, yon=yon, vx=v, vy=0.0, wz=0.0, insanlar=ins if f >= 0 else None, insan_t=sirali[f][0] if f >= 0 else None), Komut(HIZ, 0, 0, t=t, sira=a))
        kuyruk.append(c.vx); h = kuyruk[max(0, len(kuyruk) - 4)]; v = min(h, v + 1.5 * dt) if h > v else max(h, v - .8 * dt); x += v * math.cos(yon) * dt; y += v * math.sin(yon) * dt; yol += v * dt
        g = G[min(len(G) - 1, int(t * 10))]; ar = min(math.hypot(p[0] - x, p[1] - y) for p in g) - .65
        if v > .05: en = min(en, ar); ihlal += dt * (ar < .7)
    return ihlal, yol, en

if __name__ == "__main__":
    n = int(sys.argv[2]); tek = int(sys.argv[3]) if len(sys.argv) > 3 else None; G, B = hazirla(sys.argv[1], n); izgara = [(x / 4, y / 4) for x in range(2, 31) for y in range(2, 30)]; gor = [p for p in izgara if CEVRE._cevre_gorunuyor(*p, CEVRE.r)]
    print(f"zeminin %{100 * len(gor) / len(izgara):.0f} kadarında robotun çevresi görünüyor"); yerler = [(gor[i * len(gor) // 12], a) for i in range(12) for a in (0, math.pi / 2, math.pi, -math.pi / 2)]
    kisi = sum(map(len, G)); print(f"dizi{n}: {len(G)} kare, {kisi} kişi, {sum(map(len, B))} kutu, {len(yerler)} deneme")
    for s, (ad, k) in enumerate((("gerçek konum", ("gercek", 0, 0)), ("algılama, tutma 3 s", ("a", 3, 0)), ("algılama, tutma yok", ("a", 0, 0)), ("%30 fazladan kaçırma, tutma 3 s", ("a", 3, .3)), ("%30 fazladan kaçırma, tutma yok", ("a", 0, .3)), ("%60, tutma 3 s", ("a", 3, .6)), ("%60, tutma yok", ("a", 0, .6)), ("kör (hiç bulmuyor)", ("a", 0, 1.0)))):
        if tek is not None and s % 2 != tek: continue
        R = [kos(G, B, b, a, *k, i) for i, (b, a) in enumerate(yerler)]
        print(f"  {ad:34} mesafe içinde hareketli {sum(r[0] for r in R):5.1f} s, en yakın {min(r[2] for r in R):+.2f} m, toplam yol {sum(r[1] for r in R):5.1f} m")
