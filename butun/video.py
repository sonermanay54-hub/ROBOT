"""Yan yana video: solda sınır yok, sağda insanları yalnız kameradan bulan sınır. Aynı oda, aynı insanlar, aynı kumanda.
    python video.py cikti.mp4 [tohum] [sure] [kisi]"""
import sys, numpy as np, cv2, imageio.v2 as iio
from PIL import Image, ImageDraw, ImageFont
from kos import YUKSEK, kos, B
from benzetim import mujoco
YF = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf"
F = {(b, k): ImageFont.truetype(YF % ("-Bold" if k else ""), b) for b in (17, 20, 26, 30) for k in (0, 1)}
KR, YS, SR, GR = (208, 52, 44), (30, 132, 73), (230, 170, 30), (90, 98, 108)

def cek(kip, tohum, sure, kisi):
    c = mujoco.MjvCamera(); c.lookat[:] = (5, 3.9, .5); c.distance, c.azimuth, c.elevation = 8.6, 78, -27; K = []
    en = [9.0]
    def cb(t, r, kaynak, karar, kare, o):
        if round(t / .05) % 2: return
        ana = r.kare(None, c, 960, 540)[:, :, ::-1]; web = None
        if kaynak:
            web = kare.copy()
            for _, tutulan, k in kaynak._sonuc.insanlar or ():
                cv2.rectangle(web, (int(k.x1), int(k.y1)), (int(k.x2), int(k.y2)), (30, 170, 230) if tutulan else (70, 190, 70), 3)
            web = web[:, :, ::-1]
        ger = o["iz"][-1][3] if o["iz"] else 9.0; en[0] = min(en[0], ger)
        K.append((t, ana, web, karar.neden if karar else "", karar.karar if karar else "yok", r.surat, ger, o["carpma"] > 0))
    o = kos(kip, "insana", tohum, sure=sure, kisi=kisi, kam=YUKSEK, kare_cb=cb); return K, o

def yaz(d, yer, m, b=20, k=0, r=(25, 30, 36)): d.text(yer, m, font=F[b, k], fill=r)
v2 = lambda x: f"{x:.1f}".replace(".", ",")

def birlestir(a, b):
    s = Image.new("RGB", (1280, 800), (246, 247, 249)); d = ImageDraw.Draw(s); w, h = 630, 354
    for x, (t, ana, web, neden, kar, hiz, ger, carp), ad in ((5, a, "Sınır yok"), (645, b, "Robot Sınırı açık, yalnız kamera izliyor")):
        yaz(d, (x + 8, 10), ad, 26, 1); s.paste(Image.fromarray(cv2.resize(ana, (w, h), interpolation=cv2.INTER_AREA)), (x, 50))
        r, m = ((KR, "İnsana çarptı") if carp else (GR, "Komut olduğu gibi gidiyor")) if kar == "yok" else ((KR, "Dur: ") if kar == "dur" else (SR, "Yavaş: ") if kar == "yavaslat" else (YS, "Gidebilir"))
        if kar in ("dur", "yavaslat"): m += neden
        d.rectangle((x, 404, x + w, 442), fill=r)
        while d.textlength(m, font=F[20, 1]) > w - 20: m = m[:-2] + "…" if not m.endswith("…") else m[:-3] + "…"
        yaz(d, (x + 10, 411), m, 20, 1, (255, 255, 255))
    x = 13; yaz(d, (x, 462), "Aynı oda, aynı hedefler,", 20); yaz(d, (x, 488), "kumanda ikisinde de robotu insanın üstüne sürüyor.", 20)
    for i, (ad, q) in enumerate((("Sınır yok", a), ("Robot Sınırı", b))):
        y = 538 + 78 * i; yaz(d, (x, y), ad, 20, 1); u = "3 m'den uzak" if q[6] > 3 else f"{v2(q[6])} m"
        yaz(d, (x, y + 28), f"Hız {v2(q[5])} m/s     İnsana gerçek uzaklık: {u}", 20, 0, KR if q[6] < .5 and q[5] > .05 else (25, 30, 36))
    yaz(d, (x, 712), "Yeşil kutu: kameranın bulduğu insan.  Sarı kutu: az önce", 17, 0, GR); yaz(d, (x, 734), "gördüğü yer, 3 saniye daha hesaba katılıyor.", 17, 0, GR)
    yaz(d, (x, 768), "Bilgisayar benzetimi. Prototip, sertifikalı güvenlik ürünü değil.", 17, 1, GR)
    s.paste(Image.fromarray(cv2.resize(b[2], (590, 332), interpolation=cv2.INTER_AREA)), (685, 455)); d.rectangle((685, 455, 1274, 786), outline=GR, width=2)
    return np.array(s)

if __name__ == "__main__":
    c, T, S, N = sys.argv[1], *(int(v) for v in (sys.argv[2:] + ["0", "15", "2"][len(sys.argv) - 2:]))
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as p: (a, oa), (b, ob) = [f.result() for f in [p.submit(cek, k, T, S, N) for k in ("yok", "kamera")]]
    with iio.get_writer(c, fps=10, codec="libx264", quality=8, macro_block_size=16) as w:
        for q in zip(a, b): w.append_data(birlestir(*q))
    for o in (oa, ob): print({k: v for k, v in o.items() if k != "iz"})
