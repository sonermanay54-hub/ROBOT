"""Kısa kaçırmaları kapatır: az önce görülen insan bir anda yok sayılmaz."""
from __future__ import annotations

import math

from .zemin import Nokta

YURUME = 1.6        # m/s
EN_COK_BUYUME = 1.0  # m


class _Iz:
    __slots__ = ("kutu", "yerler", "t", "sayi")

    def __init__(self, kutu, yerler, t):
        self.kutu, self.yerler, self.t, self.sayi = kutu, yerler, t, 1


def _ortusme(a, b):
    k = max(0, min(a.x2, b.x2) - max(a.x1, b.x1)) * max(0, min(a.y2, b.y2) - max(a.y1, b.y1))
    t = (a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - k
    return k / t if t > 0 else 0.0


class Takip:
    def __init__(self, tutma=3.0, tutma_yeni=0.5):
        self.tutma, self.tutma_yeni = tutma, tutma_yeni
        self._izler: list[_Iz] = []

    def sifirla(self):
        self._izler.clear()

    def guncelle(self, t, bulunan):
        """bulunan: [(Kutu, [Nokta])]. Döner: [(yerler, tutuluyor_mu, Kutu)]"""
        cift = []
        for i, iz in enumerate(self._izler):
            for j, (k, y) in enumerate(bulunan):
                if iz.kutu.tur == "insan" and k.tur != "insan":
                    continue            # insan izi "bilinmeyen cisim"e düşmez
                o, gecen = _ortusme(iz.kutu, k), max(0.0, t - iz.t)
                # Eski yerlerin HEPSİ yeni yerlere yakınsa aynı kişidir. Emin değilsek ikisi de kalır.
                d = max((min(math.dist((a.x, a.y), (b.x, b.y)) for b in y) for a in iz.yerler), default=9.0)
                if d < 0.4 + min(gecen, 0.5) or (o > 0.5 and gecen < 0.25):
                    cift.append((-o + min(d, 3) / 3, i, j))
        eski, yeni = set(), set()
        for _, i, j in sorted(cift):
            if i in eski or j in yeni:
                continue
            eski.add(i), yeni.add(j)
            iz = self._izler[i]
            iz.kutu, iz.yerler, iz.t, iz.sayi = *bulunan[j], t, iz.sayi + 1
        for j, (k, y) in enumerate(bulunan):
            if j not in yeni:
                self._izler.append(_Iz(k, y, t))
        self._izler = [z for z in self._izler
                       if t - z.t <= (self.tutma if z.sayi >= 3 else self.tutma_yeni)]
        s = []
        for z in self._izler:
            ek = min(EN_COK_BUYUME, YURUME * max(0.0, t - z.t))
            s.append(([Nokta(n.x, n.y, n.pay + ek) for n in z.yerler], z.t < t, z.kutu))
        return s
