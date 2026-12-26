"""Kamerayı okur ve görüntünün güvenilir olup olmadığını söyler. Kare diske yazılmaz."""
from __future__ import annotations

import sys
import threading
import time

import cv2
import numpy as np

cv2.utils.logging.setLogLevel(0)      # kamera yokken İngilizce hata satırları akmasın; durum ekranda Türkçe yazar
KOPUK_SN = 0.5          # bu kadar yeni kare gelmezse "kamera koptu"


def kare_kusuru(kare) -> str | None:
    """Tek karenin kullanılamaz olduğu durumlar."""
    if kare is None or getattr(kare, "ndim", 0) != 3 or kare.size == 0:
        return "Kare bozuk"
    g = cv2.cvtColor(kare[::4, ::4], cv2.COLOR_BGR2GRAY)
    if g.mean() < 18 or np.percentile(g, 90) < 30:
        return "Görüntü çok karanlık veya mercek kapalı"
    if np.percentile(g, 10) > 245:
        return "Görüntü ışıktan patlamış"
    if g.std() < 6:
        return "Mercek kapalı veya görüntü tek renk"
    return None


class Kamera:
    """Ayrı ipte sürekli okur, yalnız en yeni kareyi tutar.

    gecikme: karenin çekildiği an ile bilgisayara vardığı an arasındaki süre (s).
    0,10 VARSAYIMDIR; ekrandaki 'Gecikmeyi ölç' ile ölçülür.
    """

    def __init__(self, kaynak=0, boyut=(1280, 720), gecikme=0.10, saat=time.monotonic, ac=None):
        self.kaynak, self.boyut, self.gecikme, self.saat = kaynak, boyut, gecikme, saat
        self._ac = ac or self._varsayilan_ac
        self._kilit = threading.Condition()
        self._kare, self._t, self._sira = None, None, 0
        self._degisim = self._varis = None      # son farklı karenin ve son karenin anı
        self.neden = "Kamera açılıyor"
        self._onceki, self._taze = None, 99     # açılıştan beri gelen FARKLI kare sayısı
        self._bitti = threading.Event()
        self._ip = threading.Thread(target=self._dongu, daemon=True)

    def baslat(self):
        self._ip.start()
        return self

    def bitir(self):
        self._bitti.set()
        if self._ip.is_alive():
            self._ip.join(3)

    def _varsayilan_ac(self):
        if isinstance(self.kaynak, int) and sys.platform == "win32":
            c = cv2.VideoCapture(self.kaynak, cv2.CAP_DSHOW)
        else:
            c = cv2.VideoCapture(self.kaynak)
        if isinstance(self.kaynak, int):
            c.set(cv2.CAP_PROP_FRAME_WIDTH, self.boyut[0])
            c.set(cv2.CAP_PROP_FRAME_HEIGHT, self.boyut[1])
            c.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return c

    def _dongu(self):
        while not self._bitti.is_set():
            c = None
            try:
                c = self._ac()
                if not c.isOpened():
                    self.neden = "Kamera açılamadı"
                else:
                    ara = 0.0
                    if not isinstance(self.kaynak, int):       # video dosyası: kendi hızında oynat
                        ara = 1.0 / (c.get(cv2.CAP_PROP_FPS) or 30)
                    self._taze = 0 if self._onceki is not None else 99
                    while not self._bitti.is_set():
                        bas = self.saat()
                        tamam, kare = c.read()
                        simdi = self.saat()
                        if not tamam or kare is None:
                            self.neden = "Kamera koptu"
                            break
                        farkli = (self._onceki is None or kare.shape != self._onceki.shape
                                  or not np.array_equal(kare, self._onceki))
                        self._onceki = kare
                        self._taze += farkli
                        if self._taze < 5:          # yeniden bağlandı: bekletilmiş eski kareye güvenme
                            self.neden = "Kamera yeniden bağlandı, yeni görüntü bekleniyor"
                            continue
                        with self._kilit:
                            if farkli:
                                self._degisim = simdi
                            self._varis = simdi
                            # Aynı kare yeniden gelirse zamanı tazelenmez: donuk görüntü hemen eskir.
                            self._kare, self._t, self._sira = kare, self._degisim - self.gecikme, self._sira + 1
                            self.neden = None
                            self._kilit.notify_all()
                        if ara:
                            self._bitti.wait(max(0.0, ara - (self.saat() - bas)))
            except Exception as h:      # noqa: BLE001 - sürücü hatası da kopmadır
                self.neden = f"Kamera hatası: {type(h).__name__}"
            finally:
                if c is not None:
                    c.release()
            self._bitti.wait(1.0)

    def bekle(self, sonraki, sure=0.3):
        """sonraki sıradan yeni kare: (sira, kare, t) veya None."""
        with self._kilit:
            self._kilit.wait_for(lambda: self._sira > sonraki or self._bitti.is_set(), sure)
            return (self._sira, self._kare, self._t) if self._sira > sonraki else None

    def kusur(self) -> str | None:
        """Kamera şu an güvenilir değilse nedeni."""
        simdi = self.saat()
        with self._kilit:
            if self._t is None:
                return self.neden or "Kameradan görüntü gelmedi"
            if simdi - self._degisim > KOPUK_SN:
                if self.neden is None and simdi - self._varis < KOPUK_SN:
                    return "Görüntü donmuş"
                return self.neden or "Kamera koptu"
        return None


