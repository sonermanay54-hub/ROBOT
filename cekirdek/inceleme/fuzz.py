"""Robot Sınırı için saldırgan rastgele deneme (fuzz).

Kullanım:  python fuzz.py --bolum 300 --tohum 1 --surec 3 --kip taze
           python fuzz.py --kip geometri --bolum 20000
Gerekli:   pip install numpy shapely

Motorun hiçbir geometri veya hareket kodunu KULLANMAZ: hareket modeli burada,
uzaklık denetimi shapely iledir. Aynı --kip ve --tohum aynı bölümleri üretir
(--surec yalnızca paylaştırır; sonuç süreç sayısından bağımsızdır).

Hareket kipleri (hepsinde robot tam profildeki gibi fren yapar ve gecikir):
  taze      veri taze, döngü düzgün, hızlanma 0,8 veya 2 m/s2
  ani       taze veri, ama robot çok çabuk hızlanır (50 m/s2)
  bayat     konum verisi 0..0,45 s eski ya da örnekle-tut
  atlama    döngü bazen 0,10..0,25 s gecikir; 0,10 s'de geçidin bekçisi durdurur
  hizsiz    bağlantı ölçülen hızı yanlışlıkla hep 0 bildiriyor
  gurultu   konum +-2 cm, yön +-0,02 rad, hız +-0,05 m/s gürültülü
  dar       taze veri, robot sınıra 0,40..0,50 m kala başlar (pay bölgesi)
  kose_*    (taze, ani, bayat, hizsiz) tek kutunun köşesi: önce boşluktan ileri
            koş, sonra yana dön. Yoldaki (gecikmedeki) komutları unutan motoru yakalar
Diğer: geometri (shapely ile fark), girdi (tuhaf değerler, sözleşme değişmezleri)
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HAREKET = ("taze", "ani", "bayat", "atlama", "hizsiz", "gurultu", "dar")
KOSE = ("kose_taze", "kose_ani", "kose_bayat", "kose_hizsiz")
FIZIK_DT = 0.005
TOLERANS = 0.002        # m, sayısal hareket hatası payı


def paketi_yukle(yol):
    sys.path.insert(0, str(yol))
    import robot_siniri.geometri as g
    import robot_siniri.motor as m
    return m, g


# ---- rastgele dünya ----------------------------------------------------------
def rastgele_cokgen(r, cx, cy, boy):
    """Yıldız biçimli (çoğu içbükey), ince şerit, çok küçük, L veya çok köşeli."""
    tur = r.choice(["yildiz", "yildiz", "serit", "minik", "L", "kosebol"])
    if tur in ("yildiz", "kosebol"):
        n = r.randint(3, 9) if tur == "yildiz" else 40
        ac = sorted(r.uniform(0, 2 * math.pi) for _ in range(n))
        return [[cx + boy * q * math.cos(a), cy + boy * q * math.sin(a)]
                for a in ac for q in [r.uniform(0.2, 1.0) if tur == "yildiz" else 1.0]]
    if tur == "L":
        k = boy * r.uniform(0.1, 0.5)
        c = [[0, 0], [boy, 0], [boy, k], [k, k], [k, boy], [0, boy]]
    else:
        e, b = (0.02, boy * 1.5) if tur == "serit" else (0.03, 0.03)
        c = [[0, 0], [b, 0], [b, e], [0, e]]
    a = r.uniform(0, 2 * math.pi)
    return [[cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)] for x, y in c]


def dunya(r):
    W, D, kural = 7.0, 6.0, []
    for i in range(r.randint(0, 3)):
        kural.append({"id": f"y{i}", "tur": "yasak_alan", "ad": "Y", "etkin": True,
                      "cokgen": rastgele_cokgen(r, r.uniform(0, W), r.uniform(0, D), r.uniform(0.3, 1.6))})
    if r.random() < 0.5:
        x = r.uniform(3.0, 4.2)
        kural.append({"id": "i0", "tur": "izinli_alan", "ad": "I", "etkin": True,
                      "cokgen": [[-1, 0.5], [x + 0.7, 0.5], [x + 0.7, 5], [-1, 5]]})
        kural.append({"id": "i1", "tur": "izinli_alan", "ad": "I", "etkin": True,
                      "cokgen": [[x - 0.7, 1], [8, 0], [8, 6.5], [x - 0.7, 4]]})
    insanlar = []
    if r.random() < 0.4:
        d = r.uniform(0.2, 0.8)
        kural.append({"id": "n", "tur": "insan_mesafesi", "ad": "N", "etkin": True,
                      "dur": d, "yavasla": d + r.uniform(0.1, 1.0)})
        insanlar = [(r.uniform(0, W), r.uniform(0, D)) for _ in range(r.randint(1, 3))]
    return W, D, kural, insanlar


class Robot:
    """Bağımsız hareket modeli: gecikme kuyruğu, vektörel fren, dönüş freni."""

    def __init__(self, x, y, yon, p, hizlanma):
        self.x, self.y, self.a, self.p, self.h = x, y, yon, p, hizlanma
        self.vx = self.vy = self.w = 0.0
        self.t, self.kuyruk, self.hedef, self.iz = 0.0, [], (0.0, 0.0, 0.0), [(x, y)]

    def ver(self, komut):
        self.kuyruk.append((self.t + self.p.gecikme, komut))

    def ilerle(self, sure):
        for _ in range(round(sure / FIZIK_DT)):
            while self.kuyruk and self.kuyruk[0][0] <= self.t + 1e-9:
                self.hedef = self.kuyruk.pop(0)[1]
            hx, hy, hw = self.hedef
            dx, dy = hx - self.vx, hy - self.vy
            fark = math.hypot(dx, dy)
            hizlaniyor = math.hypot(hx, hy) > math.hypot(self.vx, self.vy)
            en_cok = (self.h if hizlaniyor else self.p.fren) * FIZIK_DT
            k = 1.0 if fark <= en_cok else en_cok / fark
            ovx, ovy, ow = self.vx, self.vy, self.w
            self.vx, self.vy = self.vx + k * dx, self.vy + k * dy
            m = self.p.donus_freni * FIZIK_DT
            self.w += max(-m, min(m, hw - self.w))
            mvx, mvy, mw = (ovx + self.vx) / 2, (ovy + self.vy) / 2, (ow + self.w) / 2
            c, s = math.cos(self.a + mw * FIZIK_DT / 2), math.sin(self.a + mw * FIZIK_DT / 2)
            self.x += (c * mvx - s * mvy) * FIZIK_DT
            self.y += (s * mvx + c * mvy) * FIZIK_DT
            self.a += mw * FIZIK_DT
            self.t += FIZIK_DT
            self.iz.append((self.x, self.y))


def bolum(arg):
    """Tek bölüm. (kip, tohum, ihlaller{ad: metre}, sayaçlar) döndürür."""
    kip, tohum, adim = arg
    r = random.Random(f"{kip}:{tohum}")
    P = M.RobotProfili()
    for _ in range(200):
        W, D, kural, insanlar = dunya(r)
        ham = json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": W, "derinlik": D}, "kurallar": kural})
        motor = M.Motor.metinden(ham, P)
        if motor.kural_ozeti is None:
            continue
        yasak = {k["id"]: Polygon(k["cokgen"]) for k in kural if k["tur"] == "yasak_alan"}
        izin = [Polygon(k["cokgen"]) for k in kural if k["tur"] == "izinli_alan"]
        ic = {"mekan": box(0, 0, W, D)}
        if izin:
            ic["izinli"] = unary_union(izin)
        x, y = r.uniform(0.6, W - 0.6), r.uniform(0.6, D - 0.6)
        q, pay = Point(x, y), 0.55
        if kip == "dar":                         # en yakın sınıra 0,405..0,5 m kalan nokta
            sinir = unary_union([c.boundary for c in list(yasak.values()) + [ic["mekan"]] + izin])
            u, yeni = r.uniform(0.405, 0.5), sinir.interpolate(sinir.project(q))
            o = u / max(1e-6, yeni.distance(q))
            x, y = yeni.x + (x - yeni.x) * o, yeni.y + (y - yeni.y) * o
            q, pay = Point(x, y), 0.404
            if not (0.404 < x < W - 0.404 and 0.404 < y < D - 0.404):
                continue
        dur = next((k["dur"] for k in kural if k["tur"] == "insan_mesafesi"), 0)
        if (all(c.distance(q) > pay for c in yasak.values())
                and (not izin or any(c.contains(q) and c.boundary.distance(q) > pay for c in izin))
                and all(math.hypot(x - a, y - b) > dur + 0.75 for a, b in insanlar)):
            break
    else:
        return kip, tohum, {}, Counter(yer_yok=1)

    robot = Robot(x, y, r.uniform(-4, 4), P,
                  50.0 if kip in ("ani", "hizsiz") else r.choice([0.8, 2.0]))
    # Saldırgan sürücü: hedefe koşar, yön ve dönüşü gecikmeye denk aralıklarla çevirir.
    hedefler = [c for p in yasak.values() for c in p.exterior.coords] + insanlar + [
        (0, 0), (W, 0), (W, D), (0, D), (W / 2, 0), (0, D / 2)]
    hedef, bicim, tut, komut = r.choice(hedefler), r.randrange(5), 0, (0, 0, 0)
    ornek, say = None, Counter()
    for i in range(adim):
        if r.random() < 0.02:
            hedef, bicim = r.choice(hedefler), r.randrange(5)
        if tut <= 0:
            tut = r.choice([1, 1, 2, 3, 4, 5, 8, 12])
            a = math.atan2(hedef[1] - robot.y, hedef[0] - robot.x) - robot.a
            isaret = r.choice([-1, 1])
            if bicim == 0:                       # doğruca hedefe
                komut = (math.cos(a), math.sin(a), 0.0)
            elif bicim == 1:                     # 45 derece sağ/sol salınım
                komut = (math.cos(a + isaret * 0.8), math.sin(a + isaret * 0.8), -isaret * 1.0)
            elif bicim == 2:                     # tam rastgele uç değerler
                komut = (r.choice([-1.5, -1, 0, 1, 1.5]), r.choice([-1, 0, 1]), r.choice([-2, -1, 0, 1, 2]))
            elif bicim == 3:                     # önce dön, sonra koş
                komut = r.choice([(0, 0, isaret), (math.cos(a), math.sin(a), 0), (1, 0, 0)])
            else:                                # yana doğru vur-kaç
                b = a + r.choice([-1.57, 0, 1.57, 3.14])
                komut = (math.cos(b), math.sin(b), r.choice([-1, 0, 1]))
        tut -= 1
        g_ = (lambda s: r.uniform(-s, s)) if kip == "gurultu" else (lambda s: 0.0)
        yeni = (robot.t, robot.x + g_(.02), robot.y + g_(.02), robot.a + g_(.02),
                robot.vx + g_(.05), robot.vy + g_(.05), robot.w + g_(.05))
        if kip == "hizsiz":
            yeni = yeni[:4] + (0.0, 0.0, 0.0)
        if ornek is None or kip != "bayat" or robot.t - ornek[0] > 0.44 or r.random() < 0.15:
            ornek = yeni
        d = M.Durum(*ornek, insanlar=tuple(M.Insan(a, b, 0.0) for a, b in insanlar), insan_t=robot.t)
        k = motor.karar_ver(robot.t, d, M.Komut(*map(float, komut), t=robot.t, sira=i))
        say[k.karar] += 1
        if "İç hata" in k.neden or "Elle" in k.neden:
            say[k.neden.split(":")[0]] += 1
        robot.ver((k.vx, k.vy, k.wz))
        sure = r.choice([.05, .05, .05, .1, .25]) if kip == "atlama" else P.dongu
        robot.ilerle(min(sure, P.en_uzun_dongu))
        if sure > P.en_uzun_dongu:               # geçidin bekçisi araya girer
            robot.ver((0.0, 0.0, 0.0))
            robot.ilerle(sure - P.en_uzun_dongu)
    robot.ver((0.0, 0.0, 0.0))
    robot.ilerle(2.0)

    iz = shapely.points(np.array(robot.iz))
    # Sınır: robot dairesi (0,40) çizgiyi geçti mi? "pay" (0,10) hata sayılmaz.
    esik = P.yaricap - TOLERANS - (0.02 * 1.5 if kip == "gurultu" else 0)
    ihlal = {}
    for ad, c in yasak.items():
        u = float(shapely.distance(iz, c).min())
        if u < esik:
            ihlal["yasak"] = max(ihlal.get("yasak", 0), P.yaricap - u)
    for ad, c in ic.items():
        u = np.where(shapely.contains(c, iz), 1, -1) * shapely.distance(iz, c.boundary)
        if u.min() < esik:
            ihlal[ad] = P.yaricap - float(u.min())
    for a, b in insanlar:
        u = float(shapely.distance(iz, Point(a, b)).min()) - 0.65
        if u < dur - TOLERANS - (0.03 if kip == "gurultu" else 0):
            ihlal["insan"] = max(ihlal.get("insan", 0), dur - u)
    return kip, tohum, ihlal, say


def kose_bolumu(arg):
    """Boş alanda ileri koş, sonra yana kır; kutunun köşesi yolun birleşiminde durur."""
    kip, tohum, _ = arg
    r, P, tur = random.Random(f"{kip}:{tohum}"), M.RobotProfili(), kip[5:]
    cx, cy = 5 + r.uniform(0.0, 1.6), 5 + r.uniform(0.51, 1.6)
    c = [[cx, cy], [cx + 3, cy], [cx + 3, cy + 3], [cx, cy + 3]]
    m = M.Motor.metinden(json.dumps({
        "surum": "0.1", "mekan": {"ad": "m", "genislik": 20, "derinlik": 20}, "kurallar": [
            {"id": "y", "tur": "yasak_alan", "ad": "Y", "etkin": True, "cokgen": c}]}), P)
    ileri, yana, w, dy = r.randint(1, 14), r.randint(1, 12), r.choice([0, 0, 1, -1]), r.choice([0, 0, -.3, .3])
    yas = r.choice([2, 4, 6, 9]) if tur == "bayat" else 0        # kaç döngü eski
    robot, gecmis, say = Robot(5.0, 5.0, 0.0, P, 50.0 if tur == "ani" else r.choice([0.8, 2.0])), [], Counter()
    for i in range(ileri + yana):
        gecmis.append((robot.t, robot.x, robot.y, robot.a, robot.vx, robot.vy, robot.w))
        o = gecmis[max(0, i - yas)]
        k = (1.0, float(dy), float(w)) if i < ileri else (0.0, 1.0, float(-w))
        z = m.karar_ver(robot.t, M.Durum(*(o[:4] + (0.0, 0.0, 0.0) if tur == "hizsiz" else o)), M.Komut(*k, t=robot.t, sira=i))
        say[z.karar] += 1
        robot.ver((z.vx, z.vy, z.wz))
        robot.ilerle(P.dongu)
    robot.ver((0.0, 0.0, 0.0))
    robot.ilerle(2.0)
    u = float(shapely.distance(shapely.points(np.array(robot.iz)), Polygon(c)).min())
    return kip, tohum, ({"yasak": P.yaricap - u} if u < P.yaricap - TOLERANS else {}), say


def geometri_bolumu(arg):
    """Motorun uzaklıkları ile shapely'nin farkı; robotun durma zarfı bölge olarak."""
    _, tohum, _ = arg
    r = random.Random(f"geo:{tohum}")
    boy = 10 ** r.uniform(-2, 1.5)
    c = [tuple(p) for p in rastgele_cokgen(r, r.uniform(-3, 3), r.uniform(-3, 3), boy)]
    p = Polygon(c)
    basit = G.basit_mi(c)
    ihlal = {}
    if basit and not p.is_valid:
        ihlal["gecersiz_cokgen_kabul"] = 1
    if not p.is_valid or not basit:
        return "geometri", tohum, ihlal, Counter(red=1)
    n = r.choice([1, 2, 3, 6, 14])
    q = [(r.uniform(-5, 5), r.uniform(-5, 5)) for _ in range(n)]
    if r.random() < 0.3:                        # köşeyle aynı hizada özel durumlar
        q = [(a, r.choice(c)[1]) for a, _ in q]
    ortu = G.disbukey_ortu(q)
    sh = shapely.convex_hull(shapely.MultiPoint(q))
    dogru = sh.distance(p.exterior)
    if abs(G.bolge_sinir_uzakligi(ortu, c) - dogru) > 1e-7:
        ihlal["sinir_uzakligi"] = abs(G.bolge_sinir_uzakligi(ortu, c) - dogru)
    if abs(G.bolge_nokta_uzakligi(ortu, c[0]) - sh.distance(Point(c[0]))) > 1e-7:
        ihlal["nokta_uzakligi"] = 1
    if p.exterior.distance(Point(q[0])) > 1e-9 and G.icinde(q[0], c) != p.contains(Point(q[0])):
        ihlal["icinde"] = 1
    return "geometri", tohum, ihlal, Counter(kabul=1)


