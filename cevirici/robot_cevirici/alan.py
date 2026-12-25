"""Alan hesapları: ızgaraya dökme, izinli alanın tersini parçalama, dikdörtgenle örtme.

Yuvarlama hep yasağın lehinedir: şüpheli hücre yasak sayılır.
"""
from __future__ import annotations

import math

import numpy as np

from .ortak import CeviriHatasi

EN_COK_HUCRE = 25_000_000


def kenarlar(c):
    return [(c[i], c[(i + 1) % len(c)]) for i in range(len(c))]


def icinde(X, Y, c):
    ic = np.zeros(X.shape, bool)
    for (x1, y1), (x2, y2) in kenarlar(c):
        if y1 != y2:
            ic ^= ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1) + x1)
    return ic


def sinira_uzaklik(X, Y, c):
    en = np.full(X.shape, np.inf)
    for (x1, y1), (x2, y2) in kenarlar(c):
        dx, dy = x2 - x1, y2 - y1
        t = np.clip(((X - x1) * dx + (Y - y1) * dy) / (dx * dx + dy * dy), 0, 1)
        np.minimum(en, np.hypot(X - x1 - t * dx, Y - y1 - t * dy), out=en)
    return en


def izgara(x0, y0, nx, ny, boy):
    if nx * ny > EN_COK_HUCRE:
        raise CeviriHatasi(f"ızgara çok büyük ({nx} x {ny}); daha kaba çözünürlük ver")
    return np.meshgrid(x0 + (np.arange(nx) + 0.5) * boy, y0 + (np.arange(ny) + 0.5) * boy)


def _pencere(X, Y, c, pay):
    """Çokgenin etkileyebileceği satır ve sütunlar (hız için)."""
    xs, ys = X[0], Y[:, 0]
    i0, i1 = np.searchsorted(xs, [min(p[0] for p in c) - pay, max(p[0] for p in c) + pay])
    j0, j1 = np.searchsorted(ys, [min(p[1] for p in c) - pay, max(p[1] for p in c) + pay])
    return slice(j0, j1), slice(i0, i1)


def yasak_maske(X, Y, cokgenler, pay):
    """Merkezi çokgene pay'dan yakın her hücre yasak."""
    m = np.zeros(X.shape, bool)
    for c in cokgenler:
        w = _pencere(X, Y, c, pay + 1e-6)
        if X[w].size:
            m[w] |= icinde(X[w], Y[w], c) | (sinira_uzaklik(X[w], Y[w], c) < pay)
    return m


def izinli_maske(X, Y, cokgenler, pay):
    """Merkezi TEK bir izinli çokgenin içinde ve kenardan en az pay kadar içeride olan hücreler."""
    m = np.zeros(X.shape, bool)
    for c in cokgenler:
        w = _pencere(X, Y, c, 0.0)
        if X[w].size:
            m[w] |= icinde(X[w], Y[w], c) & (sinira_uzaklik(X[w], Y[w], c) >= pay)
    return m


# --- hücreyi kesen kenar (tam sınama, fazladan şişirme yok) ---
def _kenar_keser(X, Y, c, yari):
    e = 1e-7 * max(1.0, yari)
    m = np.zeros(X.shape, bool)
    for (x1, y1), (x2, y2) in kenarlar(c):
        dx, dy = x2 - x1, y2 - y1
        w = _pencere(X, Y, ((x1, y1), (x2, y2)), yari)
        if X[w].size:
            uz = np.abs(dx * (Y[w] - y1) - dy * (X[w] - x1))
            kes = uz < yari * (abs(dx) + abs(dy)) - e * math.hypot(dx, dy)
            kes &= (X[w] + yari > min(x1, x2) + e) & (X[w] - yari < max(x1, x2) - e) | (
                (dx == 0) & (np.abs(X[w] - x1) < yari - e))
            kes &= (Y[w] + yari > min(y1, y2) + e) & (Y[w] - yari < max(y1, y2) - e) | (
                (dy == 0) & (np.abs(Y[w] - y1) < yari - e))
            m[w] |= kes
    return m


def degen_hucreler(X, Y, c, boy):
    return icinde(X, Y, c) | _kenar_keser(X, Y, c, boy / 2)


def tamamen_icinde(X, Y, c, boy):
    return icinde(X, Y, c) & ~_kenar_keser(X, Y, c, boy / 2)


# --- dikdörtgenlerle örtme ---
def dikdortgenlere_bol(m):
    """Yasak hücreleri [i0, i1) x [j0, j1) dikdörtgenlerine böler (tam bölme)."""
    acik, bitti = {}, []
    ny = m.shape[0]
    for j in range(ny + 1):
        satir = {}
        if j < ny:
            d = np.diff(np.concatenate(([0], m[j].astype(np.int8), [0])))
            satir = dict.fromkeys(zip(np.where(d == 1)[0].tolist(), np.where(d == -1)[0].tolist()))
        for s in list(acik):
            if s not in satir:
                bitti.append((s[0], s[1], acik.pop(s), j))
        for s in satir:
            acik.setdefault(s, j)
    return bitti