class YerBekcisi:
    """Kamera kurulumdan sonra kaydı mı? Odanın kenar çizgilerini kurulumdakiyle karşılaştırır,
    insan kutularını atlar. Çizgiler yalnız bellektedir; program yeniden açılınca kullanıcı
    noktaların yerinde olduğunu ekrandan onaylar."""

    KENAR, ESIK, KAYMA = 20, 0.35, 2.0      # 320 genişlikte piksel; değerler OLCUM.md'de

    def __init__(self, sabir=5.0):
        self._ref, self._kutular = None, ()
        self.sabir, self.supheli = sabir, False
        self._son_dogru, self._kayik = None, 0

    @staticmethod
    def _iz(kare):
        h = round(kare.shape[0] * 320 / kare.shape[1])
        g = cv2.cvtColor(cv2.resize(kare, (320, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.5)
        m = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
        return cv2.GaussianBlur(np.clip(m - max(4.0, min(3 * float(np.median(m)), float(np.percentile(m, 75)))), 0, 40), (0, 0), 1.0)

    @staticmethod
    def _sil(m, kutular, o):
        for k in kutular:
            p = 0.08 * (k.x2 - k.x1)
            m[max(0, int((k.y1 - 6) * o)):max(0, int((k.y2 + 9) * o)),
              max(0, int((k.x1 - p) * o)):max(0, int((k.x2 + p) * o))] = 0

    def kur(self, kare, kutular=()) -> bool:
        """False: odada yeterli çizgi yok, kayma denetimi yapılamaz."""
        iz, self._kutular = self._iz(kare), tuple(kutular)
        self._sil(iz, self._kutular, 320 / kare.shape[1])
        self._ref = iz if (iz > 2).mean() > 0.005 else None
        self._son_dogru, self._kayik, self.supheli = None, 0, False
        return self._ref is not None

    @property
    def var(self):
        return self._ref is not None

    def denetle(self, kare, simdi, kutular=()) -> str | None:
        """None: sorun yok. Metin: güvenilmez."""
        if self._ref is None:
            return None
        if self._son_dogru is None:
            self._son_dogru = simdi         # kurulum az önce bu görüntüyle yapıldı
        kayma = self._kayma(kare, kutular)
        self.supheli = kayma is None or kayma > self.KAYMA
        if kayma is None:
            return "Kameranın yeri doğrulanamıyor" if simdi - self._son_dogru > self.sabir else None
        if self.supheli:
            self._kayik += 1
            return "Kamera kurulumdan sonra kaymış. Dört noktayı yeniden gösterin" if self._kayik >= 2 else None
        self._kayik, self._son_dogru = 0, simdi
        return None

    def _kayma(self, kare, kutular):
        """Kayma (320 genişlikte piksel) veya ölçülemezse None."""
        s, r, o, p = self._iz(kare), self._ref.copy(), 320 / kare.shape[1], self.KENAR
        if s.shape != r.shape:
            return None
        self._sil(r, kutular, o)
        self._sil(s, (*kutular, *self._kutular), o)
        if r[p:-p, p:-p].std() < 1e-3:
            return None
        _, puan, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(s, r[p:-p, p:-p], cv2.TM_CCOEFF_NORMED))
        return float(np.hypot(x - p, y - p)) if puan > self.ESIK else None