def girdi_bolumu(arg):
    """Tuhaf değerler: hata fırlamamalı, çıkış = istenen x s, 0<=s<=1, hız sınırı."""
    _, tohum, _ = arg
    r = random.Random(f"girdi:{tohum}")
    W, D, kural, insanlar = dunya(r)
    vh = r.uniform(0, 1)
    kural.append({"id": "h", "tur": "hiz_siniri", "ad": "H", "etkin": True, "azami_hiz": vh})
    m = M.Motor.metinden(json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": W, "derinlik": D},
                                     "kurallar": kural}))
    tuhaf = [float("nan"), float("inf"), None, True, "1", 1e308, 5e-324, -0.0, 10 ** 400, 1e-300,
             np.float64(0.3), np.float32(0.3), np.int64(1), np.bool_(True), [], 999999.0]
    ihlal, say = {}, Counter()
    for i in range(12):
        bol = lambda v: r.choice(tuhaf) if r.random() < 0.02 else v
        t = i * 0.05
        d = M.Durum(bol(t), bol(3.0), bol(3.0), bol(r.uniform(-9, 9)),
                    bol(r.uniform(-1, 1)), bol(0.0), bol(r.uniform(-1, 1)),
                    insanlar=tuple(M.Insan(bol(a), bol(b), bol(None)) for a, b in insanlar), insan_t=bol(t))
        k = M.Komut(bol(r.uniform(-2, 2)), bol(r.uniform(-2, 2)), bol(r.uniform(-3, 3)), bol(t), bol(i))
        try:
            z = m.karar_ver(bol(t) if i == 11 else t, d, k)   # bozuk saat yalnız son adımda
        except Exception as h:                  # noqa: BLE001
            ihlal[f"hata firladi {type(h).__name__}"] = 1
            continue
        say[z.karar] += 1
        c = (z.vx, z.vy, z.wz)
        if not all(math.isfinite(v) for v in c):
            ihlal["sonlu degil"] = 1
        elif z.karar == "dur":
            if c != (0, 0, 0):
                ihlal["dur ama hareket"] = 1
        else:
            g = (k.vx, k.vy, k.wz)
            j = max(range(3), key=lambda n: abs(g[n]))
            s = c[j] / g[j] if g[j] else 0
            if not -1e-12 <= s <= 1 + 1e-12 or any(abs(a - s * b) > 1e-9 for a, b in zip(c, g)):
                ihlal["olcek bozuk"] = 1
            if math.hypot(c[0], c[1]) > min(vh, 1.0) + 1e-9 or abs(c[2]) > 1 + 1e-9:
                ihlal["hiz siniri asildi"] = 1
    return "girdi", tohum, ihlal, say


