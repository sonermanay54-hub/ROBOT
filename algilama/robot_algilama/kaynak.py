"""Kamera + algılayıcı + zemin + takip: çalışan insan kaynağı."""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass

from .bos_oda import BosOda
from .kamera import kare_kusuru
from .takip import Takip

BEKCI_ARASI = 2.0
VERI_OMRU = 0.5         # s, çekirdekteki sınırla aynı


@dataclass(frozen=True)
class Sonuc:
    """insanlar None: BİLİNMİYOR (kamera yok, karanlık, kurulum yok...). (): bakıldı, görünen yok."""
    insanlar: tuple | None          # her biri: (yerler, tutuluyor, Kutu)
    t: float | None                 # karenin çekilme anı, monoton
    neden: str | None = None
    kutular: tuple = ()
    sure: float = 0.0               # algılama süresi, s


class InsanKaynagi:
    def __init__(self, kamera, algilayici, zemin=None, bekci=None, takip=None, bos_oda=None, saat=time.monotonic):
        self.kamera, self.algilayici, self.saat = kamera, algilayici, saat
        self.zemin, self.bekci, self.takip = zemin, bekci, takip or Takip()
        self.bos_oda = bos_oda or BosOda()
        self.ayikla = None          # (t, kutular, zemin) -> kutular; robotun kendi görüntüsünü çıkarır
        self._sonuc = Sonuc(None, None, "Henüz görüntü yok")
        self._kilit = threading.RLock()     # kurulum, bir karenin işlenmesinin ortasına giremez
        self._kare = None
        self._bekci_an, self._bekci_kusur = -1e9, None
        self._sureler = deque(maxlen=60)
        self._bitti = threading.Event()
        self._ip = threading.Thread(target=self._dongu, daemon=True)

    def baslat(self):
        self._ip.start()
        return self

    def bitir(self):
        self._bitti.set()
        if self._ip.is_alive():
            self._ip.join(3)

    def kurulum(self, zemin, bekci=None):
        with self._kilit:
            self.zemin, self.bekci = zemin, bekci
            self._bekci_an, self._bekci_kusur = -1e9, None
            self.takip.sifirla()
            self.bos_oda.unut()
            self._sonuc = Sonuc(None, None, "Kurulum değişti, yeni görüntü bekleniyor")

    def isle(self, kare, t) -> Sonuc:
        """Tek kareyi işler (ip kullanmadan da çağrılabilir)."""
        zemin, bekci = self.zemin, self.bekci
        kusur = kare_kusuru(kare)
        if kusur:
            return Sonuc(None, t, kusur)
        bas = time.perf_counter()
        kutular = tuple(self.algilayici.bul(kare))
        sure = time.perf_counter() - bas
        if zemin is None:
            return Sonuc(None, t, "Zemin kurulumu yapılmadı", kutular, sure)
        if (kare.shape[1], kare.shape[0]) != (zemin.w, zemin.h):
            return Sonuc(None, t, "Görüntü boyutu kurulumdakinden farklı", kutular, sure)
        if bekci is not None and (bekci.supheli or t - self._bekci_an >= BEKCI_ARASI):
            self._bekci_an, self._bekci_kusur = t, bekci.denetle(kare, t, kutular)
        if self._bekci_kusur:
            return Sonuc(None, t, self._bekci_kusur, kutular, sure)
        yeni, oda_kusuru = self.bos_oda.bak(kare, kutular, zemin)
        if oda_kusuru:
            return Sonuc(None, t, oda_kusuru, kutular, sure)
        kutular += tuple(yeni)
        kisiler = kutular if self.ayikla is None else self.ayikla(t, kutular, zemin)
        bulunan = [(k, zemin.yerler(k)) for k in kisiler]
        if any(not y for _, y in bulunan):
            return Sonuc(None, t, "Bir insan görünüyor ama yeri hesaplanamadı", kutular, sure)
        return Sonuc(tuple(self.takip.guncelle(t, bulunan)), t, None, kutular, sure)

    def _dongu(self):
        sira = 0
        while not self._bitti.is_set():
            yeni = self.kamera.bekle(sira)
            if yeni is None:
                continue
            sira, kare, t = yeni
            with self._kilit:
                try:
                    s = self.isle(kare, t)
                except Exception as h:      # noqa: BLE001 - algılama hatası "kimse yok" değildir
                    s = Sonuc(None, t, f"Algılama hatası: {type(h).__name__}")
                self._sureler.append(s.sure)
                self._kare, self._sonuc = kare, s

    def son(self) -> Sonuc:
        """En yeni sonuç. Kamera koptuysa eski sonuç yerine 'bilinmiyor' döner."""
        s, kusur = self._sonuc, self.kamera.kusur()
        if kusur:
            return Sonuc(None, s.t, kusur, (), s.sure)
        if s.insanlar is not None and self.saat() - s.t > VERI_OMRU:
            return Sonuc(None, s.t, "Algılama yetişemiyor, veri eski", (), s.sure)
        return s

    @property
    def son_kare(self):
        """Kurulum ekranı için bellekteki kare."""
        return self._kare

    @property
    def ortalama_sure(self):
        s = list(self._sureler)
        return sum(s) / len(s) if s else 0.0
