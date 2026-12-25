"""Yalnız dikdörtgen kabul eden robotlar için: yasak yerleri az sayıda dikdörtgenle örter."""
from __future__ import annotations

import math

import numpy as np

from . import alan
from .ortak import CeviriHatasi

EN_COK_ILK = 150


def ort(yasak, izinli, mekan, dis, boy, en_cok, en_cok_kayip=0.5):
    """dis = (x0, y0, x1, y1), hücre boyuna oturur. Dönüş: (dikdörtgenler, serbest alanın yüzde kaçı fazladan kapandı).

    Dikdörtgenler hedefin biriminde (x0, y0, x1, y1). Yasak yer hiçbir zaman açıkta kalmaz.
    """
    if en_cok < 1:
        raise CeviriHatasi("robotun bölge hakkı dolu; önce eskilerden sil")
    ilk_serbest = None
    while True:
        x0, y0 = math.floor(dis[0] / boy + 1e-9) * boy, math.floor(dis[1] / boy + 1e-9) * boy
        nx, ny = math.ceil((dis[2] - x0) / boy - 1e-9), math.ceil((dis[3] - y0) / boy - 1e-9)
        if nx * ny > 1_000_000:
            boy *= 2
            continue
        X, Y = alan.izgara(x0, y0, nx, ny, boy)
        serbest = alan.tamamen_icinde(X, Y, mekan, boy)
        if izinli:
            m = np.zeros(X.shape, bool)
            for c in izinli:
                m |= alan.tamamen_icinde(X, Y, c, boy)
            serbest &= m
        for c in yasak:
            serbest &= ~alan.degen_hucreler(X, Y, c, boy)
        if ilk_serbest is None:
            ilk_serbest = serbest.sum() * boy * boy
        r = alan.dikdortgenlere_bol(~serbest)
        if len(r) <= EN_COK_ILK:
            break
        boy *= 2
    if ilk_serbest <= 0:
        raise CeviriHatasi("bu kurallarla robota gidecek yer kalmıyor")
    r, m = alan.birlestir(r, ~serbest, en_cok)
    kayip = 1 - (~m).sum() * boy * boy / ilk_serbest
    if kayip > en_cok_kayip:
        raise CeviriHatasi(f"{en_cok} dikdörtgen bu şekle yetmiyor: serbest alanın %{kayip * 100:.0f} kadarı da kapanırdı. "
                           "Şekilleri sadeleştir.")
    return [(x0 + i0 * boy, y0 + j0 * boy, x0 + i1 * boy, y0 + j1 * boy) for i0, i1, j0, j1 in r], max(0.0, kayip)
