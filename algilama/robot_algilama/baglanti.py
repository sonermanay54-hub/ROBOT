"""Çekirdekteki geçide bağlanma. Robot bağlantısını sarar, durumuna insanları ekler:

    gecit = Gecit(motor, InsanliBaglanti(robot, kaynak, motor), kayit)

Mekan, 'dur' mesafesi, hız ve robot profili HER adımda motordan okunur; kural çalışırken
değişirse burası da değişir. Emin olunmayan her durumda insanlar=None verilir ve
insan_mesafesi kuralı robotu durdurur. Kural kapalıysa bu veri robotu durdurmaz.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import replace

import numpy as np

from robot_siniri.baglanti.temel import RobotBaglantisi
from robot_siniri.motor import INSAN_YARICAPI, Insan

KENARLAR = ("sol", "sag", "yakin", "uzak")      # x=0, x=genişlik, y=0, y=derinlik
KORLUK_SURESI = 1.5     # s
EN_AZ_KAMERA = 2.2      # m; alçak kamerada robotun arkasındaki insan robotla aynı kutuya düşüyor


class InsanliBaglanti(RobotBaglantisi):
    def __init__(self, ic, kaynak, motor, robot_eni=0.40, robot_boyu=1.35, duvar=(),
                 cevre_denetimi=True, robot_insansi=False, ek_kameralar=(), uzaklik=None):
        """motor: geçidin kullandığı Motor. robot_eni: gövdenin yarıçapı (kollar yanda), görüntüde
        robotu tanımak için; uzaklık hesabında motorun profili kullanılır.

        cevre_denetimi: robotun durma yolu + 'dur' kadar çevresini kamera görmüyorsa 'bilinmiyor'.
        duvar: mekanın gerçekten duvar olan kenarları (KENARLAR). Ötekilerin dışı da görünmeli;
        oradan biri uzanabilir. Görünmeyen yerden yürüyerek gelen insan için ek pay yoktur.

        robot_insansi: robotun kendisi insan sanılıyorsa (Unitree G1 sanılıyor), kare çekildiği anda
        robotun kapladığı yere sığan ve başı robotunkiyle aynı hizada olan TEK kutuyu yok say. Robotun
        tam önünde veya arkasında, ona sığan biri böylece gözden kaçabilir. Kamera 2,2 m'den alçaksa
        çalışmaz, robot kendini insan sanıp durur.

        ek_kameralar: başka yönden bakan InsanKaynagi'lar. uzaklik: UzaklikSensoru. Takılan her
        algılayıcı çalışmak zorundadır; biri susarsa robot durur."""
        if not set(duvar) <= set(KENARLAR):
            raise ValueError(f"duvar yalnız {KENARLAR} olabilir")
        self.ic, self.kaynak, self.motor, self.duvar = ic, kaynak, motor, frozenset(duvar)
        self.cevre_denetimi, self.robot_insansi = cevre_denetimi, robot_insansi
        self.robot_eni, self.robot_boyu = robot_eni, robot_boyu
        self.kaynaklar = tuple(k for k in (kaynak, *ek_kameralar) if k is not None)
        self.uzaklik = uzaklik
        if not self.kaynaklar and uzaklik is None:
            raise ValueError("En az bir kamera veya uzaklık sensörü gerekir")
        self.neden = self.uyari = None
        self._kor_an = {}
        self._gecmis = deque(maxlen=60)         # (t, x, y): karenin çekildiği andaki yer için
        for k in self.kaynaklar:
            if hasattr(k, "ayikla"):
                k.ayikla = self.kendini_ayikla

    @property
    def zaman_asimi(self):
        """Robotun kendi zaman aşımı; geçit buradan okur, sarmalayıcı saklamamalı."""
        return getattr(self.ic, "zaman_asimi", None)

    def cevre(self):
        """Görünmesi gereken yarıçap, m. İnsan kuralı yoksa None."""
        ks, p = self.motor._kurallar, self.motor.profil
        if ks is None:
            return None
        dur = [k.veri["dur"] for k in ks.etkinler("insan_mesafesi")]
        if not dur:
            return None
        v = min([k.veri["azami_hiz"] for k in ks.etkinler("hiz_siniri")] + [p.azami_hiz])
        return max(dur) + p.govde + INSAN_YARICAPI + v * (p.gecikme + p.en_uzun_dongu + 0.2) + v * v / (2 * p.fren)

    def durum_oku(self, simdi):
        d = self.ic.durum_oku(simdi)
        if d is None:
            return None
        if not self._gecmis or d.t > self._gecmis[-1][0]:
            self._gecmis.append((d.t, d.x, d.y))
        self.neden, kisiler, anlar = None, [], []
        for k in self.kaynaklar:                # biri bile bilmiyorsa sonuç "bilinmiyor"dur
            q = k.son()
            if q.insanlar is None:
                self.neden = q.neden or "Kamera insanların yerini bilmiyor"
                break
            kisiler.append(q.insanlar)
            anlar.append(q.t)
        if self.uzaklik is not None and self.neden is None:
            self.neden, t = self.uzaklik.durum()
            anlar.append(t)
        r = self.cevre() if self.cevre_denetimi else None
        if self.neden is None and r is not None and not self._cevre_gorunuyor(d.x, d.y, r):
            self.neden = "Kamera robotun çevresini görmüyor"
        if self.neden:
            self._kor_an.clear()
            return replace(d, insanlar=None, insan_t=None, insan_neden=self.neden)
        s = self._birlestir(simdi, kisiler, d)
        if d.insanlar is not None:              # robotun kendi gördüğü insanlar da sayılır
            s, anlar = s + tuple(d.insanlar), anlar + ([] if d.insan_t is None else [d.insan_t])
        return replace(d, insanlar=s, insan_t=min(anlar))

    def _birlestir(self, simdi, kameralar, d):
        """Kameraların insanları + uzaklık sensörünün cisimleri. Sensör varsa, kameranın "burada bir
        yerde" dediği daireden yalnız sensörün boş olduğunu KANITLADIĞI ve kendi ölçtüğü cismin
        durduğu yerler çıkar; kalan noktaların her yöndeki en yakını insan sayılır."""
        u = self.uzaklik
        if u is None:
            return tuple(Insan(n.x, n.y, pay=n.pay) for insanlar in kameralar for yer, _, _ in insanlar for n in yer)
        cisim = u.cisimler()
        s = [Insan(n.x, n.y, pay=n.pay) for n in cisim]
        c = np.array([(n.x, n.y) for n in cisim]).reshape(-1, 2)
        for insanlar in kameralar:
            for yer, tutulan, _ in insanlar:
                p = np.concatenate([u.olasi(n) for n in yer]).reshape(-1, 2)
                p = p[np.hypot(p[:, 0] - d.x, p[:, 1] - d.y) > self.robot_eni]      # robotun kapladığı yerde insan olamaz
                if len(p) and len(c):
                    p = p[np.hypot(p[:, None, 0] - c[None, :, 0], p[:, None, 1] - c[None, :, 1]).min(1) > 0.4]
                if len(p):
                    uz, dilim = np.hypot(p[:, 0] - d.x, p[:, 1] - d.y), (np.arctan2(p[:, 1] - d.y, p[:, 0] - d.x) // (math.pi / 6)).astype(int)
                    for q in np.unique(dilim):
                        i = np.flatnonzero(dilim == q)[uz[dilim == q].argmin()]
                        s.append(Insan(float(p[i, 0]), float(p[i, 1])))
                elif not tutulan and not any(math.hypot(n.x - x, n.y - y) < n.pay + 1.0 for n in yer for x, y in c):
                    s += [Insan(n.x, n.y, pay=n.pay) for n in yer]      # kamera ŞU AN görüyor, sensör bulamıyor: temkinli olan kalır
        self._korluk(simdi, cisim, kameralar)
        return tuple(s)

    def _korluk(self, simdi, cisim, kameralar):
        """Sensörün gördüğü cismi, onu görmesi gereken kamera sürekli kaçırıyor mu? Yalnız uyarır:
        cisim zaten hesaba katıldı, sandalye de olabilir."""
        self.uyari = None
        ks = self.motor._kurallar
        for i, (k, insanlar) in enumerate(zip(self.kaynaklar, kameralar)):
            kacan = any(0 < c.x < ks.genislik and 0 < c.y < ks.derinlik and k.zemin.gorunuyor(c.x, c.y, 0.05)
                        and not any(math.hypot(n.x - c.x, n.y - c.y) < n.pay + 1.0 for yer, _, _ in insanlar for n in yer)
                        for c in cisim)
            if not kacan:
                self._kor_an.pop(i, None)
            elif simdi - self._kor_an.setdefault(i, simdi) > KORLUK_SURESI:
                self.uyari = "Kamera, uzaklık sensörünün gördüğü bir cismi insan saymıyor"

    def _cevre_gorunuyor(self, x, y, r):
        ks = self.motor._kurallar
        for o in (1.0, 0.67, 0.33):
            for i in range(16):
                a = i * math.pi / 8
                px, py = x + o * r * math.cos(a), y + o * r * math.sin(a)
                if ((px < 0 and "sol" in self.duvar) or (px > ks.genislik and "sag" in self.duvar)
                        or (py < 0 and "yakin" in self.duvar) or (py > ks.derinlik and "uzak" in self.duvar)):
                    continue
                if not (any(k.zemin.gorunuyor(px, py) for k in self.kaynaklar)
                        or (self.uzaklik is not None and self.uzaklik.goruyor(px, py))):
                    return False
        return True

    def kendini_ayikla(self, t, kutular, zemin):
        """Karedeki kutulardan robotun kendisine ait olanları çıkarır. Takipten ÖNCE çalışır;
        yoksa robotun eski görüntüsü "kaybolan insan" diye tutulur."""
        gecmis = list(self._gecmis)
        if not gecmis or zemin is None:
            return kutular
        an, x, y = min(gecmis, key=lambda g: abs(g[0] - t))
        beklenen = zemin.govde_kutusu(x, y, self.robot_eni, self.robot_boyu)
        if beklenen is None or abs(an - t) > 0.15 or zemin.kamera_yeri[2] < EN_AZ_KAMERA:
            return kutular
        for tur in ("bilinmeyen", "insan") if self.robot_insansi else ("bilinmeyen",):
            sigan = sorted((k for k in kutular if k.tur == tur and _sigar(k, beklenen)), key=lambda k: abs(k.y1 - beklenen[1]) + abs(k.x1 + k.x2 - beklenen[0] - beklenen[2]))
            atilan = [k for k in sigan if k is sigan[0] or _ayni(k, sigan[0])]
            kutular = tuple(k for k in kutular if k not in atilan)
            if atilan and tur == "insan":       # algılayıcının kestiği bacak ve taban, boş oda denetiminde ayrı cisim görünür
                kutular = tuple(k for k in kutular if not _artik(k, beklenen))
        return kutular

    def uygula(self, vx, vy, wz, eklemler):
        self.ic.uygula(vx, vy, wz, eklemler)

    def dur(self):
        self.ic.dur()

    def kapat(self):
        self.ic.kapat()


def _ayni(a, b):
    """Aynı gövdenin iki kutusu mu? Baş ve orta aynı yerde, biri yalnız daha kısa kesilmiş."""
    en, boy = max(a.x2 - a.x1, b.x2 - b.x1), max(a.y2 - a.y1, b.y2 - b.y1)
    return (abs(a.y1 - b.y1) < 0.08 * boy and abs(a.x1 + a.x2 - b.x1 - b.x2) / 2 < 0.12 * en
            and min(a.x2 - a.x1, b.x2 - b.x1) > 0.65 * en)


def _artik(k, b):
    """Robotun beklenen kutusunun alt yarısında, tümüyle içinde kalan "bilinmeyen" parça mı?"""
    en, boy = b[2] - b[0], b[3] - b[1]
    return (k.tur == "bilinmeyen" and k.x1 >= b[0] - 0.03 * en and k.x2 <= b[2] + 0.03 * en
            and k.y1 >= b[1] + 0.40 * boy and k.y2 <= b[3] + 0.04 * boy)


def _sigar(k, b):
    """Kutu, robotun beklenen kutusunun ortasında ve başı onunkiyle aynı hizada mı?
    Alt kenar yukarıda kalabilir (algılayıcı robotun bacaklarını sık sık kesiyor) ama aşağı
    taşamaz: aşağıda biten kutu, robotun önünde duran biridir. Robottan geniş kutu da kalır:
    kolları açık veya robotla birleşmiş bir insandır. Eşikler OLCUM.md'de."""
    en, boy = b[2] - b[0], b[3] - b[1]
    return (k.x2 - k.x1 <= (0.75 if k.tur == "insan" else 1.24) * en and k.y2 <= b[3] + 0.06 * boy and k.y2 - k.y1 >= 0.4 * boy
            and -0.05 * boy <= k.y1 - b[1] <= 0.20 * boy
            and abs((k.x1 + k.x2) / 2 - (b[0] + b[2]) / 2) <= 0.31 * en)
