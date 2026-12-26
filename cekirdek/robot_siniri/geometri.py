"""Düzlem geometrisi. Yalnızca standart kütüphane kullanır.

Buradaki "bölge" dışbükey bir çokgendir (tek nokta veya doğru parçası da olabilir).
Uzaklıklar robotun MERKEZİ içindir; yarıçap ve pay motorda eklenir.
"""
from __future__ import annotations

import math

Nokta = tuple[float, float]
EPS = 1e-9


def nokta_dogru_uzakligi(p: Nokta, a: Nokta, b: Nokta) -> float:
    """p noktasının [a, b] doğru parçasına uzaklığı."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    boy2 = abx * abx + aby * aby
    if boy2 <= 0.0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / boy2
    t = min(1.0, max(0.0, t))
    return math.hypot(p[0] - a[0] - t * abx, p[1] - a[1] - t * aby)


def _yon(a: Nokta, b: Nokta, c: Nokta) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def kesisir(a: Nokta, b: Nokta, c: Nokta, d: Nokta) -> bool:
    """[a, b] ile [c, d] kesişiyor ya da değiyor mu?"""
    d1, d2, d3, d4 = _yon(c, d, a), _yon(c, d, b), _yon(a, b, c), _yon(a, b, d)
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return True
    return min(
        nokta_dogru_uzakligi(a, c, d), nokta_dogru_uzakligi(b, c, d),
        nokta_dogru_uzakligi(c, a, b), nokta_dogru_uzakligi(d, a, b),
    ) <= EPS


def parca_uzakligi(a: Nokta, b: Nokta, c: Nokta, d: Nokta) -> float:
    if kesisir(a, b, c, d):
        return 0.0
    return min(
        nokta_dogru_uzakligi(a, c, d), nokta_dogru_uzakligi(b, c, d),
        nokta_dogru_uzakligi(c, a, b), nokta_dogru_uzakligi(d, a, b),
    )


def kenarlar(cokgen):
    n = len(cokgen)
    return [(cokgen[i], cokgen[(i + 1) % n]) for i in range(n)]


def icinde(p: Nokta, cokgen) -> bool:
    """Nokta çokgenin içinde mi? (Kenar üstü kesin değildir, uzaklığa ayrıca bakılır.)"""
    x, y = p
    ic = False
    for (x1, y1), (x2, y2) in kenarlar(cokgen):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ic = not ic
    return ic


def alan(cokgen) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in kenarlar(cokgen))) / 2.0


def basit_mi(cokgen) -> bool:
    """Çokgen kendini kesmiyor ve art arda aynı köşe yok mu?"""
    k = kenarlar(cokgen)
    n = len(k)
    for a, b in k:
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            return False
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                # Komşu kenarlar yalnızca ortak köşede buluşmalı, geri katlanmamalı.
                ortak, u, v = (k[i][1], k[i][0], k[j][1]) if j == i + 1 else (k[i][0], k[i][1], k[j][0])
                carpim = (u[0] - ortak[0]) * (v[0] - ortak[0]) + (u[1] - ortak[1]) * (v[1] - ortak[1])
                if abs(_yon(ortak, u, v)) < 1e-9 and carpim > 0:
                    return False
            elif kesisir(*k[i], *k[j]):
                return False
    return True


def disbukey_ortu(noktalar) -> list[Nokta]:
    """Monoton zincir yöntemi. Saat yönünün tersine köşeler."""
    ps = sorted(set(noktalar))
    if len(ps) <= 2:
        return ps
    alt: list[Nokta] = []
    for p in ps:
        while len(alt) >= 2 and _yon(alt[-2], alt[-1], p) <= 0:
            alt.pop()
        alt.append(p)
    ust: list[Nokta] = []
    for p in reversed(ps):
        while len(ust) >= 2 and _yon(ust[-2], ust[-1], p) <= 0:
            ust.pop()
        ust.append(p)
    return alt[:-1] + ust[:-1]


def _bolge_kenarlari(bolge):
    if len(bolge) == 1:
        return [(bolge[0], bolge[0])]
    if len(bolge) == 2:
        return [(bolge[0], bolge[1])]
    return kenarlar(bolge)


def bolge_nokta_uzakligi(bolge, p: Nokta) -> float:
    if len(bolge) >= 3 and icinde(p, bolge):
        return 0.0
    return min(nokta_dogru_uzakligi(p, a, b) for a, b in _bolge_kenarlari(bolge))


def kutu(noktalar):
    xs, ys = [p[0] for p in noktalar], [p[1] for p in noktalar]
    return min(xs), min(ys), max(xs), max(ys)


def kutu_uzakligi(a, b) -> float:
    """Saran kutuların uzaklığı: gerçek uzaklık bundan küçük olamaz."""
    return math.hypot(max(0.0, a[0] - b[2], b[0] - a[2]), max(0.0, a[1] - b[3], b[1] - a[3]))


def bolge_sinir_uzakligi(bolge, cokgen) -> float:
    """Dolu dışbükey bölgenin, çokgenin SINIRINA uzaklığı."""
    if len(bolge) >= 3 and any(icinde(k, bolge) for k in cokgen):
        return 0.0
    return min(
        parca_uzakligi(a, b, c, d)
        for a, b in _bolge_kenarlari(bolge) for c, d in kenarlar(cokgen)
    )


def kenar_esikleri(merkez: Nokta, cokgen, gerek: float):
    """Her kenar için ayrı eşik: gerek, ya da merkez o kenara zaten daha yakınsa şimdiki uzaklık.
    Bir kenarın dibinde olmak yalnız o kenarın eşiğini düşürür, öbürlerininkini değil."""
    return [(a, b, min(gerek, nokta_dogru_uzakligi(merkez, a, b)) - 1e-9) for a, b in kenarlar(cokgen)]


def esiklere_uyar(bolge, esikler) -> bool:
    """Dolu dışbükey bölge her kenara en az o kenarın eşiği kadar uzak mı?"""
    x0, y0, x1, y1 = kutu(bolge)
    bk = _bolge_kenarlari(bolge)
    for c, d, esik in esikler:
        if math.hypot(max(0.0, min(c[0], d[0]) - x1, x0 - max(c[0], d[0])),
                      max(0.0, min(c[1], d[1]) - y1, y0 - max(c[1], d[1]))) >= esik:
            continue                        # saran kutular bile yeterince uzak
        if len(bolge) >= 3 and icinde(c, bolge):
            return False
        if min(parca_uzakligi(a, b, c, d) for a, b in bk) < esik:
            return False
    return True
