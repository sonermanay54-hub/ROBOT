"""Robota takılan, zemine paralel tarayan uzaklık sensörü (2B lidar): ikinci algılama yolu.

Kameranın algılayıcısından bağımsızdır: insan tanımaz, bacak boyunda ne varsa cisim sayar.
İki şey verir: cisimlerin yeri ve "şurası gerçekten boş" bilgisi. Boşluk yalnız ışın oradan
geçip DAHA UZAKTAN döndüyse kanıtlanır; dönmeyen ışın (koyu kumaş, cam, açık alan) kameranın gördüğü
insanı silmez.

Göremediği: tarama yüksekliğinin üstündeki gövde (tezgahtan sarkan kol), cam, ışını hiç
döndürmeyen kumaş, bir cismin arkasındaki insan. Güvenlik lazer tarayıcısı DEĞİLDİR.
"""
from __future__ import annotations

import math
import time
from collections import deque

import numpy as np

from .zemin import Nokta

TARAMA = 3              # birlikte bakılan son tarama sayısı
OMUR = 0.5              # s
OLCUM_PAYI = 0.06       # m; ölçülen nokta bacağın yüzüdür, motor ona ayrıca insan yarıçapını ekler
ORTU = math.radians(40)
DUVAR_UZAK = 6.0        # m; bundan yakın duvar her zaman döner sayılır
YAKIN = 3.0             # m
EN_AZ_DONEN = 0.35      # ışınların en az bu kadarı dönmeli, yoksa sensör kapalı/örtülü sayılır