def birlestir(rler, m, en_cok):
    """Sayı sınırı aşılıyorsa, en az fazladan yer kapatan ikilileri tek dikdörtgende toplar."""
    S = np.zeros((m.shape[0] + 1, m.shape[1] + 1), np.int64)
    S[1:, 1:] = m.cumsum(0).cumsum(1)
    r = np.array(rler, np.int64).reshape(-1, 4)
    while len(r) > en_cok:
        a, b = np.triu_indices(len(r), 1)
        i0, i1 = np.minimum(r[a, 0], r[b, 0]), np.maximum(r[a, 1], r[b, 1])
        j0, j1 = np.minimum(r[a, 2], r[b, 2]), np.maximum(r[a, 3], r[b, 3])
        fazla = (i1 - i0) * (j1 - j0) - (S[j1, i1] - S[j0, i1] - S[j1, i0] + S[j0, i0])
        k = int(np.argmin(fazla))
        y = np.array([i0[k], i1[k], j0[k], j1[k]])
        kapsanan = (r[:, 0] >= y[0]) & (r[:, 1] <= y[1]) & (r[:, 2] >= y[2]) & (r[:, 3] <= y[3])
        r = np.vstack([r[~kapsanan], y])
        S = np.zeros_like(S)
        m = m.copy()
        m[y[2]:y[3], y[0]:y[1]] = True
        S[1:, 1:] = m.cumsum(0).cumsum(1)
    return [tuple(int(v) for v in x) for x in r], m


# --- çokgen kümelerini deliksiz parçalara bölme (dikey dilimler) ---
def disarisi(izinliler, mekan, dis):
    """dis eksi (mekan ve izinlilerin birleşimi)."""
    kume = [("d", dis), ("m", mekan)] + list(enumerate(izinliler))
    return dilimle(kume, lambda ic: "d" in ic and not (
        "m" in ic and (not izinliler or any(isinstance(a, int) for a in ic))))


def kes(c, dis):
    """c çokgeninin dis içinde kalan parçaları."""
    return dilimle([("d", dis), ("c", c)], lambda ic: len(ic) == 2)


def dilimle(kume, sec):
    """kume: (ad, çokgen) listesi. sec(içinde bulunulan adlar) doğru olan yerleri yamuk ve üçgenlere böler."""
    ke = []
    for ad, c in kume:
        for a, b in kenarlar(c):
            if a[0] != b[0]:
                ke.append((ad, *(tuple(a) + tuple(b) if a[0] < b[0] else tuple(b) + tuple(a))))
    if len(ke) > 1500:
        raise CeviriHatasi("izinli alanlarda çok fazla köşe var")
    xs = {p[0] for _, c in kume for p in c}
    for i in range(len(ke)):
        _, ax, ay, bx, by = ke[i]
        for j in range(i):
            _, cx, cy, dx, dy = ke[j]
            pay = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
            if pay:
                t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / pay
                x = ax + t * (bx - ax)
                if 0 <= t <= 1 and min(cx, dx) - 1e-9 <= x <= max(cx, dx) + 1e-9:
                    xs.add(x)
    dis = kume[0][1]
    x0, x1 = min(p[0] for p in dis), max(p[0] for p in dis)
    xs = [x for x in sorted(xs) if x0 <= x <= x1]

    def yde(k, x):
        return k[2] + (k[4] - k[2]) * (x - k[1]) / (k[3] - k[1])
    acik, biten, onceki = {}, [], None
    for xa, xb in zip(xs, xs[1:]):
        if xb - xa < 1e-9:
            continue
        xo = (xa + xb) / 2
        kesen = sorted((k for k in ke if k[1] <= xa + 1e-9 and k[3] >= xb - 1e-9), key=lambda k: yde(k, xo))
        ic, alt, dilim = set(), None, {}
        for k in kesen:
            ic ^= {k[0]}
            if sec(ic):
                alt = alt or k
            elif alt is not None:
                if yde(k, xo) - yde(alt, xo) > 1e-9:
                    dilim[(alt, k)] = None
                alt = None
        for s in list(acik):
            if s not in dilim or onceki is None or abs(onceki - xa) > 1e-6:
                biten.append((s, acik.pop(s), onceki))
        for s in dilim:
            acik.setdefault(s, xa)
        onceki = xb
    biten += [(s, a, onceki) for s, a in acik.items()]
    return [[(a, yde(alt, a)), (b, yde(alt, b)), (b, yde(ust, b)), (a, yde(ust, a))]
            for (alt, ust), a, b in biten]
