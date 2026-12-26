"""Her robotun uyması gereken arayüz. Yeni marka eklemek = bu sınıfı doldurmak."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..motor import Durum


class RobotBaglantisi(ABC):
    # Robot, komut kesilince kaç saniyede kendi kendine durmaya başlıyor? Yalnız robotta
    # ÖLÇÜLDÜYSE yazılır; None = bilinmiyor, geçit açılırken uyarır.
    zaman_asimi: float | None = None
    # True: bu bağlantı Durum.ikinci de dolduracak. durum_oku o zaman ikinci_bekleniyor=True verir:
    # ikinci kaynak hiç gelmezse, susarsa ya da eskirse robot durur, sessizce tek kaynağa DÜŞMEZ.
    ikinci_kaynak: bool = False

    @abstractmethod
    def durum_oku(self, simdi: float) -> Durum | None:
        """Son ölçüm. Zaman damgası ÖLÇÜM anıdır, okuma anı değil. Yoksa None.
        simdi ile aynı monoton saat kullanılır."""

    @abstractmethod
    def uygula(self, vx: float, vy: float, wz: float, eklemler: dict) -> None:
        """Denetlenmiş komutu gönder. Gövde ekseni, m/s ve rad/s; eklemler derece."""

    @abstractmethod
    def dur(self) -> None:
        """Kontrollü dur ve dengede kal. GÜCÜ KESME: insansı robot düşebilir.
        Üst üste ve BAŞKA BİR İŞ PARÇACIĞINDAN, uygula() sürerken de çağrılabilir. uygula()
        ile aynı kilidi beklememelidir: bağlantı takıldığında tek çıkış yolu budur."""

    def kapat(self) -> None:
        """Bağlantıyı bırak. Varsayılan: önce dur."""
        self.dur()