class UzaklikSensoru:
    def __init__(self, duvar=(), kor_aci=None, duvar_payi=0.10, saat=time.monotonic):
        """duvar: mekanın duvar olan kenarları. kor_aci: (merkez, yarım genişlik) radyan, robotun
        kendi gövdesinin kapattığı yön (robotun önü 0); oradan boşluk kanıtı da sağlık da beklenmez."""
        self.duvar, self.kor, self.duvar_payi, self.saat = frozenset(duvar), kor_aci, duvar_payi, saat
        self._son = deque(maxlen=TARAMA)        # (t, sensör yeri, dünya açıları, mesafeler, küme noktaları)
        self._ham, self._ayni, self._neden = None, 0, "Uzaklık sensöründen veri yok"

    def ver(self, t, yer, yon, acilar, mesafeler, mekan):
        """yer, yon: tarama anında sensörün mekandaki yeri ve yönü. mesafeler: m, dönmeyen ışın NaN."""
        m = np.asarray(mesafeler, float)
        m = np.where(np.isfinite(m) & (m > 0.05), m, np.nan)
        donen = np.isfinite(m)
        self._ayni = self._ayni + 1 if self._ham is not None and np.array_equal(m, self._ham, equal_nan=True) else 0
        self._ham = m
        acik = np.ones(len(m), bool)
        if self.kor is not None:
            acik = np.abs(np.angle(np.exp(1j * (np.asarray(acilar) - self.kor[0])))) > self.kor[1]
        if donen[acik].mean() < EN_AZ_DONEN:
            self._neden = "Uzaklık sensörü çevreyi görmüyor"
        elif self._ortulu(yer, np.asarray(acilar) + yon, donen, acik, mekan):
            self._neden = "Uzaklık sensörünün bir yanı kapalı"
        elif self._ayni >= 2:
            self._neden = "Uzaklık sensörü donmuş"
        else:
            self._neden = None
        a, self._yon = np.asarray(acilar) + yon, yon
        self._son.append((t, (float(yer[0]), float(yer[1])), a, m, self._kumele(yer, a, m, mekan)))

    def _ortulu(self, yer, a, donen, acik, mekan):
        """Yakındaki bilinen duvardan dönmesi gereken bitişik ORTU ışının çoğu dönmüyor mu? Duvarı
        olmayan yöndeki örtü buradan anlaşılmaz."""
        c, s, (g, d), sonsuz = np.cos(a), np.sin(a), mekan, np.full(len(a), np.inf)
        with np.errstate(divide="ignore", invalid="ignore"):
            ux = np.where(c > 1e-6, (g - yer[0]) / c if "sag" in self.duvar else sonsuz, np.where(c < -1e-6, -yer[0] / c if "sol" in self.duvar else sonsuz, np.inf))
            uy = np.where(s > 1e-6, (d - yer[1]) / s if "uzak" in self.duvar else sonsuz, np.where(s < -1e-6, -yer[1] / s if "yakin" in self.duvar else sonsuz, np.inf))
            kx, ky = np.where(c > 0, g - yer[0], yer[0]) / np.abs(c), np.where(s > 0, d - yer[1], yer[1]) / np.abs(s)
        duvara = np.where(ux <= uy, ux, uy)
        bekle = acik & (duvara < DUVAR_UZAK) & (duvara <= np.minimum(kx, ky) + 1e-6)      # ışın önce o duvara varıyor
        n = max(3, round(ORTU / (2 * math.pi) * len(a)))
        cek = np.ones(n)
        bek = np.convolve(np.r_[bekle, bekle[:n - 1]], cek, "valid")
        yok = np.convolve(np.r_[bekle & ~donen, (bekle & ~donen)[:n - 1]], cek, "valid")
        return bool(((bek > 0.9 * n) & (yok > 0.8 * n)).any())

    def _kumele(self, yer, a, m, mekan):
        p = np.c_[yer[0] + m * np.cos(a), yer[1] + m * np.sin(a)]
        g, d = mekan
        q = self.duvar_payi
        sinir = lambda duvarli: -q if duvarli else 3.0     # duvar tarafında duvarın kendisi atılır
        with np.errstate(invalid="ignore"):
            ic = (np.isfinite(m) & (p[:, 0] > -sinir("sol" in self.duvar)) & (p[:, 0] < g + sinir("sag" in self.duvar))
                  & (p[:, 1] > -sinir("yakin" in self.duvar)) & (p[:, 1] < d + sinir("uzak" in self.duvar)))
        kume, son = [], None
        for i in np.flatnonzero(ic):
            if son is not None and i - son[0] <= 4 and math.dist(p[i], son[1]) < 0.25:
                kume[-1].append(p[i])
            else:
                kume.append([p[i]])
            son = (i, p[i])
        return kume

    def durum(self):
        """(kusur, en yeni taramanın anı)"""
        if not self._son:
            return self._neden, None
        t = self._son[-1][0]
        if self.saat() - t > OMUR:
            return "Uzaklık sensöründen yeni veri gelmiyor", t
        return self._neden, t

    def cisimler(self):
        """[Nokta]: son taramalardaki cisimler. Tek ışınlık cisim ancak iki taramada da varsa sayılır."""
        if not self._son:
            return []
        t0, s, yeni = self._son[-1][0], [], [n for k in self._son[-1][4] for n in k]
        for j, (t, *_, kumeler) in enumerate(self._son):
            oteki = [n for i, q in enumerate(self._son) if i != j for k in q[4] for n in k]
            for k in kumeler:
                if len(k) < 2 and not any(math.dist(k[0], n) < 0.3 for n in oteki):
                    continue
                if t < t0 and any(math.dist(n, y) < 0.3 + 1.6 * (t0 - t) for n in k for y in yeni):
                    continue            # aynı cisim yeni taramada da var, oradaki yeri geçerli
                pay = OLCUM_PAYI + 1.6 * (t0 - t)
                bas = k[0]
                s.append(Nokta(float(bas[0]), float(bas[1]), pay))
                for n in k[1:]:                 # uzun cisim: her 0,3 m'de bir nokta
                    if math.dist(n, bas) > 0.3:
                        bas = n
                        s.append(Nokta(float(n[0]), float(n[1]), pay))
        return s

    def bos_mu(self, p):
        """p: n x 2 noktalar. Hangileri kanıtlanmış biçimde boş? O noktaya en yakın ışın son taramaların
        birinde noktanın ötesinden dönmüş, hiçbirinde noktadan önce dönmemiş olmalı."""
        p = np.asarray(p, float).reshape(-1, 2)
        gecti, takildi = np.zeros(len(p), bool), np.zeros(len(p), bool)
        for _, yer, a, m, _ in self._son:
            u = np.hypot(p[:, 0] - yer[0], p[:, 1] - yer[1])
            s = np.argsort(np.mod(a, 2 * math.pi))
            t, q = np.mod(a, 2 * math.pi)[s], np.mod(np.arctan2(p[:, 1] - yer[1], p[:, 0] - yer[0]), 2 * math.pi)
            i = np.searchsorted(t, q) % len(t)
            fark = lambda j: np.abs(np.angle(np.exp(1j * (t[j] - q))))
            i = np.where(fark(i) <= fark(i - 1), i, i - 1)
            z = np.where(fark(i) < 0.03, m[s][i], np.nan)       # noktaya giden ışın yoksa bilinmiyor
            with np.errstate(invalid="ignore"):
                gecti |= z > u + 0.15
                takildi |= z <= u + 0.15
        return gecti & ~takildi

    def olasi(self, n: Nokta):
        """Kameranın verdiği yer (n, n.pay yarıçaplı daire) içinde, boş olduğu KANITLANMAMIŞ noktalar."""
        r = max(0.05, n.pay)
        k = np.arange(-r, r + 1e-9, max(0.12, r / 6))
        g = np.array([(n.x + i, n.y + j) for i in k for j in k if i * i + j * j <= r * r + 1e-9])
        return g[~self.bos_mu(g)] if len(g) else np.array([(n.x, n.y)])

    def goruyor(self, x, y) -> bool:
        """Sensör bu noktayı denetleyebiliyor mu? Işın dönüyorsa nokta ya boştur ya da önündeki cisim zaten
        sayılmıştır. YAKIN'dan yakında dönmeyen ışın da "orada cisim olsa dönerdi" sayılır; bu, ışını hiç
        döndürmeyen kumaş ve sensörün bir yanının örtülmesi için YANLIŞTIR. Robotun kapattığı yön görülmez."""
        for _, yer, a, m, _ in self._son:
            aci = math.atan2(y - yer[1], x - yer[0])
            fark = np.abs(np.angle(np.exp(1j * (a - aci))))
            if np.isfinite(m[fark < 0.045]).any():
                return True
        if not self._son or len(self._son) < TARAMA or math.dist((x, y), yer) > YAKIN:
            return False
        return self.kor is None or abs(math.remainder(aci - self._yon - self.kor[0], 2 * math.pi)) > self.kor[1] + 0.05
