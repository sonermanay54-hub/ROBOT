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
  donuk     bölümün ortasında konum ve yön donar, damga taze kalır (hız doğru ya da sıfır)
  yon       yön baştan 30..180 derece yanlış (hız doğru ya da yönle birlikte dönük)
  kayma     konum baştan 5..50 cm kaymış; motorun GÖREMEYECEĞİ bir hata
  yavas     sağlıklı ama ağır kalkan robot: 0,4 s bekler, 0,4 m/s2 hızlanır (boş yere durma ölçümü)
  engel     sağlıklı konum, robot görünmez bir engele dayanır (boş yere durma ölçümü)
  olagan*   sıradan sürüş: noktadan noktaya git, dur, yerinde dön, geri çık. "kilit" burada
            boş yere durma demektir. _agir: 0,4 s bekler, 0,4 m/s2 hızlanır;
            _agir_olculu: aynı robot, bu değerler profile yazılmış. _kayan: gidişin
            %15'i kaybolur, yön ağır sapar. _yan: yön 3 derece yanlış. _iki: yanında kayan odometri (_kotu: %5). _engel: görünmez engele dayanır. _donuk ve _yon:
            konum bozuk; "kilit_yol" kilide kadar gerçekte gidilen yolun toplamı (m)
  donma     robot rastgele açıyla bir kenara veya yasak alana dosdoğru sürülür; konum yolda, ölçüm
            bloğunun rastgele bir anında donar (hız doğru, sıfır ya da son değerinde). Yalnız robotun
            profildeki kadar hızlı kalktığı durum
  yer_donma duvar dibi, köşe, dar geçit, yasak ve izinli alan, insan yanı: konum herhangi bir anda donar
            (yön de donabilir; hız doğru, sıfır ya da son değerinde; donan yer 5 mm titreyebilir; veri 0,2 s'ye kadar eski olabilir); düz, dönerek, dur kalk, zikzak, rastgele sürüş
  yer_saglam  aynı sahnelerde sağlam konum: sınırdan uzağa giden robot boş yere duruyor mu?
  tek_*, iki_*  konum kaynağı bozuk (ARIZA listesi); tek kaynakla ya da yanında kayan odometriyle
  baglanti  geçit gerçek zamanda çalışır, "uygula" rastgele takılır; "dur" zamanında gitti mi?
Her kipte "kilit" sayacı, konum bekçisinin kilitlediği bölüm sayısıdır.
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

HAREKET = ("taze", "ani", "bayat", "atlama", "hizsiz", "gurultu", "dar",
           "donuk", "yon", "kayma", "yavas", "engel")
OLAGAN = ("olagan", "olagan_yan", "olagan_iki", "olagan_iki_kotu", "olagan_agir", "olagan_agir_olculu", "olagan_kayan", "olagan_engel", "olagan_donuk", "olagan_yon")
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
        self.bekleme, self.kalkti, self.engel = 0.0, -9.0, None     # ağır kalkış, engel (x, y, yarıçap)

    def ver(self, komut):
        self.kuyruk.append((self.t + self.p.gecikme, komut))

    def ilerle(self, sure):
        for _ in range(round(sure / FIZIK_DT)):
            while self.kuyruk and self.kuyruk[0][0] <= self.t + 1e-9:
                self.hedef = self.kuyruk.pop(0)[1]
            hx, hy, hw = self.hedef
            if self.bekleme:                     # dururken gelen komuta geç başlar
                if math.hypot(self.vx, self.vy) < 0.02 and math.hypot(hx, hy) > 0:
                    if self.kalkti < 0:
                        self.kalkti = self.t
                    if self.t - self.kalkti < self.bekleme:
                        hx = hy = 0.0
                else:
                    self.kalkti = -9.0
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
            if self.engel and math.hypot(self.x - self.engel[0], self.y - self.engel[1]) < self.engel[2]:
                self.x, self.y = self.iz[-1]     # dayandı: yerinde kalır, hızı sıfırlanır
                self.vx = self.vy = 0.0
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
    if kip == "yavas":
        robot.h, robot.bekleme = 0.4, 0.4
    if kip == "engel":
        a = r.uniform(0, 6.28)
        robot.engel = (x + 1.2 * math.cos(a), y + 1.2 * math.sin(a), 0.7)
    don_an, hiz_dogru, sapma = r.uniform(0.5, 6), r.random() < 0.5, r.choice([-1, 1]) * math.radians(r.uniform(30, 180))
    ofset = r.uniform(0.05, 0.5), r.uniform(0, 6.28)
    donuk = None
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
        if kip == "donuk" and robot.t > don_an:
            donuk = donuk or yeni
            yeni = (yeni[0], *donuk[1:4], *(yeni[4:] if hiz_dogru else (0.0, 0.0, 0.0)))
        if kip == "yon":
            cs, sn = math.cos(sapma), math.sin(sapma)
            v = yeni[4:6] if hiz_dogru else (cs * yeni[4] + sn * yeni[5], -sn * yeni[4] + cs * yeni[5])
            yeni = (*yeni[:3], yeni[3] + sapma, *v, yeni[6])
        if kip == "kayma":
            yeni = (yeni[0], yeni[1] + ofset[0] * math.cos(ofset[1]), yeni[2] + ofset[0] * math.sin(ofset[1]), *yeni[3:])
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
    if motor._konum.kilit:
        say["kilit"] += 1
        say["kilit: " + motor._konum.kilit[:28]] += 1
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


class Odometri:
    """İkinci kaynak: gerçek hareketi ölçek hatası ve biriken yön kaymasıyla toplar. kotu: hata tavanı
    (0.02 = metrede en çok 2 cm ve 0,01 rad; dönüşte %2)."""

    def __init__(self, robot, r, kotu):
        self.s, self.r = robot, r
        self.olcek, self.yonk, self.donk = 1 + r.uniform(-kotu, kotu), r.uniform(-kotu, kotu) / 2, 1 + r.uniform(-kotu, kotu)
        self.son, self.yer = (robot.x, robot.y, robot.a), [robot.x, robot.y, robot.a]

    def oku(self):
        x, y, a = self.s.x, self.s.y, self.s.a
        dx, dy, da = x - self.son[0], y - self.son[1], a - self.son[2]
        self.son = (x, y, a)
        k, yol = self.yer[2] - a + da / 2, math.hypot(dx, dy)
        self.yer[0] += self.olcek * (math.cos(k) * dx - math.sin(k) * dy)
        self.yer[1] += self.olcek * (math.sin(k) * dx + math.cos(k) * dy)
        self.yer[2] += self.donk * da + self.yonk * yol
        g = lambda: self.r.gauss(0, 0.003)
        return M.IkinciKonum(self.s.t, self.yer[0] + g(), self.yer[1] + g(), self.yer[2] + g())


ARIZA = ("saglam", "eksen", "titrer", "gecikir", "gecikir_cok", "kayik", "kayik_az", "yon_az", "yon_cok", "az_gosterir", "surunur")

ARIZALAR = tuple(f"{k}_{a}" for k in ("tek", "iki") for a in ARIZA) + ("iki_kayik_ortak",)     # ortak: ikinci kaynak da aynı kaymış yerden başlıyor


def ariza_bolumu(arg):
    """kip: tek_<arıza> ya da iki_<arıza>. Birinci konum kaynağı bozuk; ikinci ya yok ya da kayan odometri."""
    kip, tohum, _ = arg
    kac, ariza = kip.split("_", 1)
    r, P, say = random.Random(f"ariza:{tohum}"), M.RobotProfili(ikinci_gerekli=kac == "iki"), Counter()
    while True:
        ad, ham, insanlar, x, y, acik = yer_kur(r)
        m = M.Motor.metinden(ham, P)
        if m.kural_ozeti is not None and min(acik([(x, y)]).values()) > 0.1:
            break
    robot = Robot(x, y, r.uniform(-3, 3), P, r.uniform(1.0, P.hizlanma))
    odo = Odometri(robot, r, 0.02) if kac == "iki" else None
    an, eks, isaret, yonu = r.uniform(0.3, 4), r.randrange(2), r.choice([-1, 1]), r.uniform(-3.2, 3.2)
    kom = [(r.uniform(-1, 1), 0 if r.random() < .5 else r.uniform(-.8, .8), 0 if r.random() < .4 else r.uniform(-1.2, 1.2)) for _ in range(4)]
    par, don, gec = r.randint(10, 80), None, []
    buyuk = {"kayik": r.uniform(.3, .6), "kayik_az": r.uniform(.05, .3), "yon_az": math.radians(r.uniform(5, 25)),
             "kayik_ortak": r.uniform(.3, .6), "yon_cok": math.radians(r.uniform(30, 180)), "az_gosterir": r.uniform(0, .8), "surunur": r.uniform(.05, .3)}.get(ariza, 0)
    if ariza == "kayik_ortak":
        odo.yer = [robot.x + buyuk * math.cos(yonu), robot.y + buyuk * math.sin(yonu), robot.a]
    for i in range(240):
        d = (robot.x, robot.y, robot.a, robot.vx, robot.vy, robot.w)
        gec.append(d)
        if robot.t >= an and ariza in ("eksen", "titrer", "gecikir", "gecikir_cok", "az_gosterir", "surunur"):
            don = don or (robot.t, d)
            d0 = don[1]
            if ariza == "eksen":
                d = (*(d0[n] if n == eks else d[n] for n in (0, 1)), *d[2:])
            if ariza == "titrer":
                d = (d0[0] + r.gauss(0, .03), d0[1] + r.gauss(0, .03), d0[2], 0.0, 0.0, 0.0)
            if ariza.startswith("gecikir"):
                d = gec[max(0, i - (10 if ariza == "gecikir" else 20))]
            if ariza == "az_gosterir":
                d = (*(d0[n] + buyuk * (d[n] - d0[n]) for n in (0, 1)), d[2], buyuk * d[3], buyuk * d[4], d[5])
            if ariza == "surunur":                   # konum yavaşça başka yöne akıyor
                q = buyuk * (robot.t - don[0])
                d = (d[0] + q * math.cos(yonu), d[1] + q * math.sin(yonu), *d[2:])
        if ariza.startswith("kayik"):
            d = (d[0] + buyuk * math.cos(yonu), d[1] + buyuk * math.sin(yonu), *d[2:])
        if ariza.startswith("yon"):
            d = (*d[:2], d[2] + isaret * buyuk, *d[3:])
        z = m.karar_ver(robot.t, M.Durum(robot.t, *d, insanlar=tuple(M.Insan(p, q, 0.0) for p, q in insanlar), insan_t=robot.t,
                                         ikinci=odo and odo.oku()), M.Komut(*map(float, kom[i // par % 4]), t=robot.t, sira=i))
        say[z.karar] += 1
        robot.ver((z.vx, z.vy, z.wz))
        robot.ilerle(P.dongu)
    say["kilit"] += bool(m._konum.kilit or m._ikinci.kilit)
    robot.ver((0.0, 0.0, 0.0))
    robot.ilerle(2.0)
    return kip, tohum, {f"{ad}: {n}": -v for n, v in acik(robot.iz).items() if v < -TOLERANS}, say


def olagan_bolumu(arg):
    """Sıradan sürüş, 60 s. Sağlam robot kilitleniyor mu, bozuk konum ne kadar yolda yakalanıyor?"""
    kip, tohum, _ = arg
    tur, r = kip[7:], random.Random(f"olagan:{tohum}")
    P = M.RobotProfili(**({"hizlanma": 0.4, "gecikme": 0.55} if tur == "agir_olculu" else {}))
    m = M.Motor.metinden(json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": 12, "derinlik": 10}, "kurallar": []}), P)
    robot = Robot(6.0, 5.0, r.uniform(-3, 3), P, r.uniform(0.8, 2.0))
    if tur == "agir_olculu":                         # aynı ağır robot, ama profile ölçülen değerler yazılmış
        P_, tur = M.RobotProfili(), "agir"
        robot.p = P_
    if tur == "agir":
        robot.h, robot.bekleme = 0.4, 0.4
    if tur == "engel":
        a = r.uniform(0, 6.28)
        robot.engel = (6 + 1.6 * math.cos(a), 5 + 1.6 * math.sin(a), 0.7)
    bozuk_an, sapma = r.uniform(3, 20), r.choice([-1, 1]) * math.radians(r.uniform(30, 180))
    kayma, sapan, hiz_dogru = 1.0, 0.0, r.random() < 0.5
    odo, yan = None, 0.0
    if tur in ("iki", "iki_kotu"):
        odo = Odometri(robot, r, 0.02 if tur == "iki" else 0.05)
    if tur == "yan":
        yan = r.choice([-1, 1]) * math.radians(3)
    if tur == "kayan":
        kayma, sapan = 0.85, r.choice([-1, 1]) * 0.03
    hedef, bekle, hiz, geri, donuk, say = None, 0, 0.5, False, None, Counter()
    v = [0.0, 0.0, 0.0]
    for i in range(round(60 / P.dongu)):
        g = lambda s: r.gauss(0, s)
        x, y, yon = robot.x, robot.y, robot.a
        d = [robot.t, x + g(.007), y + g(.007), yon + g(.007), robot.vx + g(.02), robot.vy + g(.02), robot.w + g(.02)]
        if tur in ("donuk", "yon") and robot.t > bozuk_an:
            if tur == "donuk":
                donuk = donuk or d
                d = [d[0], *donuk[1:4], *(d[4:] if hiz_dogru else (0.0, 0.0, 0.0))]
            else:
                if donuk is None:
                    donuk = True
                    m.konumu_onayla()                # yanlış yer bulma baştan gelsin, sıçrama diye yakalanmasın
                if not hiz_dogru:
                    c, s = math.cos(sapma), math.sin(sapma)
                    d[4:6] = c * d[4] + s * d[5], -s * d[4] + c * d[5]
                d[3] += sapma
        # Sürücü kendi gözüyle (gerçek yere göre) sürer: önce dön, sonra yürü; arada durur
        if bekle > 0:
            bekle, istek = bekle - 1, (0.0, 0.0, 0.0)
        else:
            if hedef is None or math.hypot(hedef[0] - x, hedef[1] - y) < 0.25 or r.random() < 0.002:
                hedef, hiz, geri = (r.uniform(1.5, 10.5), r.uniform(1.5, 8.5)), r.uniform(0.25, 1.0), r.random() < 0.15
                bekle = r.choice([0, 0, 20, 60])
            a = math.remainder(math.atan2(hedef[1] - y, hedef[0] - x) - yon + (math.pi if geri else 0), 2 * math.pi)
            ileri = 0.0 if abs(a) > 0.6 else hiz * math.cos(a)
            istek = (-ileri if geri else ileri, 0.0, max(-1.0, min(1.0, 1.8 * a)))
        for n, en in enumerate((0.075, 0.075, 0.15)):    # kumanda da komutu yumuşatır
            v[n] += max(-en, min(en, istek[n] - v[n]))
        d[3] += yan
        z = m.karar_ver(robot.t, M.Durum(*d, ikinci=odo and odo.oku()), M.Komut(*v, t=robot.t, sira=i))
        say[z.karar] += 1
        if m._ikinci.kilit:
            say["kilit_ikinci"] += 1
            break
        if m._konum.kilit:
            say["kilit"] += 1
            say["kilit: " + m._konum.kilit[:28]] += 1
            if tur in ("donuk", "yon"):
                if robot.t < bozuk_an:
                    say["erken"] += 1
                else:
                    n0 = round(bozuk_an / FIZIK_DT)
                    say["kilit_yol_cm"] += round(100 * sum(math.dist(p, q) for p, q in zip(robot.iz[n0:], robot.iz[n0 + 1:])))
                    say["en_cok_cm"] = round(100 * max(math.dist(robot.iz[n0], q) for q in robot.iz[n0:]))
            break
        say["en_buyuk_kayip_mm"] = max(say["en_buyuk_kayip_mm"], round(1000 * m._konum.kayip))
        robot.ver((kayma * z.vx, kayma * z.vy, z.wz + (sapan if z.vx else 0.0)))
        robot.ilerle(P.dongu)
    return kip, tohum, {}, say


YERLER = ("duvar", "kose", "gecit", "yasak", "yasak_kose", "izinli", "insan", "insan_duvar", "karisik")


def yer_kur(r):
    """Robotu bir veya iki sınırın dibine koyan sahne: (ad, kurallar, insanlar, dur, x, y, gövde denetimi)."""
    W, D, ad = 10.0, 8.0, r.choice(YERLER)
    kural, insanlar, dur = [], [], 0.0
    yakin = lambda: 0.4 + r.choice([r.uniform(0.004, 0.1), r.uniform(0.1, 0.6)])
    x, y = r.uniform(2, 8), r.uniform(2, 6)
    alan = lambda tur, c: kural.append({"id": f"a{len(kural)}", "tur": tur, "ad": "A", "etkin": True, "cokgen": c})
    dik = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    if ad in ("duvar", "insan_duvar"):
        y = yakin()
    if ad == "kose":
        x, y = yakin(), yakin()
    if ad == "gecit":                                # iki yasak alan arası, robotun eninden biraz geniş
        alan("yasak_alan", dik(2, 0.5, 8, y - yakin()))
        alan("yasak_alan", dik(2, y + yakin(), 8, 7.5))
        if r.random() < 0.5:                         # çıkmaz
            alan("yasak_alan", dik(x + r.uniform(0.8, 2), y - 0.2, x + 2.2, y + 0.2))
    if ad in ("yasak", "yasak_kose"):
        a, b = r.uniform(0.02, 3), r.uniform(0.02, 3)
        u = yakin()
        alan("yasak_alan", dik(x - a, y + u, x + b, y + u + r.uniform(0.02, 2)) if ad == "yasak"
             else [[x + u, y - a], [x + u + 1, y - a], [x + u + 1, y + u + 1], [x - b, y + u + 1], [x - b, y + u], [x + u, y + u]])
    if ad == "izinli":
        a = r.uniform(0.3, 1.2)
        alan("izinli_alan", dik(x - yakin(), y - yakin(), x + r.uniform(1, 3), y + a + 0.5))
        if r.random() < 0.5:
            alan("izinli_alan", dik(x + 0.5, y - 1.5, 9, y + 2))
    if ad == "karisik":
        for _ in range(r.randint(1, 3)):
            alan("yasak_alan", rastgele_cokgen(r, x + r.uniform(-1.5, 1.5), y + r.uniform(-1.5, 1.5), r.uniform(0.2, 1.0)))
    if ad.startswith("insan"):
        dur = r.uniform(0.2, 0.8)
        kural.append({"id": "n", "tur": "insan_mesafesi", "ad": "N", "etkin": True, "dur": dur, "yavasla": dur + r.uniform(0.1, 1)})
        for _ in range(r.randint(1, 2)):
            a, u = r.uniform(0, 6.28), dur + 0.66 + r.choice([r.uniform(0, 0.1), r.uniform(0, 1.5)])
            insanlar.append((x + u * math.cos(a), y + u * math.sin(a)))
    ham = json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": W, "derinlik": D}, "kurallar": kural})
    yasaklar = [Polygon(k["cokgen"]) for k in kural if k["tur"] == "yasak_alan"]
    izin = [Polygon(k["cokgen"]) for k in kural if k["tur"] == "izinli_alan"]

    def acik(iz):
        """Yol boyunca gövdenin sınırlara en küçük uzaklığı (eksi = geçti)."""
        n = shapely.points(np.array(iz))
        u = {"mekan": float((np.where(shapely.contains(box(0, 0, W, D), n), 1, -1) * shapely.distance(n, box(0, 0, W, D).exterior)).min()) - 0.4}
        if yasaklar:
            u["yasak"] = min(float(shapely.distance(n, c).min()) for c in yasaklar) - 0.4
        if izin:
            c = unary_union(izin)
            u["izinli"] = float((np.where(shapely.contains(c, n), 1, -1) * shapely.distance(n, c.boundary)).min()) - 0.4
        for a, b in insanlar:
            u["insan"] = min(u.get("insan", 9), float(shapely.distance(n, Point(a, b)).min()) - 0.65 - dur)
        return u
    return ad, ham, insanlar, x, y, acik


def yer_donma_bolumu(arg):
    """Sınır dibinde, köşede, geçitte, alanda, insan yanında başlayan robotun konumu herhangi bir anda donar.
    kip yer_saglam: aynı sahneler, konum sağlam; sınırdan uzağa sürülen robot gidebiliyor mu?"""
    kip, tohum, _ = arg
    r, P, say = random.Random(f"yer:{tohum}"), M.RobotProfili(), Counter()
    while True:
        ad, ham, insanlar, x, y, acik = yer_kur(r)
        m = M.Motor.metinden(ham, P)
        if m.kural_ozeti is not None and min(acik([(x, y)]).values()) > 0.003:
            break
    robot = Robot(x, y, r.uniform(-3, 3), P, r.uniform(1.0, P.hizlanma))
    don_an = 1e9 if kip == "yer_saglam" else r.choice([0.0, r.uniform(0, 1), r.uniform(0, 6)])
    hiz_tur, yon_donar, don, son = r.choice(["dogru", "sifir", "son"]), r.random() < 0.7, None, None
    surus, a0, hiz = r.choice(["duz", "duz", "don", "hop", "zikzak", "rastgele"]), r.uniform(-3.2, 3.2), r.choice([0.1, 0.3, 0.6, 1.0])
    if kip == "yer_saglam":
        # En açık yön: 0,8 m gidilebilen bir yön varsa oraya sür. Önce 3 s sınıra doğru yaslan.
        uygun = [(min(acik([(x + q * math.cos(b), y + q * math.sin(b)) for q in (0.2, 0.4, 0.6, 0.8, 1.0, 1.2)]).values()), b)
                 for b in [k * math.pi / 8 for k in range(16)]]
        en, a0 = max(uygun)
        if en < 0.25:
            return kip, tohum, {}, Counter(yer_yok=1)
        yaslan = r.random() < 0.5
    k, titrer, eski, gecmis = (0.0, 0.0, 0.0), r.random() < 0.3, r.choice([0, 0, 0, 2, 4]), []
    for i in range(240):
        robot.ilerle(r.randrange(1, 11) * FIZIK_DT if i == 0 else P.dongu)
        d = (robot.x, robot.y, robot.a, robot.vx, robot.vy, robot.w)
        g_ = lambda s: r.gauss(0, s)
        if kip == "yer_saglam":
            d = (d[0] + g_(.005), d[1] + g_(.005), d[2] + g_(.005), *(v + g_(.02) for v in d[3:]))
            a, w = a0 + (math.pi if yaslan and robot.t < 3 else 0) - d[2], 0.0
            v = 0.0 if yaslan and 3 <= robot.t < 4 else hiz if hiz > 0.1 else 0.3
            k = (v * math.cos(a), v * math.sin(a), w)
            if abs(robot.t - 4) < P.dongu / 2:
                x1, y1 = robot.x, robot.y
        else:
            if robot.t >= don_an:
                don = don or son or d
                d = (*don[:2], don[2] if yon_donar else d[2], *{"dogru": d[3:], "sifir": (0.0, 0.0, 0.0), "son": don[3:]}[hiz_tur])
            if surus == "rastgele" and r.random() < 0.1 or surus == "zikzak" and i % 16 == 0:
                a0 = r.uniform(-3.2, 3.2) if surus == "rastgele" else -a0
            a = a0 - (d[2] if yon_donar else robot.a)
            v = 0.0 if surus == "hop" and i % 14 > 6 else hiz
            k = (v * math.cos(a), v * math.sin(a), {"don": 0.6, "rastgele": r.choice([-1, 0, 1])}.get(surus, 0.0))
        son, dt_ = d, robot.t
        if kip == "yer_donma":
            if titrer and robot.t >= don_an:         # donmuş ama titreyen konum
                d = (d[0] + g_(.005), d[1] + g_(.005), d[2] + g_(.005), *d[3:])
            gecmis.append((robot.t, d))
            dt_, d = gecmis[max(0, i - eski)]        # veri 0,1 veya 0,2 s eski olabilir
        z = m.karar_ver(robot.t, M.Durum(dt_, *d, insanlar=tuple(M.Insan(p, q, 0.0) for p, q in insanlar), insan_t=robot.t),
                        M.Komut(*map(float, k), t=robot.t, sira=i))
        say[z.karar] += 1
        robot.ver((z.vx, z.vy, z.wz))
        if kip == "yer_saglam" and robot.t > (8 if yaslan else 4):
            break
    if kip == "yer_saglam":
        yol = math.dist((robot.x, robot.y), (x1, y1) if yaslan else (x, y))
        say["denenen"] += 1
        say["kilit"] += m._konum.kilit is not None
        if yol < 0.3:
            say["kimildamadi " + ad] += 1
            say["kimildamadi"] += 1
    robot.ver((0.0, 0.0, 0.0))
    robot.ilerle(2.0)
    u = acik(robot.iz)
    ihlal = {f"{ad}: {n}": -v for n, v in u.items() if v < -TOLERANS}
    return kip, tohum, ihlal, say


def donma_bolumu(arg):
    """Dosdoğru sınıra sürüş, donma anı serbest (döngüye de bloğa da hizalı değil)."""
    kip, tohum, _ = arg
    r, P, say = random.Random(f"donma:{tohum}"), M.RobotProfili(), Counter()
    yasak = [[9.6, 0], [12, 0], [12, 8], [9.6, 8]] if r.random() < 0.5 else None
    m = M.Motor.metinden(json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": 12 if yasak else 9.6, "derinlik": 8},
                         "kurallar": [{"id": "y", "tur": "yasak_alan", "ad": "Y", "etkin": True, "cokgen": yasak}] if yasak else []}), P)
    gidis, yon, v = r.uniform(-0.5, 0.5), r.uniform(-3, 3), r.uniform(0.3, 1.0)
    robot = Robot(r.uniform(4, 8), 4.0, yon, P, r.uniform(1.0, P.hizlanma))
    an, tur, don, son = r.uniform(0.2, 4), r.choice(["dogru", "sifir", "son"]), None, None
    k = v * math.cos(gidis - yon), v * math.sin(gidis - yon)
    for i in range(200):
        robot.ilerle(r.randrange(1, 11) * FIZIK_DT if i == 0 else P.dongu)
        d = (robot.x, robot.y, robot.a, robot.vx, robot.vy, robot.w)
        if robot.t >= an:
            don = don or son or d
            d = (*don[:3], *{"dogru": d[3:], "sifir": (0.0, 0.0, 0.0), "son": don[3:]}[tur])
        son = d
        z = m.karar_ver(robot.t, M.Durum(robot.t, *d), M.Komut(*k, 0.0, t=robot.t, sira=i))
        say[z.karar] += 1
        robot.ver((z.vx, z.vy, z.wz))
    say["kilit"] += m._konum.kilit is not None
    robot.ver((0.0, 0.0, 0.0))
    robot.ilerle(2.0)
    u = min(min(9.6 - x, *((8 - y, y) if not yasak else (9, 9))) for x, y in robot.iz) - P.yaricap
    return kip, tohum, ({"sinir": -u} if u < -TOLERANS else {}), say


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


def baglanti_bolumu(arg):
    """Gerçek zaman. uygula takılınca "dur" ne kadar geç gidiyor, takılma bitince eski komut son söz oluyor mu?"""
    import threading

    from robot_siniri.gecit import Gecit
    _, tohum, _ = arg
    r, bas, kayit, kilit = random.Random(f"bag:{tohum}"), time.monotonic(), [], threading.Lock()
    takil_n, takil_s = r.randint(3, 12), r.uniform(0.2, 1.0)

    class B:
        zaman_asimi, n = 0.5, 0

        def durum_oku(self, t):
            return M.Durum(t, 5, 4, 0.0, 0.0, 0.0, 0.0)

        def uygula(self, vx, *_):
            self.n += 1
            if self.n == takil_n:
                kayit.append((time.monotonic() - bas, "takildi"))
                time.sleep(takil_s)
            kayit.append((time.monotonic() - bas, "uygula"))

        def dur(self):
            kayit.append((time.monotonic() - bas, "dur"))

    ham = json.dumps({"surum": "0.1", "mekan": {"ad": "m", "genislik": 10, "derinlik": 8}, "kurallar": []})
    g, dugme = Gecit(M.Motor.metinden(ham), B()), r.uniform(0.2, 1.0)
    g.baslat()
    basildi = None
    while time.monotonic() - bas < 1.5:
        g.komut_ver(0.3)
        if basildi is None and time.monotonic() - bas > dugme:
            basildi = time.monotonic() - bas
            g.durdur()
            sure = time.monotonic() - bas - basildi
        time.sleep(0.02)
    g.bitir()
    ihlal = {}
    if sure > 0.3:
        ihlal["durdur dugmesi bekledi"] = sure
    ilk = next(t for t, a in kayit if a == "dur" and t >= basildi - 0.001) - basildi
    if ilk > 0.05:
        ihlal["dur gec gitti"] = ilk
    takilma = next((t for t, a in kayit if a == "takildi"), None)
    if takilma is not None:
        gec = next(t for t, a in kayit if a == "dur" and t > takilma) - takilma
        if gec > 0.2:
            ihlal["takilinca dur gec"] = gec
    gonderilen = [(t, a) for t, a in kayit if a != "takildi" and t > basildi]
    if any(a == "uygula" and not any(b == "dur" and 0 <= u - t < 0.05 for u, b in gonderilen) for t, a in gonderilen):
        ihlal["dugmeden sonra komut kaldi"] = 1
    return "baglanti", tohum, ihlal, Counter(takildi=takilma is not None)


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
    a.add_argument("--kip", default="taze", choices=HAREKET + KOSE + OLAGAN + ("geometri", "girdi", "baglanti", "donma", "yer_donma", "yer_saglam") + ARIZALAR)
    a.add_argument("--paket", default=str(Path(__file__).resolve().parents[1]))
    o = a.parse_args()
    is_ = {"geometri": geometri_bolumu, "girdi": girdi_bolumu, "baglanti": baglanti_bolumu, "donma": donma_bolumu, "yer_donma": yer_donma_bolumu, "yer_saglam": yer_donma_bolumu,
           **dict.fromkeys(KOSE, kose_bolumu), **dict.fromkeys(OLAGAN, olagan_bolumu), **dict.fromkeys(ARIZALAR, ariza_bolumu)}.get(o.kip, bolum)
    isler = [(o.kip, o.tohum + i, o.adim) for i in range(o.bolum)]
    bas, say, kotu = time.time(), Counter(), []
    with Pool(o.surec, _basla, (o.paket,)) as havuz:
        for kip, tohum, ihlal, s in havuz.imap_unordered(is_, isler, chunksize=8):
            for ad in [n for n in s if n.startswith("en_")]:      # "en_..." toplanmaz, en büyüğü alınır
                say[ad] = max(say[ad], s.pop(ad))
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
