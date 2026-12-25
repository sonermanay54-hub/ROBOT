"""Pikselden zemindeki metreye. Kurulum: zemindeki en az dört noktanın yeri bilinir."""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

BOY_EN_AZ, BOY_EN_COK = 0.90, 2.20      # ayağı görünen biri için akla yatkın boy, m
ADIM_PAYI = 0.25                        # ayak ucu ile gövde ortası arasındaki fark, m
BAS_BOYLARI = (1.45, 1.95)              # ayak görünmüyorsa denenen boylar, m
TIKLAMA_HATASI = 2.0                    # piksel, 960 genişlikte


class ZeminHatasi(ValueError):
    pass


@dataclass(frozen=True)
class Nokta:
    """İnsanın bulunabileceği yer. pay: bu yerin çevresindeki hata payı, m."""
    x: float
    y: float
    pay: float


class Zemin:
    def __init__(self, pikseller, metreler, boyut):
        """pikseller/metreler: aynı sırada en az 4 nokta; boyut: (genişlik, yükseklik)."""
        p, m = np.asarray(pikseller, float), np.asarray(metreler, float)
        if p.ndim != 2 or p.shape != m.shape or p.shape[1:] != (2,) or len(p) < 4:
            raise ZeminHatasi("En az dört nokta gerekli")
        if not (np.isfinite(p).all() and np.isfinite(m).all()):
            raise ZeminHatasi("Noktalarda sayı olmayan değer var")
        self.w, self.h = int(boyut[0]), int(boyut[1])
        for d, en_az, ad in ((p, 0.004 * self.w * self.h, "görüntüde"), (m, 0.2, "zeminde")):
            ortu = cv2.convexHull(d.astype(np.float32))
            if cv2.contourArea(ortu) < en_az:
                raise ZeminHatasi(f"Noktalar {ad} çok dar bir yerde veya tek çizgide")
        if len(p) == 4 and (not _dortgen(p) or not _dortgen(m) or _yon(p) == _yon(m)):
            # Görüntüde y aşağı bakar: yukarıdan bakan kamerada dönüş yönü ters çıkmalı.
            raise ZeminHatasi("Noktaların sırası karışık. Köşeleri aynı yönde, sırayla girin")
        self.pikseller, self.metreler = p, m
        self.H = _homografi(p, m)
        if self.H is None:
            raise ZeminHatasi("Bu noktalardan zemin hesaplanamadı")
        on = np.c_[p, np.ones(len(p))] @ self.H[2]
        if not ((on > 0).all() or (on < 0).all()):
            raise ZeminHatasi("Noktalar ufuk çizgisinin iki yanında kalıyor")
        if on[0] < 0:
            self.H = -self.H
        self.Hters = np.linalg.inv(self.H)
        # Tıklama hatası ne kadar büyür? Aynı kurulumu biraz kaydırılmış tıklamalarla yinele.
        rs = np.random.default_rng(0)
        s = TIKLAMA_HATASI * self.w / 960
        self._orneklem = []
        for _ in range(48):
            h = _homografi(p + rs.normal(0, s, p.shape), m)
            if h is not None:
                self._orneklem.append(h if (np.r_[p[0], 1] @ h[2]) > 0 else -h)
        self._orneklem = np.array(self._orneklem)
        self.kamera = self._kamera_coz()

    # ---- temel dönüşümler ----------------------------------------------------
    def zemine(self, u, v):
        """Piksel -> (x, y) metre. Ufkun üstündeyse None."""
        a = self.H @ (u, v, 1.0)
        if a[2] <= 1e-9 * abs(self.H[2]).max():
            return None
        x, y = a[0] / a[2], a[1] / a[2]
        return (float(x), float(y)) if math.hypot(x, y) < 200 else None

    def piksele(self, x, y):
        a = self.Hters @ (x, y, 1.0)
        # Kameranın arkasında kalan nokta: geri dönüşümde ufkun öbür yanına düşer.
        if abs(a[2]) < 1e-12:
            return None
        u, v = a[0] / a[2], a[1] / a[2]
        return (float(u), float(v)) if self.H[2] @ (u, v, 1.0) > 0 and self._ayni_yan(a) else None

    def _ayni_yan(self, a):
        ref = self.Hters @ (*self.metreler[0], 1.0)
        return a[2] * ref[2] > 0

    def gorunuyor(self, x, y, kenar=0.0) -> bool:
        p = self.piksele(x, y)
        k = kenar * self.w
        return p is not None and k <= p[0] <= self.w - k and k <= p[1] <= self.h - k

    def hata_payi(self, u, v, piksel=None) -> float:
        """Yaklaşık %95 payı: kurulum tıklaması ile kutu alt kenarının hatası birlikte, m."""
        yer = self.zemine(u, v)
        if yer is None:
            return float("inf")
        piksel = 4.0 * self.w / 960 if piksel is None else piksel
        a = self._orneklem @ (u, v, 1.0)
        if (a[:, 2] <= 0).any():
            return float("inf")
        kur = np.percentile(np.hypot(a[:, 0] / a[:, 2] - yer[0], a[:, 1] / a[:, 2] - yer[1]), 95)
        kutu = 0.0
        for du, dv in ((piksel, 0), (0, piksel), (0, -piksel)):
            y2 = self.zemine(u + du, v + dv)
            if y2 is None:
                return float("inf")
            kutu = max(kutu, math.dist(yer, y2))
        return float(math.hypot(kur, kutu, ADIM_PAYI))

    def denetim_hatasi(self, piksel, metre) -> float:
        """Kurulumda kullanılmayan bir noktada ölçülen hata, m."""
        yer = self.zemine(*piksel)
        return float("inf") if yer is None else math.dist(yer, metre)

    # ---- kameranın yeri (boy hesabı için) ------------------------------------
    def _kamera_coz(self):
        """Kare piksel ve ortadaki merkez varsayımıyla odak, yön ve yer. Çözülemezse None."""
        T = np.array([[1, 0, -self.w / 2], [0, 1, -self.h / 2], [0, 0, 1.0]])
        G = T @ self.Hters
        h1, h2 = G[:, 0], G[:, 1]
        G = G / math.sqrt(np.linalg.norm(h1) * np.linalg.norm(h2))
        h1, h2, h3 = G.T
        a = np.array([h1[0] * h2[0] + h1[1] * h2[1], (h1[0]**2 + h1[1]**2 - h2[0]**2 - h2[1]**2) / 2])
        b = np.array([h1[2] * h2[2], (h1[2]**2 - h2[2]**2) / 2])
        q = -(a @ b) / (a @ a) if a @ a > 0 else -1
        if q <= 0:
            return None
        f = 1 / math.sqrt(q)
        if not 0.35 * self.w < f < 4 * self.w:
            return None
        B = np.diag([1 / f, 1 / f, 1]) @ G
        o = 2 / (np.linalg.norm(B[:, 0]) + np.linalg.norm(B[:, 1]))
        if (B @ (*self.metreler[0], 1.0))[2] < 0:
            o = -o
        r1, r2, t = o * B[:, 0], o * B[:, 1], o * B[:, 2]
        U, _, Vt = np.linalg.svd(np.c_[r1, r2, np.cross(r1, r2)])
        R = U @ Vt
        C = -R.T @ t
        if C[2] < 0.3:          # kamera zeminin altında çıkamaz
            return None
        K = np.linalg.inv(T) @ np.diag([f, f, 1.0])
        return {"odak": f, "yer": C, "KR": K @ R, "Kt": K @ t}

    @property
    def kamera_yeri(self):
        return None if self.kamera is None else tuple(float(v) for v in self.kamera["yer"])

    def boy(self, yer, ust_v):
        """Ayağı yer'de olan birinin başı ust_v satırındaysa boyu, m."""
        if self.kamera is None:
            return None
        a = self.kamera["KR"] @ (yer[0], yer[1], 0) + self.kamera["Kt"]
        b = self.kamera["KR"][:, 2]
        payda = ust_v * b[2] - b[1]
        return None if abs(payda) < 1e-9 else float((a[1] - ust_v * a[2]) / payda)

    def bastan(self, u, ust_v, boy):
        """Başı (u, ust_v)'de görünen, boyu bilinen kişinin zemindeki yeri."""
        if self.kamera is None:
            return None
        C = self.kamera["yer"]
        yon = np.linalg.solve(self.kamera["KR"], (u, ust_v, 1.0))
        if abs(yon[2]) < 1e-9:
            return None
        k = (boy - C[2]) / yon[2]
        if k <= 0 or k > 200:
            return None
        s = C + k * yon
        return float(s[0]), float(s[1])

    # ---- kutudan yere --------------------------------------------------------
    def yerler(self, kutu) -> list[Nokta]:
        """Kutudaki insanın durabileceği yerler. Ayak net görünüyorsa tek nokta; ayak gizli
        olabilirse uygun bütün yerler. Boş liste: insan var ama yeri bulunamadı."""
        u = (kutu.x1 + kutu.x2) / 2
        kesik_alt, kesik_ust = kutu.y2 >= self.h - 3, kutu.y1 <= 2
        s, guvenli = [], False
        ayak = self.zemine(u, kutu.y2)
        if ayak is not None:
            pay = self.hata_payi(u, kutu.y2)
            if math.isfinite(pay):
                s.append(Nokta(*ayak, pay))
                b = self.boy(ayak, kutu.y1)
                if kutu.ayak and not kesik_alt:
                    guvenli = b is None or (b >= BOY_EN_AZ if kesik_ust else BOY_EN_AZ <= b <= BOY_EN_COK)
        if guvenli:
            return s
        ek = []
        if not kesik_ust:
            uclar = [self.bastan(u, kutu.y1, b) for b in BAS_BOYLARI]
            if None not in uclar:
                (xa, ya), (xb, yb) = uclar
                n = max(1, math.ceil(math.dist(*uclar) / 0.4))
                if n <= 40:
                    ek = [Nokta(xa + (xb - xa) * i / n, ya + (yb - ya) * i / n, 0.25) for i in range(n + 1)]
        elif self.kamera is not None:
            # Baş da ayak da kesik: kameranın dibinde. Alt kenar ile kamera arası olası.
            C = self.kamera["yer"]
            if ayak is not None:
                n = max(1, math.ceil(math.dist(ayak, C[:2]) / 0.4))
                ek = [Nokta(ayak[0] + (C[0] - ayak[0]) * i / n, ayak[1] + (C[1] - ayak[1]) * i / n, 0.3)
                      for i in range(n + 1)]
        # Baştan hesap yapılamadıysa kutunun altına güvenme: gerçek yer metrelerce yakında olabilir.
        return s + ek if ek else []

    def govde_kutusu(self, x, y, yaricap, boy):
        """Zeminde (x, y)'deki silindirin görüntüdeki kutusu (x1, y1, x2, y2) veya None."""
        if self.kamera is None:
            return None
        a = np.arange(8) * math.pi / 4
        n = np.array([(x + yaricap * math.cos(q), y + yaricap * math.sin(q), z) for q in a for z in (0.0, boy)])
        p = n @ self.kamera["KR"].T + self.kamera["Kt"]
        if (p[:, 2] < 0.1).any():
            return None
        u, v = p[:, 0] / p[:, 2], p[:, 1] / p[:, 2]
        return float(u.min()), float(v.min()), float(u.max()), float(v.max())


def _homografi(p, m):
    H, _ = cv2.findHomography(p, m, 0)
    if H is None or not np.isfinite(H).all() or abs(np.linalg.det(H)) < 1e-18:
        return None
    return H / np.linalg.norm(H[2])


def _yon(d):
    x, y = d[:, 0], d[:, 1]
    return float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1))) > 0


def _dortgen(d):
    """Dört nokta sırayla dışbükey bir dörtgen mi?"""
    k = [float(np.cross(np.r_[d[(i + 1) % 4] - d[i], 0], np.r_[d[(i + 2) % 4] - d[(i + 1) % 4], 0])[2])
         for i in range(4)]
    return all(v > 0 for v in k) or all(v < 0 for v in k)