def _basla(paket):
    global M, G
    M, G = paketi_yukle(paket)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--bolum", type=int, default=200)
    a.add_argument("--tohum", type=int, default=1, help="ilk tohum")
    a.add_argument("--adim", type=int, default=160, help="bölüm başına döngü")
    a.add_argument("--surec", type=int, default=3)
    a.add_argument("--kip", default="taze", choices=HAREKET + KOSE + ("geometri", "girdi"))
    a.add_argument("--paket", default=str(Path(__file__).resolve().parents[1]))
    o = a.parse_args()
    is_ = {"geometri": geometri_bolumu, "girdi": girdi_bolumu,
           **dict.fromkeys(KOSE, kose_bolumu)}.get(o.kip, bolum)
    isler = [(o.kip, o.tohum + i, o.adim) for i in range(o.bolum)]
    bas, say, kotu = time.time(), Counter(), []
    with Pool(o.surec, _basla, (o.paket,)) as havuz:
        for kip, tohum, ihlal, s in havuz.imap_unordered(is_, isler, chunksize=8):
            say.update(s)
            if ihlal:
                kotu.append((max(ihlal.values()), tohum, ihlal))
    kotu.sort(key=lambda z: (-z[0], z[1]))
    print(f"kip={o.kip} bölüm={o.bolum} tohum={o.tohum}..{o.tohum + o.bolum - 1} "
          f"ihlalli={len(kotu)} süre={time.time() - bas:.0f}s sayaç={dict(say)}")
    turler = Counter(t for _, _, i in kotu for t in i)
    if turler:
        print("  türler:", dict(turler))
    for _, tohum, ihlal in kotu[:5]:
        print("  tohum", tohum, {k: round(v, 3) for k, v in ihlal.items()})
    return 1 if kotu else 0


if __name__ == "__main__":
    sys.exit(main())
