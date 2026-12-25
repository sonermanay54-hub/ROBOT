"""İkinci denetim: boş odaya göre yeni olan, algılayıcının insan demediği her şey.

Algılayıcı bazı insanları sık kaçırıyor (ölçümde kara çarşaflı kişi). Bu parça "ne olduğunu"
bilmez; boş odada olmayan yeterince büyük bir cisim görürse onu da insan gibi saydırır.
Boş oda görüntüsü yalnız bellekte durur, program kapanınca silinir.
"""
from __future__ import annotations

import cv2
import numpy as np

from .algilayici import Kutu

GENISLIK = 320
EN_AZ_BOY, EN_AZ_EN = 0.60, 0.20        # m; daha küçük cisimler atlanır
IZ_SINIRI = 0.55                        # görüntünün bu kadarı değiştiyse ışık/kamera değişmiştir


class BosOda:
    def __init__(self):
        self._ref = None

    @property
    def var(self):
        return self._ref is not None

    def unut(self):
        self._ref = None

    @staticmethod
    def _kucult(kare):
        h = round(kare.shape[0] * GENISLIK / kare.shape[1])
        return cv2.GaussianBlur(cv2.resize(kare, (GENISLIK, h), interpolation=cv2.INTER_AREA), (5, 5), 0
                                ).astype(np.float32)

    def ogren(self, kareler):
        self._ref = np.median([self._kucult(k) for k in kareler], axis=0).astype(np.float32) + 1.0

    def fark(self, kare):
        """Değişen yerlerin maskesi (küçük boyda)."""
        k, r = self._kucult(kare) + 1.0, self._ref
        if k.shape != r.shape:
            return None
        r = r * np.median(k / r, axis=(0, 1))                   # otomatik pozlama / beyaz ayarı
        d = np.abs(k - r).max(2)
        if np.median(d) > 10 or (d > 14).mean() > IZ_SINIRI:
            return None
        esik = max(14.0, 6.0 * float(np.median(d)))
        oran = k.sum(2) / r.sum(2)
        renk = np.abs(k / k.sum(2, keepdims=True) - r / r.sum(2, keepdims=True)).max(2)
        golge = (oran > 0.45) & (oran < 1.0) & (renk < 0.025)    # aynı renk, biraz koyu: gölge
        m = ((d > esik) & ~golge).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 5), np.uint8))

    def bak(self, kare, kutular, zemin):
        """(yeni kutular, kusur). kusur doluysa boş oda artık geçerli değildir."""
        if self._ref is None:
            return [], None
        m = self.fark(kare)
        if m is None:
            return [], "Oda çok değişti (ışık veya kamera). Boş odayı yeniden gösterin"
        o = kare.shape[1] / GENISLIK
        for k in kutular:
            px, py = 0.10 * (k.x2 - k.x1), 0.05 * (k.y2 - k.y1)
            m[max(0, int((k.y1 - py) / o)):int((k.y2 + py) / o) + 2,
              max(0, int((k.x1 - px) / o)):int((k.x2 + px) / o) + 2] = 0
        n, _, st, _ = cv2.connectedComponentsWithStats(m)
        s = []
        for x, y, w, h, alan in st[1:]:
            if alan < 40 or alan < 0.25 * w * h:
                continue
            k = Kutu(x * o, y * o, (x + w) * o, (y + h) * o, 0.0, None, "bilinmeyen")
            alt = zemin.zemine((k.x1 + k.x2) / 2, k.y2)
            if alt is not None:
                boy, sag = zemin.boy(alt, k.y1), zemin.zemine(k.x2, k.y2)
                sol = zemin.zemine(k.x1, k.y2)
                en = np.hypot(sag[0] - sol[0], sag[1] - sol[1]) if sag and sol else 9.0
                if en < EN_AZ_EN or (boy is not None and boy < EN_AZ_BOY and en < EN_AZ_BOY and k.y2 < zemin.h - 3):
                    continue
            s.append(k)
        return s, None
